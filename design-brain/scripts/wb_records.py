"""Workspace paths, locking, atomic Markdown writes and archive helpers."""
import glob
import hashlib
import json
import os
import re
import tempfile
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from schema import (
    CONNECTORS, CONNECTOR_FILE, CONNECTOR_STATUSES, FIELD, MARKDOWN_FENCE, SECTION_START, SKIP_DIRS,
)

if os.name == "nt":
    import msvcrt
else:
    import fcntl


PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.realpath(os.environ.get("DESIGN_BRAIN_WORKSPACE") or os.getcwd())
ITEMS = os.path.join(ROOT, "memory/open-items.md")
DECISIONS = os.path.join(ROOT, "memory/decisions.md")
TODAY = os.path.join(ROOT, "memory/today.md")
DISMISSALS = os.path.join(ROOT, "memory/dismissals.md")
PREFERENCES = os.path.join(ROOT, "memory/preferences.md")
SNAPSHOT = os.path.join(ROOT, "records/roadmap-snapshot.md")
SOURCES = os.path.join(ROOT, "personal/sources.md")
PROFILE = os.path.join(ROOT, "personal/profile.md")
DESIGN_TASTE = os.path.join(ROOT, "personal/design-taste.md")
WORKSPACE = os.path.join(ROOT, "workspaces")
ARCHIVE_DIRS = {"open-items": os.path.join(ROOT, "memory/archive"), "decisions": os.path.join(ROOT, "memory/archive"),
                "requirements": os.path.join(ROOT, "records/archive")}
_lock = threading.Lock()


@contextmanager
def workspace_lock(root=ROOT):
    """Keep dashboard and CLI operations on related records consistent."""
    key = hashlib.sha256(os.fsencode(root)).hexdigest()
    path = os.path.join(tempfile.gettempdir(), f"design-brain-{key}.lock")
    with _lock, open(path, "ab") as lock:
        lock.seek(0)
        if os.name == "nt":
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield  # Closing the file releases the lock even if a write fails.


_reads = ContextVar("record_reads", default=None)


@contextmanager
def read_batch():
    """Reuse a record only inside this request. Separate dashboard threads never share a cache."""
    outer = _reads.get()
    token = _reads.set({})
    try:
        yield
    finally:
        _reads.reset(token)
        if outer is not None:
            outer.clear()


def _read(path):
    path = os.fspath(path)
    cache = _reads.get()
    if cache is not None and path in cache:
        return cache[path]
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        text = ""
    if cache is not None:
        cache[path] = text
    return text


def _write(path, text):
    # Stage next to the target so replacement stays atomic, including across volumes.
    tmp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=os.path.dirname(path),
                                      prefix=".record-", delete=False)
    try:
        with tmp:
            tmp.write(text)
        os.replace(tmp.name, path)
        if _reads.get() is not None:
            _reads.get()[os.fspath(path)] = text
    finally:
        if os.path.exists(tmp.name):
            os.unlink(tmp.name)


def connector_checks(root=ROOT):
    """Read the last recorded checks. Missing or unreadable entries are unchecked."""
    try:
        data = json.loads(_read(os.path.join(root, CONNECTOR_FILE)))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    checks = {}
    for name in CONNECTORS:
        entry = data.get(name)
        if not isinstance(entry, dict) or entry.get("status") not in CONNECTOR_STATUSES:
            continue
        checked_at = entry.get("checked_at")
        try:
            datetime.strptime(checked_at, "%Y-%m-%dT%H:%M:%SZ")
        except (TypeError, ValueError):
            continue
        checks[name] = {"status": entry["status"], "checked_at": checked_at}
    return checks


def save_connector_checks(root, updates):
    """Replace only checked connectors and keep other checks from earlier sessions."""
    if any(name not in CONNECTORS or status not in CONNECTOR_STATUSES for name, status in updates.items()):
        raise ValueError("Invalid connector name or status.")
    with workspace_lock(root):
        checks = connector_checks(root)
        checked_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        checks.update({name: {"status": status, "checked_at": checked_at} for name, status in updates.items()})
        _write(os.path.join(root, CONNECTOR_FILE), json.dumps(checks, indent=2) + "\n")
    return checks


def _strip_fences(md):
    """Blank out fenced code blocks without changing line numbers or offsets."""
    return MARKDOWN_FENCE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), md)


def _blocks(md, head):
    """[(match, start, end)]; end is the next ## heading or --- line."""
    clean = _strip_fences(md)
    out = []
    for m in head.finditer(clean):
        nxt = re.compile(r"^(## |---\s*$)", re.M).search(clean, m.end())
        out.append((m, m.start(), nxt.start() if nxt else len(md)))
    return out


def _fields(block):
    f, extra = {}, {"Update": [], "Supplement": []}
    for k, v in FIELD.findall(_strip_fences(block)):
        k = k.strip()
        if k in extra:
            extra[k].append(v.strip())
        elif k not in f:
            f[k] = v.strip()
    return f, extra


def _last_date(lines):
    for u in reversed(lines):
        m = re.match(r"(\d{4}-\d{2}-\d{2})", u)
        if m:
            return m.group(1)
    return None


def _now():
    n = datetime.now()
    return n.strftime("%Y-%m-%d"), n.strftime("%Y-%m-%d %H:%M")


def _clean(text, limit=1000):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def _updated_block(md, head, match_id, edit):
    for m, s, e in _blocks(md, head):
        if match_id(m):
            block = edit(md[s:e].rstrip("\n"))
            md = md[:s] + block + "\n\n" + md[e:].lstrip("\n")
            return md.rstrip("\n") + "\n"
    raise ValueError("Can't find this entry. The file may have just changed; refresh and try again.")


def _replace_block(path, head, match_id, edit):
    _write(path, _updated_block(_read(path), head, match_id, edit))


def _set_field(block, key, value):
    m = re.search(rf"^- {re.escape(key)}: ?(.*)$", _strip_fences(block), re.M)
    old = m.group(1).strip() if m else ""
    if m:
        block = block[:m.start()] + f"- {key}: {value}" + block[m.end():]
    else:
        block += f"\n- {key}: {value}"
    return block, old


def archives(name):
    """Monthly archive files for one kind of entry, e.g. memory/archive/2026-11-open-items.md."""
    return sorted(glob.glob(os.path.join(ARCHIVE_DIRS[name], f"[0-9][0-9][0-9][0-9]-[0-9][0-9]-{name}.md")))


def _locate(paths, head, match_id):
    for p in paths:
        if any(match_id(m) for m, _, _ in _blocks(_read(p), head)):
            return p
    return None


def _cut_block(md, s, e):
    return re.sub(r"\n{3,}", "\n\n", (md[:s] + md[e:].lstrip("\n")).rstrip("\n")) + "\n"


def _restore(path, main, head, match_id):
    """Move one archived entry back into the main file (the designer touched it, so it is live again)."""
    md = _read(path)
    for m, s, e in _blocks(md, head):
        if match_id(m):
            block = md[s:e].strip("\n")
            previous = _read(main)
            _write(main, previous.rstrip("\n") + "\n\n" + block + "\n")
            try:
                _write(path, _cut_block(md, s, e))
            except OSError:
                _write(main, previous)
                raise
            return
    raise ValueError("Can't find this entry. The file may have just changed; refresh and try again.")


def _active(main, name, head, match_id):
    p = _locate([main] + archives(name), head, match_id)
    if p is None:
        raise ValueError("Can't find this entry. The file may have just changed; refresh and try again.")
    if p != main:
        _restore(p, main, head, match_id)
    return main


def _skip_dir(d):
    return d in SKIP_DIRS or d.startswith((".", "_")) or "archive" in d.lower()


def _walk_workspace():
    """Every folder under workspaces/ that holds a status.md. Relative paths."""
    out = []
    if not os.path.isdir(WORKSPACE):
        return out
    for dirpath, dirnames, filenames in os.walk(WORKSPACE):
        dirnames[:] = [d for d in dirnames if not _skip_dir(d)]
        if "status.md" in filenames:
            out.append(os.path.relpath(dirpath, WORKSPACE))
    return sorted(out)


def _ws_file(rel, name):
    """Resolve a requirement file and confirm it is inside workspaces/ and already exists."""
    if name not in ("status.md", "decisions.md"):
        raise ValueError("This file can't be written from the dashboard.")
    p = os.path.realpath(os.path.join(WORKSPACE, rel, name))
    if not p.startswith(os.path.realpath(WORKSPACE) + os.sep) or not os.path.isfile(p):
        raise ValueError("Can't find this file.")
    return p


def workspace_folder_path(folder):
    """Resolve a requirement folder inside workspaces/ and confirm it is an existing directory there."""
    if not isinstance(folder, str):
        raise ValueError("Folder path must be text.")
    cleaned = folder.strip()
    if not cleaned or os.path.isabs(cleaned):
        raise ValueError("Invalid workspace folder.")
    ws_root = os.path.realpath(WORKSPACE)
    target = os.path.realpath(os.path.join(ws_root, cleaned))
    if not target.startswith(ws_root + os.sep) or not os.path.isdir(target):
        raise ValueError("Can't find this folder inside workspaces/.")
    return target


def workspace_file_path(path):
    """Resolve a file inside workspaces/ for read-only viewing. Hidden files and folders are refused."""
    if not isinstance(path, str):
        raise ValueError("File path must be text.")
    parts = path.replace("\\", "/").split("/")
    if os.path.isabs(path) or any(p in ("", ".", "..") or p.startswith(".") for p in parts):
        raise ValueError("Can't find this file inside workspaces/.")
    ws_root = os.path.realpath(WORKSPACE)
    target = os.path.realpath(os.path.join(ws_root, *parts))
    if not target.startswith(ws_root + os.sep) or not os.path.isfile(target):
        raise ValueError("Can't find this file inside workspaces/.")
    return target


def _section(md, title):
    m = re.search(rf"^## {re.escape(title)}[^\n]*\n(.*?)(?=^## |\Z)", md, re.M | re.S)
    return m.group(1).strip() if m else ""


def _set_field_text(md, key, value):
    """Change only the line in the header field block (before the first ##)."""
    cut = md.find("\n## ")
    top, rest = (md, "") if cut < 0 else (md[:cut], md[cut:])
    body = top.rstrip("\n")
    changed, old = _set_field(body, key, value)
    return changed + top[len(body):] + rest, old


def append_update(md, line):
    """Add one "- date · source · text" line at the end of ## Updates (created when missing)."""
    m = re.search(r"^## Updates[^\n]*\n", md, re.M)
    if m:
        nxt = re.search(r"^## ", md[m.end():], re.M)
        at = m.end() + (nxt.start() if nxt else len(md) - m.end())
        md = md[:at].rstrip("\n") + "\n" + line + "\n" + ("\n" + md[at:] if md[at:] else "")
    else:
        md = md.rstrip("\n") + "\n\n## Updates\n\n" + line + "\n"
    return md.rstrip("\n") + "\n"


def _table_cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _cell(value):
    return re.sub(r"\s+", " ", str(value if value is not None else "")).replace("|", "/").strip()[:500]


def _append_section(md, section, lines):
    """Append lines at the end of a ## section (created at the end when missing)."""
    m = re.search(rf"^## {re.escape(section)}[ \t]*\n", md, re.M)
    if not m:
        return md.rstrip("\n") + f"\n\n## {section}\n\n" + "\n".join(lines) + "\n"
    nxt = SECTION_START.search(md, m.end())
    at = nxt.start() if nxt else len(md)
    body = md[m.end():at].rstrip("\n")
    return md[:m.end()] + (body + "\n" if body.strip() else "\n") + "\n".join(lines) + "\n" + ("\n" + md[at:] if md[at:] else "")


def _mtime(path):
    """Modified time as 'YYYY-MM-DD HH:MM' (local), or '' when it can't be read."""
    try:
        return datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M")
    except OSError:
        return ""
