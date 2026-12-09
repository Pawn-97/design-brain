#!/usr/bin/env python3
"""Bundle a local HTML prototype folder into one self-contained HTML file.

Inlines local stylesheets (including @import and CSS url() fonts/images),
local classic and ES-module scripts (including relative JS imports),
and local HTML images/icons as data URIs so the resulting single HTML file
can be uploaded directly to Figma for team preview or shared offline.

Usage:
  python3 <plugin>/scripts/bundle-html.py --input <path/to/index.html or folder>
      [--output <path/to/prototype-hifi-share.html>] [--strip-controls] [--root <workspace>]
"""
import argparse
import base64
import json
import mimetypes
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio  # noqa: E402  (shared db-studio markers)

# Replaces the injected review runtime in stripped builds: page calls to DesignBrainStudio stay harmless,
# and the first scenario/state from db-meta is applied so CSS-driven states render their default view.
STRIP_STUB = (
    "<script data-bundle-strip>(function(){var m={};"
    "try{m=JSON.parse(document.getElementById('db-meta').textContent)||{};}catch(e){}"
    "var sc=(m.scenarios||[])[0]||{},st=String(sc.state||(m.states||[])[0]||'normal').replace(/^state:/,'');"
    "var c=document.getElementById('product-canvas');"
    "[c,document.documentElement].forEach(function(el){if(el&&sc.id){el.setAttribute('data-db-scenario',sc.id);"
    "el.setAttribute('data-db-state',st);}});"
    "var noop=function(){};window.DesignBrainStudio={kind:'stripped',scenario:sc.id||null,state:st,"
    "setScenario:noop,setState:noop,setStep:noop,onChange:noop};})();</script>\n"
)

EXTRA_MIME = {
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".eot": "application/vnd.ms-fontobject",
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".json": "application/json",
}

CSS_IMPORT_RE = re.compile(
    r"""@import\s+(?:url\(\s*(?P<q1>["']?)(?P<u1>[^)"']+)(?P=q1)\s*\)|(?P<q2>["'])(?P<u2>[^"']+)(?P=q2))(?P<media>[^;]*);""",
    re.I,
)
CSS_URL_RE = re.compile(r"""url\(\s*(?P<q>["']?)(?P<u>[^)"']+)(?P=q)\s*\)""", re.I)
LINK_STYLESHEET_RE = re.compile(r"<link\b(?P<attrs>[^>]*?)/?>", re.I | re.S)
SCRIPT_TAG_RE = re.compile(r"<script\b(?P<attrs>[^>]*)>(?P<body>.*?)</script\s*>", re.I | re.S)
STYLE_TAG_RE = re.compile(r"<style\b(?P<attrs>[^>]*)>(?P<body>.*?)</style\s*>", re.I | re.S)
ATTR_RE = re.compile(r"""([a-zA-Z_:][\w:.-]*)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?""")
HTML_ASSET_TAG_RE = re.compile(
    r"""(?P<open><(?:img|source|video|audio|image|link)\b[^>]*?)"""
    r"""(?P<attr>\b(?:src|poster|href|xlink:href)\s*=\s*)"""
    r"""(?P<q>["'])(?P<url>[^"']+)(?P=q)""",
    re.I | re.S,
)
INLINE_STYLE_ATTR_RE = re.compile(r"""(\bstyle\s*=\s*)(["'])(.*?)\2""", re.I | re.S)
JS_STATIC_IMPORT_RE = re.compile(
    r"""(\b(?:import|export)\b[^;\n]*?\bfrom\s*)(["'])([^"']+)\2"""
)
JS_SIDE_EFFECT_IMPORT_RE = re.compile(r"""(\bimport\s*)(["'])([^"']+)\2""")
JS_DYNAMIC_IMPORT_RE = re.compile(r"""(\bimport\s*\(\s*)(["'])([^"']+)\2(\s*\))""")


def _is_external_or_special(url):
    u = (url or "").strip()
    if not u or u.startswith("#"):
        return True
    low = u.lower()
    return low.startswith(("http://", "https://", "//", "data:", "blob:", "mailto:", "tel:", "javascript:", "about:"))


def _mime_for(path):
    ext = path.suffix.lower()
    if ext in EXTRA_MIME:
        return EXTRA_MIME[ext]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


def _to_data_uri(path):
    raw = path.read_bytes()
    mime = _mime_for(path)
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _parse_attrs(attr_str):
    out = {}
    for m in ATTR_RE.finditer(attr_str or ""):
        key = m.group(1).lower()
        val = m.group(2) if m.group(2) is not None else m.group(3) if m.group(3) is not None else m.group(4)
        out[key] = "" if val is None else val
    return out


def _escape_inline(text, tag_name):
    return re.sub(rf"</{tag_name}", f"<\\/{tag_name}", text, flags=re.I)


class Bundler:
    def __init__(self, base_dir):
        self.base_dir = base_dir.resolve()
        self.inlined = {"css": 0, "js": 0, "assets": 0}
        self.missing = []
        self.external = []
        self._js_cache = {}
        self._css_seen = set()

    def _resolve_local(self, raw_url, current_dir):
        u = (raw_url or "").strip()
        if _is_external_or_special(u):
            if u.lower().startswith(("http://", "https://", "//")) and u not in self.external:
                self.external.append(u)
            return None, ""
        parsed = urlsplit(u)
        rel_path = unquote(parsed.path)
        frag = f"#{parsed.fragment}" if parsed.fragment else ""
        if not rel_path:
            return None, frag
        if rel_path.startswith("/"):
            candidate = (self.base_dir / rel_path.lstrip("/")).resolve()
        else:
            candidate = (current_dir / rel_path).resolve()
        try:
            candidate.relative_to(self.base_dir)
        except ValueError:
            self.missing.append(f"Blocked path outside prototype folder: {raw_url}")
            return None, frag
        if not candidate.is_file():
            self.missing.append(f"Missing local file: {raw_url}")
            return None, frag
        return candidate, frag

    def inline_css(self, css_text, current_dir):
        def replace_import(match):
            url = (match.group("u1") or match.group("u2") or "").strip()
            media = (match.group("media") or "").strip()
            target, _ = self._resolve_local(url, current_dir)
            if not target:
                return match.group(0)
            if target in self._css_seen:
                return ""
            self._css_seen.add(target)
            self.inlined["css"] += 1
            body = self.inline_css(target.read_text(encoding="utf-8"), target.parent)
            return f"@media {media} {{\n{body}\n}}" if media else body

        css_text = CSS_IMPORT_RE.sub(replace_import, css_text)

        def replace_url(match):
            url = match.group("u").strip()
            target, frag = self._resolve_local(url, current_dir)
            if not target:
                return match.group(0)
            self.inlined["assets"] += 1
            return f'url("{_to_data_uri(target)}{frag}")'

        return CSS_URL_RE.sub(replace_url, css_text)

    def _bundle_js_module(self, path, stack=None):
        stack = stack or set()
        if path in self._js_cache:
            return self._js_cache[path]
        if path in stack:
            # Circular module import: fall back to raw data URI to avoid infinite recursion.
            raw = path.read_text(encoding="utf-8")
            return f"data:text/javascript;base64,{base64.b64encode(raw.encode('utf-8')).decode('ascii')}"
        stack = stack | {path}
        code = path.read_text(encoding="utf-8")
        rewritten = self.rewrite_js_imports(code, path.parent, stack)
        uri = f"data:text/javascript;base64,{base64.b64encode(rewritten.encode('utf-8')).decode('ascii')}"
        self._js_cache[path] = uri
        return uri

    def rewrite_js_imports(self, code, current_dir, stack=None):
        def resolve_mod(raw_url):
            target, _ = self._resolve_local(raw_url, current_dir)
            if not target:
                return None
            self.inlined["js"] += 1
            if target.suffix.lower() in (".js", ".mjs"):
                return self._bundle_js_module(target, stack)
            return _to_data_uri(target)

        code = JS_STATIC_IMPORT_RE.sub(
            lambda m: f"{m.group(1)}{m.group(2)}{resolve_mod(m.group(3)) or m.group(3)}{m.group(2)}",
            code,
        )
        code = JS_SIDE_EFFECT_IMPORT_RE.sub(
            lambda m: f"{m.group(1)}{m.group(2)}{resolve_mod(m.group(3)) or m.group(3)}{m.group(2)}",
            code,
        )
        code = JS_DYNAMIC_IMPORT_RE.sub(
            lambda m: f"{m.group(1)}{m.group(2)}{resolve_mod(m.group(3)) or m.group(3)}{m.group(2)}{m.group(4)}",
            code,
        )
        return code

    def bundle_html(self, entry_html, *, strip_controls=False):
        html = entry_html.read_text(encoding="utf-8")
        entry_dir = entry_html.parent
        if strip_controls:
            html = studio.BLOCK_RE.sub(lambda _m: STRIP_STUB, html)

        # 1. Inline <link rel="stylesheet" href="..."> and icon links
        def replace_link(match):
            attrs = _parse_attrs(match.group("attrs"))
            rel = attrs.get("rel", "").lower().split()
            href = attrs.get("href", "")
            if "stylesheet" in rel and href:
                target, _ = self._resolve_local(href, entry_dir)
                if not target:
                    return match.group(0)
                self._css_seen.add(target)
                self.inlined["css"] += 1
                css = self.inline_css(target.read_text(encoding="utf-8"), target.parent)
                media = f' media="{attrs["media"]}"' if attrs.get("media") else ""
                return f"<style{media}>\n{_escape_inline(css, 'style')}\n</style>"
            if any(r in rel for r in ("icon", "shortcut", "apple-touch-icon")) and href:
                target, _ = self._resolve_local(href, entry_dir)
                if target:
                    self.inlined["assets"] += 1
                    uri = _to_data_uri(target)
                    return match.group(0).replace(href, uri, 1)
            return match.group(0)

        html = LINK_STYLESHEET_RE.sub(replace_link, html)

        # 2. Rewrite relative URLs inside existing <style> tags
        def replace_style(match):
            css = self.inline_css(match.group("body"), entry_dir)
            return f"<style{match.group('attrs')}>{_escape_inline(css, 'style')}</style>"

        html = STYLE_TAG_RE.sub(replace_style, html)

        # 3. Inline local <script src="..."> and rewrite relative imports in module scripts
        def replace_script(match):
            raw_attrs = match.group("attrs")
            attrs = _parse_attrs(raw_attrs)
            is_module = attrs.get("type", "").strip().lower() == "module"
            src = attrs.get("src", "")
            if src:
                target, _ = self._resolve_local(src, entry_dir)
                if not target:
                    return match.group(0)
                self.inlined["js"] += 1
                code = target.read_text(encoding="utf-8")
                if is_module:
                    code = self.rewrite_js_imports(code, target.parent, {target})
                type_attr = ' type="module"' if is_module else ""
                return f"<script{type_attr}>\n{_escape_inline(code, 'script')}\n</script>"
            body = match.group("body")
            if is_module and body.strip():
                body = self.rewrite_js_imports(body, entry_dir)
                return f"<script{raw_attrs}>{_escape_inline(body, 'script')}</script>"
            return match.group(0)

        html = SCRIPT_TAG_RE.sub(replace_script, html)

        # 4. Inline local HTML asset attributes (img src, source src, video poster, svg image href)
        def replace_asset_attr(match):
            # Skip stylesheet/preload links already handled
            tag_open = match.group("open")
            if tag_open.lower().startswith("<link"):
                return match.group(0)
            target, frag = self._resolve_local(match.group("url"), entry_dir)
            if not target:
                return match.group(0)
            self.inlined["assets"] += 1
            return f"{tag_open}{match.group('attr')}{match.group('q')}{_to_data_uri(target)}{frag}{match.group('q')}"

        html = HTML_ASSET_TAG_RE.sub(replace_asset_attr, html)

        # 5. Inline local url(...) inside inline style="..." attributes
        def replace_inline_style(match):
            updated = self.inline_css(match.group(3), entry_dir)
            # Avoid breaking outer double-quoted style attribute
            q = match.group(2)
            if q == '"':
                updated = updated.replace('url("', "url('").replace('")', "')")
            return f"{match.group(1)}{q}{updated}{q}"

        html = INLINE_STYLE_ATTR_RE.sub(replace_inline_style, html)

        # 6. Also hide any hand-written [data-proto-controls] scaffolding (pre-runtime prototypes)
        if strip_controls:
            hide_css = "<style data-bundle-strip>[data-proto-controls]{display:none!important;}</style>"
            if re.search(r"</head\s*>", html, re.I):
                html = re.sub(r"</head\s*>", hide_css + "\n</head>", html, count=1, flags=re.I)
            else:
                html = hide_css + "\n" + html

        return html


def bundle(input_path, output_path=None, *, strip_controls=False):
    src = Path(input_path).resolve()
    if src.is_dir():
        src = src / "index.html"
    if not src.is_file():
        raise FileNotFoundError(f"Prototype entry file not found: {src}")
    if output_path:
        out = Path(output_path).resolve()
    else:
        folder = src.parent
        out = folder.parent / f"{folder.name}-share.html"
    bundler = Bundler(src.parent)
    bundled = bundler.bundle_html(src, strip_controls=strip_controls)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(bundled, encoding="utf-8")
    os.replace(tmp, out)
    return {
        "input": str(src),
        "output": str(out),
        "bytes": out.stat().st_size,
        "inlined": bundler.inlined,
        "strip_controls": strip_controls,
        "missing": bundler.missing,
        "external": bundler.external,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Bundle a local prototype into one self-contained HTML file.")
    ap.add_argument("--root", help="optional workspace root used to resolve relative paths")
    ap.add_argument("--input", required=True, help="prototype index.html or prototype directory")
    ap.add_argument("--output", default="", help="output single-file HTML path (default: <parent>/<folder>-share.html)")
    ap.add_argument("--strip-controls", action="store_true", help="remove the injected review runtime and hide [data-proto-controls] scaffolding in the bundled output")
    args = ap.parse_args(argv)
    base = Path(args.root).resolve() if args.root else Path.cwd()
    in_path = Path(args.input)
    if not in_path.is_absolute():
        in_path = base / in_path
    out_path = Path(args.output) if args.output else None
    if out_path and not out_path.is_absolute():
        out_path = base / out_path
    try:
        result = bundle(in_path, out_path, strip_controls=args.strip_controls)
    except (OSError, ValueError) as err:
        print(err, file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
