#!/usr/bin/env python3
"""Serve the dashboard locally so the page can refresh and write the designer's clicks back to the files.

Listens on 127.0.0.1 only (other computers can't reach it) and does only this:
- GET  /          dashboard.html (regenerated first, so it is current)
- GET  /data      dashboard data (the page re-fetches after a change)
- GET  /files/<path>      read a file under workspaces/ (prototypes and documents); never writes
- POST /refresh   regenerate dashboard.html
- POST /update    change an item's or decision's status, confirm / discard an AI finding, add a supplement
- POST /move      drag a requirement card to another column
- POST /create    add an item
- POST /start     start a requirement from the roadmap
- POST /new-requirement   create a requirement from its name, product line, and optional quarter
- POST /asset     add or remove a link under ## Assets in a requirement's status.md
- POST /feedback  save the designer's feedback outcome in the requirement's decisions.md
- POST /open-folder       open a requirement folder under workspaces/ in Finder / Explorer
All writing goes through workbench.py and touches only the files listed there.
It never calls Zoom, never sends messages, and never touches other workspace files.

Usage: python3 <plugin>/scripts/dashboard-server.py [--root <workspace>] [--port 8765]   then open http://localhost:8765
"""
import json
import mimetypes
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

if "--root" in sys.argv:
    os.environ["DESIGN_BRAIN_WORKSPACE"] = os.path.abspath(sys.argv[sys.argv.index("--root") + 1])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import board  # noqa: E402
import workbench  # noqa: E402

PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else int(os.environ.get("PORT", "8765"))
ALLOWED_HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
MAX_FILE = 50 * 1024 * 1024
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


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="text/plain; charset=utf-8", headers=None):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _same_origin(self):
        """Accept writes only from this page, so other web pages can't call the local endpoints."""
        if self.headers.get("Host") not in ALLOWED_HOSTS:
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin.split("//", 1)[-1] in ALLOWED_HOSTS

    def _json(self, obj):
        self._send(200, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def do_GET(self):
        path = self.path.split("?")[0]
        if self.headers.get("Host") not in ALLOWED_HOSTS:
            return self._send(403, "forbidden")
        if path == "/data":
            return self._json(board.build_data())
        if path.startswith("/files/"):
            return self._file(unquote(path[len("/files/"):]))
        if path not in ("/", "/dashboard.html"):
            return self._send(404, "not found")
        ok, log = build()
        if not ok:
            return self._send(500, "Could not build the dashboard: " + log)
        with open(board.PAGE, "rb") as f:
            self._send(200, f.read(), "text/html; charset=utf-8")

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
        ctype = "text/plain" if ext == ".md" else FONTS.get(ext) or mimetypes.guess_type(target)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in TEXT_TYPES:
            ctype += "; charset=utf-8"
        headers = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": FILE_SANDBOX}
        if ext in FONTS:
            headers["Access-Control-Allow-Origin"] = "*"   # sandboxed pages load fonts as cross-origin requests
        with open(target, "rb") as f:
            self._send(200, f.read(), ctype, headers)

    def do_HEAD(self):
        self.send_response(200 if self.path.split("?")[0] in ("/", "/dashboard.html") else 404)
        self.end_headers()

    def do_POST(self):
        if not self._same_origin():
            return self._send(403, "forbidden")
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
                        source="dashboard", via="New requirement on the dashboard",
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
                                                             req.get("title", ""), req.get("kind", ""))}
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

    def log_message(self, fmt, *args):
        sys.stderr.write("[dashboard] " + (fmt % args) + "\n")


if __name__ == "__main__":
    print(f"dashboard for {workbench.ROOT}: http://localhost:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
