"""Context for conversations, uploads and profile settings."""
import json
import os
import re
from datetime import datetime, timezone
from schema import ACTIVE_FILE, ACTIVE_HOURS, REQUIREMENT_ID, SECTION_START
from wb_index import _folder_requirement
from wb_records import (
    PROFILE, ROOT, WORKSPACE, _clean, _mtime, _now, _read, _append_section, _section, _set_field_text,
    _write, _ws_file, append_update, workspace_lock,
)


SESSION_ID = re.compile(r"[A-Za-z0-9_-]{8,80}")


def _active_path(root=ROOT):
    return os.path.join(root, ACTIVE_FILE)


def _active_load(root=ROOT):
    try:
        data = json.loads(_read(_active_path(root)) or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _active_fresh(entry, now=None):
    try:
        at = datetime.strptime(entry["at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (KeyError, TypeError, ValueError):
        return False
    now = now or datetime.now(timezone.utc)
    return 0 <= (now - at).total_seconds() <= ACTIVE_HOURS * 3600


def set_active(session, requirement_id, root=ROOT):
    """Record that this conversation works on this requirement (or clear it with requirement_id="")."""
    if not SESSION_ID.fullmatch(session or ""):
        return False
    path = _active_path(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with workspace_lock(root):
        data = {k: v for k, v in _active_load(root).items() if isinstance(v, dict) and _active_fresh(v)}
        if requirement_id:
            data[session] = {"requirement": requirement_id,
                             "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        else:
            data.pop(session, None)
        _write(path, json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    import history
    history._ignore_in_designer_git(root)
    return True


def active_requirement(session, root=ROOT):
    """The requirement ID this conversation works on, or "" (none recorded, or older than ACTIVE_HOURS)."""
    entry = _active_load(root).get(session or "")
    return entry["requirement"] if isinstance(entry, dict) and _active_fresh(entry) else ""


MATERIALS = "materials"
MATERIAL_TYPES = {".pdf": (b"%PDF",), ".docx": (b"PK\x03\x04",), ".png": (b"\x89PNG",), ".jpg": (b"\xff\xd8\xff",),
                  ".jpeg": (b"\xff\xd8\xff",), ".md": (), ".txt": ()}
MATERIAL_MAX = 25 * 1024 * 1024
MATERIALS_TOTAL_MAX = 200 * 1024 * 1024
SESSIONS_FILE = ".design-brain/sessions.json"
MAX_LINKED = 200   # conversations kept per requirement


def _material_name(name):
    base = os.path.basename(str(name or "").replace("\\", "/")).lower()
    stem, ext = os.path.splitext(base)
    stem = re.sub(r"[^a-z0-9]+", "-", stem).strip("-")[:70].rstrip("-") or "file"
    if ext not in MATERIAL_TYPES:
        raise ValueError("Only PDF, DOCX, Markdown, text, PNG, and JPG files can be uploaded.")
    return stem, ext


def _materials_dir(req):
    folder = os.path.dirname(_ws_file(req["folder"], "status.md"))
    target = os.path.join(folder, MATERIALS)
    if os.path.islink(target) or (os.path.exists(target) and not os.path.isdir(target)):
        raise ValueError("materials/ must be a plain folder inside the requirement folder.")
    return target


def materials(req):
    """Files in the requirement's materials/ folder: [{name, path, size, mtime}]."""
    if not req.get("folder"):
        return []
    target = os.path.join(WORKSPACE, req["folder"], MATERIALS)
    if os.path.islink(target) or not os.path.isdir(target):
        return []
    out = []
    for name in sorted(os.listdir(target), key=str.lower):
        p = os.path.join(target, name)
        if name.startswith(".") or os.path.islink(p) or not os.path.isfile(p):
            continue
        out.append({"name": name, "path": f"{req['folder'].replace(os.sep, '/')}/{MATERIALS}/{name}",
                    "size": os.path.getsize(p), "mtime": _mtime(p)})
    return out


def save_material(requirement, name, data):
    """Save an uploaded file under the requirement's materials/ (new files only). Returns the saved name."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise ValueError("The file is empty.")
    if len(data) > MATERIAL_MAX:
        raise ValueError("Files can be at most 25 MB.")
    stem, ext = _material_name(name)
    magic = MATERIAL_TYPES[ext]
    if magic and not any(data.startswith(m) for m in magic):
        raise ValueError("The file's contents don't match its extension.")
    if not magic:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("Text files must be UTF-8.") from None
    today, _ = _now()
    with workspace_lock():
        req = _folder_requirement(requirement)
        target = _materials_dir(req)
        used = sum(m["size"] for m in materials(req))
        if used + len(data) > MATERIALS_TOTAL_MAX:
            raise ValueError("materials/ can hold at most 200 MB per requirement.")
        os.makedirs(target, exist_ok=True)
        real = os.path.realpath(target)
        if not real.startswith(os.path.realpath(WORKSPACE) + os.sep):
            raise ValueError("materials/ is outside workspaces/.")
        saved, n = stem + ext, 2
        while os.path.lexists(os.path.join(real, saved)):
            saved, n = f"{stem}-{n}{ext}", n + 1
        fd = os.open(os.path.join(real, saved), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        with os.fdopen(fd, "wb") as f:
            f.write(bytes(data))
        path = _ws_file(req["folder"], "status.md")
        _write(path, append_update(_read(path), f"- {today} · dashboard · Material added: {saved}"))
    return saved


PROFILE_TOP = ("Name", "Aliases", "Role", "Timezone", "Location")
PROFILE_LANGUAGES = {"Document language": "Conversation and documents", "Prototype language": "Prototype interface copy"}
PROFILE_SECTIONS = ("Platform", "Design options")
PROFILE_SETTABLE = PROFILE_TOP + tuple(PROFILE_LANGUAGES) + PROFILE_SECTIONS


def profile_settings(text=None):
    """The fields the settings page shows, from personal/profile.md ("—" when missing)."""
    md = _read(PROFILE) if text is None else text
    top = md.split("\n## ", 1)[0]
    out = {}
    for key in PROFILE_TOP:
        m = re.search(rf"^- {key}:[ \t]*(.*)$", top, re.M)
        out[key] = m.group(1).strip() if m else "—"
    languages = _section(md, "Languages")
    for key, label in PROFILE_LANGUAGES.items():
        m = re.search(rf"^- {re.escape(label)}(?: \([^\n]*\))?:[ \t]*(.*)$", languages, re.M)
        out[key] = m.group(1).strip() if m else "—"
    for key in PROFILE_SECTIONS:
        out[key] = _section(md, key).strip() or "—"
    return out


def set_profile(field, value):
    """Change one settings-page field in personal/profile.md, keeping every other line."""
    if field not in PROFILE_SETTABLE:
        raise ValueError(f"Field must be one of: {', '.join(PROFILE_SETTABLE)}.")
    value = _clean(value, 500 if field in PROFILE_SECTIONS else 120) or "—"
    if field in PROFILE_TOP + tuple(PROFILE_LANGUAGES) and value.startswith("#"):
        raise ValueError("The value can't start with #.")
    if field in PROFILE_SECTIONS and re.search(r"^#", value, re.M):
        raise ValueError("Lines can't start with #.")
    with workspace_lock():
        md = _read(PROFILE)
        if not md:
            raise ValueError("personal/profile.md is missing; run onboarding first.")
        if field in PROFILE_TOP:
            md, _ = _set_field_text(md, field, value)
        elif field in PROFILE_LANGUAGES:
            label = PROFILE_LANGUAGES[field]
            m = re.search(rf"^- {re.escape(label)}((?: \([^\n]*\))?):[ \t]*.*$", md, re.M)
            if m:
                md = md[:m.start()] + f"- {label}{m.group(1)}: {value}" + md[m.end():]
            else:
                md = _append_section(md, "Languages", [f"- {label}: {value}"])
        else:
            m = re.search(rf"^## {re.escape(field)}[ \t]*\n", md, re.M)
            if m:
                nxt = SECTION_START.search(md, m.end())
                end = nxt.start() if nxt else len(md)
                md = md[:m.end()] + "\n" + value + "\n\n" + md[end:].lstrip("\n")
            else:
                md = md.rstrip("\n") + f"\n\n## {field}\n\n{value}\n"
        _write(PROFILE, re.sub(r"\n{3,}", "\n\n", md).rstrip("\n") + "\n")


def _sessions_load(path):
    try:
        data = json.loads(_read(path) or "{}")
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def sessions(req_id, root=ROOT, include_hidden=False):
    """Conversations linked to a requirement, most recently active first. Only ids and times are stored:
    nothing the designer typed is kept in the workspace."""
    entries = _sessions_load(os.path.join(root, SESSIONS_FILE)).get(req_id)
    out = [e for e in entries or [] if isinstance(e, dict) and isinstance(e.get("session"), str)
           and (include_hidden or not e.get("hidden"))]
    return sorted(out, key=lambda e: str(e.get("last_at", "")), reverse=True)


def link_session(req_id, session=None, root=ROOT, unhide=False):
    """Link a Claude conversation to a requirement in sessions.json. The conversation is the current one
    (CLAUDE_CODE_SESSION_ID) unless given. Returns True when linked; quietly False without a session id.
    unhide: linked again on purpose (/req), so a conversation the designer unlinked shows again."""
    session = os.environ.get("CLAUDE_CODE_SESSION_ID", "") if session is None else session
    if not REQUIREMENT_ID.fullmatch(req_id or "") or not SESSION_ID.fullmatch(session or ""):
        return False
    path = os.path.join(root, SESSIONS_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with workspace_lock(root):
        data = _sessions_load(path)
        entries = data.get(req_id) if isinstance(data.get(req_id), list) else []
        entry = next((e for e in entries if isinstance(e, dict) and e.get("session") == session), None)
        if entry:
            entry["last_at"] = now
            if unhide:
                entry["hidden"] = False
        else:
            entries.append({"session": session, "first_at": now, "last_at": now, "hidden": False})
        data[req_id] = entries[-MAX_LINKED:]
        _write(path, json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    import history
    history._ignore_in_designer_git(root)
    return True
