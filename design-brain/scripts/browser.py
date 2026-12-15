"""Local browser discovery shared by render checks and gallery thumbnails."""
from __future__ import annotations

import hashlib
import html
import os
import shutil
import subprocess
import tempfile
import threading
from collections import OrderedDict
from pathlib import Path


def find_chrome() -> str | None:
    """Chrome or Chromium for the rendered check; None when none is installed."""
    candidates = [os.environ.get("CHROME", ""),
                  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                  "/Applications/Chromium.app/Contents/MacOS/Chromium",
                  r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                  r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"]
    candidates += [shutil.which(n) or "" for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome")]
    return next((c for c in candidates if c and Path(c).is_file()), None)


# Render only visible cards on request. Never run a draft's scripts while browsing.
_slots = threading.BoundedSemaphore(2)


def _render(markup):
    chrome = find_chrome()
    if not chrome:
        return None
    policy = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'"
    src = f'<meta http-equiv="Content-Security-Policy" content="{policy}">' + markup
    wrapper = ('<!doctype html><meta charset=utf-8><style>body{margin:0;overflow:hidden}'
               'iframe{border:none;transform-origin:0 0;transform:scale(.5)}</style>'
               f'<iframe sandbox width="1280" height="800" srcdoc="{html.escape(src, quote=True)}"></iframe>')
    with tempfile.TemporaryDirectory(prefix="db-thumbnail-") as tmp:
        page = Path(tmp) / "thumbnail.html"
        png = Path(tmp) / "thumbnail.png"
        page.write_text(wrapper, encoding="utf-8")
        result = subprocess.run([chrome, "--headless=new", "--no-first-run", "--no-default-browser-check",
                                 "--disable-background-networking", "--disable-extensions", "--hide-scrollbars",
                                 "--host-resolver-rules=MAP * ~NOTFOUND", f"--user-data-dir={tmp}/profile",
                                 "--window-size=640,400", "--force-device-scale-factor=1", "--virtual-time-budget=800",
                                 f"--screenshot={png}", page.as_uri()], capture_output=True, timeout=15)
        return png.read_bytes() if not result.returncode and png.exists() else None


# Share previews between a draft and identical snapshots. Read before queueing so an
# unlink cannot invalidate an in-flight render. Only image bytes stay in the cache.
_cache = OrderedDict()
_cache_lock = threading.Lock()


def thumbnail(path):
    import draft
    markup = draft.content(path)
    digest = hashlib.sha256(markup.encode()).digest()
    with _slots:
        with _cache_lock:
            if digest in _cache:
                _cache.move_to_end(digest)
                return _cache[digest]
        image = _render(markup)
        if image:
            with _cache_lock:
                _cache[digest] = image
                while len(_cache) > 64:
                    _cache.popitem(last=False)
        return image
