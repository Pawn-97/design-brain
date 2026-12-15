#!/usr/bin/env python3
"""Serve the dashboard locally so the page can refresh and write the designer's clicks back to the files.

Two ports, both on 127.0.0.1 only (other computers can't reach them), both checking the Host header.

Main port (default 8765): the dashboard and every write.
- GET  /          dashboard.html (regenerated first, so it is current)
- GET  /data      dashboard data (the page re-fetches after a change)
- GET  /files/<path>      read a file under workspaces/ (prototypes and documents); never writes
- GET  /history-files?requirement=<ID>&version=<vN>        files stored in a formal version (JSON)
- GET  /history-diff?requirement=<ID>&from=<vN>&to=<vN|current>&path=<file>   line diff (text)
- GET  /history-text?requirement=<ID>&version=<vN>&path=<file.md>   an old Markdown or text file for the reader
- POST /refresh   regenerate dashboard.html
- POST /update    change an item's or decision's status, confirm / discard an AI finding, add a supplement
- POST /move      drag a requirement card to another column
- POST /create    add an item
- POST /start     start a requirement from the roadmap
- POST /new-requirement   create a requirement from its name, product line, and optional quarter
- POST /asset     add or remove a link under ## Assets in a requirement's status.md
- POST /feedback  save the designer's feedback outcome in the requirement's decisions.md
- POST /access    set an explicit workspace source permission
- POST /upload?requirement=<ID>&name=<file>   raw file bytes → the requirement's materials/ (new files only)
- POST /profile   one settings field in personal/profile.md
- POST /sources   add, edit, or remove an Item sources row in personal/sources.md
- POST /open-folder       open a requirement folder under workspaces/ in Finder / Explorer

Preview port (main port + 1, default 8766): read only, GET only, on another origin, so old versions' scripts
can't call the write endpoints. If the port is busy the dashboard still runs; only old-version previews are missing.
- GET  /files/<path>      a file under workspaces/
- GET  /history-file/<ID>/<vN|commit>/<path>   a file from a formal version (relative paths resolve in that version)
- GET  /compare?requirement=<ID>&from=<vN>&to=<vN|current>&path=<file>   two versions of an HTML file side by side

Explorations use draft.py for local drafts and snapshots. Other writes use workbench.py. There is no restore route: going
back to an old version happens in a conversation. It never calls Zoom, never sends messages, and never touches
other workspace files.

Usage: python3 <plugin>/scripts/dashboard-server.py [--root <workspace>] [--port 8765]   then open http://localhost:8765
"""
import html
import json
import mimetypes
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlsplit

if "--root" in sys.argv:
    os.environ["DESIGN_BRAIN_WORKSPACE"] = os.path.abspath(sys.argv[sys.argv.index("--root") + 1])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import browser
import draft
import board  # noqa: E402
import history  # noqa: E402
import workbench  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else int(os.environ.get("PORT", "8765"))
PREVIEW_PORT = PORT + 1
ALLOWED_HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
PREVIEW_HOSTS = {f"localhost:{PREVIEW_PORT}", f"127.0.0.1:{PREVIEW_PORT}"}
MAX_FILE = 50 * 1024 * 1024
MAX_JSON = 10000
READER_TYPES = (".md", ".txt")
# Workspace pages run in an opaque origin, so their scripts can't call the write endpoints.
FILE_SANDBOX = "sandbox allow-scripts allow-forms allow-modals allow-popups allow-popups-to-escape-sandbox allow-downloads"
FONTS = {".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf"}
TEXT_TYPES = ("application/javascript", "application/json", "image/svg+xml")


def build():
    try:
        board.write_page()
        return True, "ok"
    except Exception as e:   # report, don't crash the server
        return False, f"{type(e).__name__}: {e}"


def _ctype(name):
    ext = os.path.splitext(name)[1].lower()
    ctype = "text/plain" if ext == ".md" else FONTS.get(ext) or mimetypes.guess_type(name)[0] or "application/octet-stream"
    if ctype.startswith("text/") or ctype in TEXT_TYPES:
        ctype += "; charset=utf-8"
    return ctype


def _record_id(value):
    value = str(value or "")
    if not workbench.REQUIREMENT_ID.fullmatch(value):
        raise ValueError("Give the requirement ID, like req-2612-01.")
    return value


class Base(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="text/plain; charset=utf-8", headers=None):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, obj):
        self._send(200, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def _file(self, rel):
        if rel == "" or rel.endswith("/"):
            rel += "index.html"
        try:
            target = workbench.workspace_file_path(rel)
        except ValueError as e:
            return self._send(404, str(e))
        if os.path.getsize(target) > MAX_FILE:
            return self._send(413, "This file is too large to show.")
        ext = os.path.splitext(target)[1].lower()
        headers = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": FILE_SANDBOX}
        if ext in FONTS:
            headers["Access-Control-Allow-Origin"] = "*"   # sandboxed pages load fonts as cross-origin requests
        with open(target, "rb") as f:
            self._send(200, f.read(), _ctype(target), headers)

    def log_message(self, fmt, *args):
        sys.stderr.write("[dashboard] " + (fmt % args) + "\n")


class Preview(Base):
    """Read-only port: workspace files and old versions. No writes, so a page's scripts can't change anything."""

    def do_GET(self):
        if self.headers.get("Host") not in PREVIEW_HOSTS:
            return self._send(403, "forbidden")
        parts = urlsplit(self.path)
        path = parts.path
        if path.startswith("/files/"):
            return self._file(unquote(path[len("/files/"):]))
        if path.startswith("/history-file/"):
            return self._history_file(unquote(path[len("/history-file/"):]))
        if path == "/compare":
            return self._compare(parse_qs(parts.query))
        self._send(404, "not found")

    do_HEAD = do_GET

    def do_POST(self):
        self._send(405, "This port is read only.")

    def _history_file(self, rest):
        req_id, _, rest = rest.partition("/")
        ref, _, rel = rest.partition("/")
        if rel == "" or rel.endswith("/"):
            rel += "index.html"
        try:
            data = history.show(workbench.ROOT, _record_id(req_id), ref, rel)
        except (history.HistoryError, ValueError, OSError, subprocess.SubprocessError) as e:
            return self._send(404, str(e))
        self._send(200, data, _ctype(rel), {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": FILE_SANDBOX})

    def _compare(self, q):
        try:
            req_id = _record_id((q.get("requirement") or [""])[0])
            a, b = (q.get("from") or [""])[0], (q.get("to") or ["current"])[0]
            rel = history._clean_path((q.get("path") or [""])[0])
            for ref in (a, b):
                if ref != "current" and not (history.VERSION.fullmatch(ref) or history.COMMIT.fullmatch(ref)):
                    raise ValueError("Give versions like v2 and v3.")
        except (ValueError, history.HistoryError) as e:
            return self._send(400, str(e))

        def src(ref):
            if ref == "current":
                folder = history.requirements(workbench.ROOT).get(req_id, "")
                return "/files/" + quote(folder[len("workspaces/"):] + "/" + rel)
            return f"/history-file/{quote(req_id)}/{quote(ref)}/{quote(rel)}"
        e = html.escape
        page = f"""<!doctype html><meta charset="utf-8"><title>{e(req_id)} · {e(a)} ↔ {e(b)}</title>
<style>body{{margin:0;font:13px system-ui;display:grid;grid-template-columns:1fr 1fr;height:100vh}}
div{{display:flex;flex-direction:column;border-right:1px solid #ccc}}b{{padding:6px 10px;background:#f3f1ec}}
iframe{{flex:1;border:0;width:100%}}</style>
<div><b>{e(a)} · {e(rel)}</b><iframe src="{e(src(a))}"></iframe></div>
<div><b>{e(b)} · {e(rel)}</b><iframe src="{e(src(b))}"></iframe></div>"""
        self._send(200, page, "text/html; charset=utf-8")


class Handler(Base):
    def _same_origin(self):
        """Accept writes only from this page, so other web pages can't call the local endpoints."""
        if self.headers.get("Host") not in ALLOWED_HOSTS:
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin.split("//", 1)[-1] in ALLOWED_HOSTS

    def do_GET(self):
        parts = urlsplit(self.path)
        path = parts.path
        if self.headers.get("Host") not in ALLOWED_HOSTS:
            return self._send(403, "forbidden")
        if path in ("/exploration", "/thumbnail"):
            if self.headers.get("Sec-Fetch-Site") == "cross-site":
                return self._send(403, "forbidden")
            query = parse_qs(parts.query)
            try:
                page = draft.preview_path(query.get("name", [""])[0], query.get("folder", [""])[0])
                if path == "/thumbnail":
                    image = browser.thumbnail(page)
                    if not image:
                        return self._send(204, b"")
                    return self._send(200, image, "image/png")
                policy = ("sandbox allow-scripts allow-modals; default-src 'none'; style-src 'unsafe-inline'; "
                          "script-src 'unsafe-inline'; img-src data: blob:; font-src data:; base-uri 'none'; form-action 'none'")
                return self._send(200, draft.content(page), "text/html; charset=utf-8",
                                  {"Content-Security-Policy": policy, "X-Content-Type-Options": "nosniff"})
            except (ValueError, OSError, subprocess.SubprocessError):
                if path == "/thumbnail":
                    return self._send(204, b"")
                return self._send(404, "Preview unavailable.")
        if path == "/data":
            return self._json(board.build_data())
        if path.startswith("/files/"):
            return self._file(unquote(path[len("/files/"):]))
        if path in ("/history-files", "/history-diff", "/history-text"):
            return self._history(path, parse_qs(parts.query))
        if path not in ("/", "/dashboard.html"):
            return self._send(404, "not found")
        ok, log = build()
        if not ok:
            return self._send(500, "Could not build the dashboard: " + log)
        with open(board.PAGE, "rb") as f:
            self._send(200, f.read(), "text/html; charset=utf-8")

    def _history(self, path, q):
        def arg(k, d=""):
            return (q.get(k) or [d])[0]
        try:
            req_id = _record_id(arg("requirement"))
            if path == "/history-files":
                return self._json({"files": history.files(workbench.ROOT, req_id, arg("version"))})
            if path == "/history-text":
                rel = arg("path")
                if os.path.splitext(rel)[1].lower() not in READER_TYPES:
                    raise ValueError("Only Markdown and text open in the reader; open other files on the preview port.")
                return self._send(200, history.show(workbench.ROOT, req_id, arg("version"), rel), _ctype(rel))
            return self._send(200, history.diff(workbench.ROOT, req_id, arg("from"), arg("to", "current"),
                                                arg("path") or None))
        except (history.HistoryError, ValueError, OSError, subprocess.SubprocessError) as e:
            return self._send(400, str(e))

    def do_HEAD(self):
        self.send_response(200 if self.path.split("?")[0] in ("/", "/dashboard.html") else 404)
        self.end_headers()

    def _body(self, limit):
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit:
            raise ValueError("Too large.")
        return self.rfile.read(n)

    def do_POST(self):
        if not self._same_origin():
            return self._send(403, "forbidden")
        parts = urlsplit(self.path)
        if parts.path == "/upload":
            q = parse_qs(parts.query)
            try:
                saved = workbench.save_material((q.get("requirement") or [""])[0], (q.get("name") or [""])[0],
                                                self._body(workbench.MATERIAL_MAX))
            except ValueError as e:
                return self._send(400, str(e))
            except OSError as e:
                return self._send(500, f"Could not save the file: {e}")
            build()
            return self._json({"name": saved, "data": board.build_data()})
        if parts.path in NEW_ROUTES:
            try:
                req = json.loads(self._body(MAX_JSON) or b"{}")
                if not isinstance(req, dict):
                    raise ValueError("Expected a JSON object.")
                result = self._apply_new(parts.path, req)
            except ValueError as e:
                return self._send(400, str(e))
            except OSError as e:
                return self._send(500, f"Could not save changes: {e}")
            build()
            return self._json({**result, "data": board.build_data()})
        if self.path == "/refresh":
            ok, log = build()
            return self._send(200 if ok else 500, log)
        if self.path == "/open-folder":
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if n > 10000:
                    raise ValueError("Too long.")
                req = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(req, dict):
                    raise ValueError("Expected a JSON object.")
                target = workbench.workspace_folder_path(req.get("folder", ""))
                if sys.platform == "darwin":
                    subprocess.run(["open", target], check=True, timeout=5)
                elif os.name == "nt":
                    subprocess.Popen(["explorer", target])
                else:
                    subprocess.Popen(["xdg-open", target])
            except ValueError as e:
                return self._send(400, str(e))
            except (OSError, subprocess.SubprocessError) as e:
                return self._send(500, f"Could not open folder: {e}")
            return self._json({"ok": True})
        if self.path in ("/update", "/move", "/create", "/start", "/new-requirement", "/asset", "/feedback"):
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if n > 10000:
                    raise ValueError("Too long.")
                req = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(req, dict):
                    raise ValueError("Expected a JSON object.")
                if self.path == "/update":
                    workbench.apply(req.get("kind"), str(req.get("id", "")), req.get("action"),
                                    req.get("note", ""), req.get("requirement", ""), reason=req.get("reason", ""))
                    result = {}
                elif self.path == "/start":
                    result = {"folder": workbench.start(req.get("name", ""), req.get("product", ""), req.get("quarter", ""),
                                                        req.get("slug", ""), req.get("column", workbench.IN_PROGRESS))}
                elif self.path == "/new-requirement":
                    quarter = req.get("quarter")
                    result = {"folder": workbench.new_requirement(
                        req.get("name", ""), req.get("product", ""), "" if quarter is None else quarter,
                        source="dashboard", via="New requirement on the dashboard", exploration=str(req.get("exploration") or ""),
                    )}
                elif self.path == "/move":
                    workbench.move(str(req.get("id", "")), req.get("column"))
                    result = {}
                elif self.path == "/asset":
                    if req.get("action") == "remove":
                        workbench.remove_link(str(req.get("id", "")), req.get("url"))
                        result = {}
                    else:
                        result = {"link": workbench.add_link(str(req.get("id", "")), req.get("url", ""),
                                                             req.get("title", ""), req.get("kind", ""),
                                                             str(req.get("stage", "")))}
                elif self.path == "/feedback":
                    workbench.resolve_feedback(str(req.get("requirement", "")), str(req.get("id", "")),
                                               req.get("outcome", ""), req.get("detail", ""))
                    result = {}
                else:
                    result = {"id": workbench.create(req.get("kind"), req.get("title", ""),
                                                     req.get("requirement", ""), req.get("note", ""))}
            except ValueError as e:
                return self._send(400, str(e))
            except OSError as e:
                return self._send(500, f"Could not save changes: {e}")
            build()
            return self._json({**result, "data": board.build_data()})
        self._send(404, "not found")

    @staticmethod
    def _apply_new(path, req):
        """Routes added with the detail and settings pages (v2.2)."""
        def s(k):
            return str(req.get(k) or "")
        if path == "/exploration":
            if s("action") not in ("keep", "rename", "delete", "unlink"):
                raise ValueError("Unknown exploration action.")
            draft.change(s("action"), s("name"), requirement=s("requirement"), title=s("title"))
        elif path == "/access":
            if s("requirement"):
                raise ValueError("Workspace source settings only.")
            workbench.set_capability(s("name"), s("value"))
        elif path == "/profile":
            workbench.set_profile(s("field"), s("value"))
        elif path == "/sources":
            workbench.change_item_source(s("action"), s("product"), s("board"), s("slug"), s("file_id"))
        return {}


NEW_ROUTES = ("/exploration", "/access", "/profile", "/sources")


def serve_preview():
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PREVIEW_PORT), Preview)
    except OSError as e:
        print(f"preview port {PREVIEW_PORT} is unavailable ({e}); old-version previews won't open", flush=True)
        return
    server.serve_forever()


if __name__ == "__main__":
    print(f"dashboard for {workbench.ROOT}: http://localhost:{PORT} (previews on {PREVIEW_PORT})", flush=True)
    threading.Thread(target=serve_preview, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
