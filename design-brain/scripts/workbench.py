"""Read and write logic for the dashboard. board.py reads through it; dashboard-server.py writes through it.

The workspace root is the designer's own folder (DESIGN_BRAIN_WORKSPACE, or the current directory).
This module only writes these files inside it (every path is checked first):
- memory/open-items.md        to-dos and waits (status, linked requirement, new items, supplements)
- memory/decisions.md         cross-requirement conventions (Status line, supplements)
- memory/dismissals.md        AI findings discarded on the dashboard, and processing status
- memory/preferences.md       only when accepting a dismissal-based preference through the CLI
- .design-brain/connectors.json   last connector checks (written by workspace.py)
- workspaces/**/status.md and decisions.md that already exist (ID, Column, Status, updates, supplements,
  links under ## Assets in status.md)
- workspaces/**/review-feedback.md and decisions.md (feedback intake and the designer's outcomes)
- a new requirement (New requirement or Start on the dashboard, or the workbench.py new command): one folder
  under its product line, with an optional quarter level, holding only status.md, or status.md added to an
  existing folder under workspaces/ that has none

Command line (for skills; prints the folder, exits 1 with the reason on failure):
  python3 <plugin>/scripts/workbench.py new --root <workspace> --name "<title>" --product "<product line>"
      [--quarter 2027-Q1] [--slug short-name] [--column "In progress"] [--source conversation] [--via design-brain]
  Omit --quarter to use a matching roadmap row's Quarter, or leave out the quarter level when none is available.
  Pass an empty --quarter to skip the quarter level even when the roadmap has one.
  python3 <plugin>/scripts/workbench.py backfill-requirement-ids --root <workspace>
  Backfill updates only ID and Roadmap (adding "· Row: <name>") in status.md and Requirement on existing items and decisions.
  python3 <plugin>/scripts/workbench.py link --root <workspace> --requirement <ID or title> --url <link>
      [--stage input|research|direction|flow|lofi|review|hifi] [--title "<title>"] [--kind Figma|PRD|Jira|Doc|Link] [--remove]
  Adds the link under ## Assets in status.md (or removes it), filed under a design stage (default: input).
  The kind is taken from the domain when left out.
  python3 <plugin>/scripts/workbench.py pending-changes --root <workspace> --requirement <ID or title>
      [--apply-decisions <id> ...] [--apply-feedback <FB-id> ...] [--version "<prototype version>"]
  Lists open decisions (Not in design yet / Unconfirmed) and unresolved feedback (New / To discuss) for one
  requirement, or batch-marks confirmed decisions as In design and feedback as Changed with the prototype version.
  python3 <plugin>/scripts/workbench.py siblings --root <workspace> (--requirement <ID or title> | --product "<product line>")
  Lists other active (non-Closed) requirements under the same product line for cross-requirement conflict checks.
  python3 <plugin>/scripts/workbench.py design-taste --root <workspace> [--accept <EVIDENCE_ID> ... --rule "<approved rule>"]
  Lists recurring review feedback themes that reached 3+ distinct signals, or saves a designer-approved rule to
  personal/design-taste.md with its evidence receipt.
  python3 <plugin>/scripts/workbench.py export --root <workspace> --requirement <ID or title> [--output <file.zip>]
  Exports one requirement folder as a clean offline handover zip (with HANDOVER-README.md; excludes hidden files,
  build junk, and all personal/memory/records workspace folders).
  python3 <plugin>/scripts/workbench.py scope list|add|confirm|remove|resolve|miss|hit --root <workspace> --requirement <ID>
      [--kind person|channel|meeting|doc|keyword --value "<name>" --link <url> --role PM --state proposed|confirmed]
  Scope entries under ## Scope in status.md (removed ones go to research.md ## Excluded). `list` also prints the
  effective capabilities and, in Claude, records that this conversation works on the requirement (hooks/capability_guard.py).
  python3 <plugin>/scripts/workbench.py capability --root <workspace> --scope workspace|requirement [--requirement <ID>]
      --name "Zoom assets"|"Online data"|"Continuous tracking" --value On|Off
  python3 <plugin>/scripts/workbench.py research-log --root <workspace> --requirement <ID>   (JSON on stdin)
  python3 <plugin>/scripts/workbench.py active --root <workspace> [--clear]
  python3 <plugin>/scripts/workbench.py tracking-targets --root <workspace> [--requirement <ID>]
  Requirements continuous tracking should search now (read only; does not mark the conversation like scope list).
  python3 <plugin>/scripts/workbench.py new-input --root <workspace> --requirement <ID> --source board|zoom --text "<what changed>"
  python3 <plugin>/scripts/workbench.py handle-input --root <workspace> --requirement <ID> --input NI-003 --outcome v4|ignored
  New input flags something that may change the design (Updates in status.md); it never changes the design or Column.
  python3 <plugin>/scripts/workbench.py history <command> --root <workspace> ...
  Version history (Design Git) of requirement folders; the commands are in scripts/history.py.
  python3 <plugin>/scripts/workbench.py item add|update|check --root <workspace> ...
  Locked, validated writes to memory/open-items.md (respects dashboard-owned closures and To confirm bar).
  python3 <plugin>/scripts/workbench.py decision add|update|overturn --root <workspace> ...
  Locked, validated writes to memory/decisions.md or workspaces/<req>/decisions.md (newest first).
  python3 <plugin>/scripts/workbench.py note resolve --root <workspace> --path <rel.md> --line <N> --summary "<what changed>"
  Atomically marks a (pending AI) dashboard supplement as (processed) and appends a dashboard note Update line.
  python3 <plugin>/scripts/workbench.py today-write --root <workspace> --json -
  Validates and writes memory/today.md from JSON on stdin (timestamp, headings, coverage, pending suggestions).
  python3 <plugin>/scripts/workbench.py preference list|add|set-schedule|remove --root <workspace> ...
  Structured read/write for memory/preferences.md (sectioned, backward compatible with legacy unsectioned files).
- archive files in memory/archive/ (restore an entry or backfill its Requirement field)

archive.py moves entries closed for more than 3 days into monthly archive files; this module reads them back.
records/archive/ holds requirements that ended without a folder; read only.
The file formats are defined in rules/formats.md in the plugin. Change both together.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import zipfile
from contextlib import contextmanager
from datetime import datetime, timezone
from urllib.parse import unquote, urlsplit

if os.name == "nt":
    import msvcrt
else:
    import fcntl

if __name__ == "__main__" and "--root" in sys.argv[:-1]:
    os.environ["DESIGN_BRAIN_WORKSPACE"] = os.path.abspath(sys.argv[sys.argv.index("--root") + 1])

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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schema import (  # noqa: E402
    ADMIN_PREFIX, ARCHIVE_DAYS, ASSET_LINK, ASSETS_HEAD, CLOSED, COLUMNS,
    CONNECTOR_FILE, CONNECTOR_STATUSES, CONNECTORS, DATA_TOOLS, DECISION_ACTIONS, DECISION_ID, DECISION_STATUSES, OPTIONAL_CONNECTORS,
    DECISION_FIELDS, DECISION_HEAD, DELIVERED, DESIGN_FILES, DISCARD_UPDATE,
    DISMISSAL_ID, DISMISSAL_REASONS, DISMISSAL_ROW, DISMISSAL_THRESHOLD,
    FEEDBACK_FIELDS, FEEDBACK_FILE, FEEDBACK_HEAD, FEEDBACK_OUTCOMES,
    FEEDBACK_NEW, FEEDBACK_SOURCES, FEEDBACK_UNRESOLVED, FIELD, FIELD_LABEL, IN_DESIGN, IN_PROGRESS,
    ITEM_ACTIONS, ITEM_FIELDS, ITEM_HEAD, LINK_KINDS, LINK_STAGES, MARKDOWN_FENCE,
    NO_DISMISSAL_REASON, NOT_IN_DESIGN, NOT_STARTED, OPEN, OVERTURNED,
    PENDING, PREFERENCE_DISMISSALS, PREFERENCE_SECTIONS, PROCESSED, PROFILE_FIELDS, PROPOSED,
    R_STATUSES, RECORD_FILES, REQ_HEAD, REQUIREMENT_FIELD, REQUIREMENT_ID, ROADMAP_ROW,
    SECTION_START, SKIP_DIRS, SNAPSHOT_FIELDS, STATUS_FIELDS, TABLE_START,
    TASTE_EVIDENCE_ID, TASTE_RECEIPTS, TASTE_THEMES, TASTE_THRESHOLD,
    UNCONFIRMED, W_STATUSES, WAITING,
    ACTIVE_FILE, ACTIVE_HOURS, CAPABILITIES, CAPABILITY_VALUES, RESEARCH_FILE, RESEARCH_LINES,
    HANDLED, INPUT_SOURCES, NEW_INPUT, ITEM_SOURCE_COLUMNS, SNAPSHOT_QUARTERS, UNSCHEDULED,
    RESEARCH_STATUS_HEADER, RESEARCH_STATUSES, SCOPE_HEAD, SCOPE_KINDS, SCOPE_LINE, SCOPE_NO_HITS_LIMIT, SCOPE_STATES,
)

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


def _read(path):
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read()


def _write(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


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


# ---------- archive ----------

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
            _write(path, _cut_block(md, s, e))
            _write(main, _read(main).rstrip("\n") + "\n\n" + block + "\n")
            return
    raise ValueError("Can't find this entry. The file may have just changed; refresh and try again.")


def _active(main, name, head, match_id):
    p = _locate([main] + archives(name), head, match_id)
    if p is None:
        raise ValueError("Can't find this entry. The file may have just changed; refresh and try again.")
    if p != main:
        _restore(p, main, head, match_id)
    return main


# ---------- requirement folders ----------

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


# ---------- read: design assets ----------

def design_files(rel):
    """The known design files in a requirement folder, then its other top-level .html and .md files."""
    folder = os.path.join(WORKSPACE, rel)
    web = rel.replace(os.sep, "/")
    out = [{"path": f"{web}/{name}", "label": label, "type": name.rsplit(".", 1)[1], "mtime": _mtime(os.path.join(folder, name))}
           for name, label in DESIGN_FILES if os.path.isfile(os.path.join(folder, name))]
    known = {name for name, _ in DESIGN_FILES} | RECORD_FILES | {FEEDBACK_FILE}
    try:
        names = sorted(os.listdir(folder), key=str.lower)
    except OSError:
        names = []
    for name in names:
        if name in known or name.startswith((".", "_")) or not os.path.isfile(os.path.join(folder, name)):
            continue
        ext = name.rsplit(".", 1)[-1].lower()
        if ext in ("html", "md"):
            out.append({"path": f"{web}/{name}", "label": "", "type": ext, "mtime": _mtime(os.path.join(folder, name))})
    return out


def link_kind(url):
    """Figma or Jira from the domain; anything else is a plain link."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if host == "figma.com" or host.endswith(".figma.com"):
        return "Figma"
    if host.startswith("jira.") or ".jira." in host or (host.endswith(".atlassian.net") and parts.path.startswith("/browse/")):
        return "Jira"
    return "Link"


def _links(md):
    """Links under ## Assets in status.md."""
    out = []
    for line in _section(md, "Assets").splitlines():
        m = ASSET_LINK.match(line.strip())
        if m:
            kind = m.group(1) if m.group(1) in LINK_KINDS else link_kind(m.group(3))
            stage = m.group(4) if m.group(4) in LINK_STAGES else "input"
            out.append({"kind": kind, "title": m.group(2).strip(), "url": m.group(3), "stage": stage})
    return out


# ---------- read: requirements ----------

def _section(md, title):
    m = re.search(rf"^## {re.escape(title)}[^\n]*\n(.*?)(?=^## |\Z)", md, re.M | re.S)
    return m.group(1).strip() if m else ""


def _timeline(updates):
    """Split each Updates line into date · source · what happened, newest first."""
    out = []
    for i, u in enumerate(updates):
        parts = [p.strip() for p in u.split(" · ", 2)]
        if len(parts) == 3 and re.match(r"\d{4}-\d{2}-\d{2}$", parts[0]):
            date, src, text = parts
        else:
            date, src, text = "", "", u
        out.append({"date": date, "source": src, "text": text, "admin": text.startswith(ADMIN_PREFIX), "i": i})
    out.sort(key=lambda x: (x["date"] or "0000", x["i"]), reverse=True)
    for x in out:
        del x["i"]
    return out


def new_inputs(updates):
    """New input entries from Updates lines, each with how it was handled (None while pending)."""
    handled = {}
    for u in updates:
        for m in HANDLED.finditer(u):
            handled[m.group(1)] = m.group(2)
    out = []
    for u in updates:
        m = NEW_INPUT.search(u)
        if m:
            out.append({"id": m.group(1), "source": m.group(3), "text": m.group(4).strip(),
                        "date": u[:10] if re.match(r"\d{4}-\d{2}-\d{2}", u) else "", "handled": handled.get(m.group(1))})
    return out


def _req(id_, name, f, situation, updates, folder, source):
    col = f.get("Column", NOT_STARTED)
    return {
        "id": f.get("ID") or id_, "record_id": f.get("ID", ""),
        "name": name, "column": col if col in COLUMNS else NOT_STARTED,
        "month": f.get("Delivery month", ""), "owner": f.get("Owner", ""), "roadmap": f.get("Roadmap", ""),
        "discussion": f.get("Discussion", ""), "situation": situation, "updates": updates, "timeline": _timeline(updates),
        "folder": folder, "source": source, "last_update": _last_date(updates), "archived": False,
        "files": [], "links": [],
        "inputs": new_inputs(updates),
        "pending_inputs": [x["id"] for x in new_inputs(updates) if not x["handled"]],
    }


def parse_requirements():
    reqs = []
    for rel in _walk_workspace():
        md = _read(os.path.join(WORKSPACE, rel, "status.md"))
        h1 = re.search(r"^# (.+)$", md, re.M)
        top = md.split("\n## ", 1)[0]
        f, _ = _fields(top)
        updates = [l[2:].strip() for l in _section(md, "Updates").splitlines() if l.startswith("- ")]
        r = _req("ws:" + rel, h1.group(1).strip() if h1 else os.path.basename(rel), f,
                 _section(md, "Current situation"), updates, rel, f"workspaces/{rel}/status.md")
        r["files"], r["links"] = design_files(rel), _links(md)
        reqs.append(r)
    live = {r["name"] for r in reqs}
    for path in archives("requirements"):
        md = _read(path)
        for m, s, e in _blocks(md, REQ_HEAD):
            block = md[s:e]
            if "- Column:" not in block:
                continue
            f, extra = _fields(block)
            name = m.group(1).strip()
            if name in live:
                continue
            r = _req("rec:" + name, name, f, f.get("Current situation", ""), extra["Update"], None,
                     os.path.relpath(path, ROOT))
            r["archived"] = True
            reqs.append(r)
    return reqs


def resolve_requirement(value, requirements, *, legacy_decision=False):
    """Prefer a fixed ID. Only accept a name when it identifies one card."""
    if not value or value == "—":
        return None
    matches = [r for r in requirements if r["record_id"] == value]
    if matches or REQUIREMENT_ID.fullmatch(value):
        return matches[0] if len(matches) == 1 else None
    matches = [r for r in requirements if r["name"] == value]
    if not matches and legacy_decision:
        matches = [r for r in requirements if value.startswith(r["name"])]
    return matches[0] if len(matches) == 1 else None


def _active_requirement(value):
    req = resolve_requirement(value, parse_requirements())
    if not req or not req["folder"] or req["column"] == CLOSED:
        raise ValueError("Can't find a unique active requirement.")
    return req


# ---------- read: items ----------

def parse_items():
    items = []
    for path in [ITEMS] + archives("open-items"):
        items += _parse_items(path)
    return items


def _parse_items(path):
    md = _read(path)
    items = []
    for m, s, e in _blocks(md, ITEM_HEAD):
        f, extra = _fields(md[s:e])
        status = f.get("Status", OPEN)
        items.append({
            "id": m.group(1), "title": m.group(2).strip(),
            "kind": "wait" if m.group(1).startswith("W") else "reply",
            "type": f.get("Type", ""), "status": status,
            "open": status == OPEN, "proposed": status == PROPOSED,
            "requirement": f.get("Requirement", ""), "source": f.get("Source", ""),
            "first_seen": f.get("First seen", ""), "note": f.get("Note", ""), "checked": f.get("Last checked", ""),
            "updates": extra["Update"], "supplements": extra["Supplement"],
            "closed_on": None if status in (OPEN, PROPOSED) else _last_date(extra["Update"]),
            "archived": path != ITEMS,
        })
    return items


# ---------- read: decisions ----------

def _decision_files(requirements=None):
    """[(src, path, owning requirement)]: src is 'memory' or a relative requirement folder."""
    files = [("memory", p, None) for p in [DECISIONS] + archives("decisions")]
    requirements = parse_requirements() if requirements is None else requirements
    for r in requirements:
        if r["folder"]:
            p = os.path.join(WORKSPACE, r["folder"], "decisions.md")
            if os.path.isfile(p):
                files.append((r["folder"], p, r))
    return files


def field_issues(requirements):
    """Unknown field labels grouped by workspace-relative path."""
    documents = [(PROFILE, PROFILE_FIELDS, None, SECTION_START), (SNAPSHOT, SNAPSHOT_FIELDS, None, TABLE_START)]
    documents.extend(
        (os.path.join(WORKSPACE, r["folder"], "status.md"), STATUS_FIELDS, None, SECTION_START)
        for r in requirements if r["folder"]
    )
    documents.extend((path, ITEM_FIELDS, ITEM_HEAD, None) for path in [ITEMS] + archives("open-items"))
    documents.extend((path, DECISION_FIELDS, DECISION_HEAD, None) for _, path, _ in _decision_files(requirements))
    for r in requirements:
        if r["folder"]:
            documents.extend((os.path.join(WORKSPACE, r["folder"], name), FEEDBACK_FIELDS, FEEDBACK_HEAD, None)
                             for name in (FEEDBACK_FILE, "decisions.md"))
    archived_fields = STATUS_FIELDS | {"Current situation", "Update"}
    documents.extend((path, archived_fields, REQ_HEAD, None) for path in archives("requirements"))

    issues = []
    for path, allowed, entry_head, header_end in sorted(documents, key=lambda doc: doc[0]):
        text = _strip_fences(_read(path))
        if entry_head:
            spans = [(start, end) for _, start, end in _blocks(text, entry_head)]
        else:
            end = header_end.search(text)
            spans = [(0, end.start() if end else len(text))]
        fields = []
        for start, end in spans:
            for label in FIELD_LABEL.finditer(text, start, end):
                name = label.group(1).strip()
                if name not in allowed or label.group() != f"- {name}:":
                    fields.append({"line": text.count("\n", 0, label.start()) + 1, "label": label.group()})
        if fields:
            issues.append({"path": os.path.relpath(path, ROOT), "fields": fields})
    return issues


def parse_decisions(requirements=None):
    out = []
    for src, path, owner in _decision_files(requirements):
        md = _read(path)
        for m, s, e in _blocks(md, DECISION_HEAD):
            block = md[s:e]
            f, extra = _fields(block)
            st = f.get("Status", "")
            body = re.search(r"^- Points: ?(.*)$\n?((?:^  +- .*\n?)*)", block, re.M)
            points = []
            if body:
                if body.group(1).strip():
                    points.append(body.group(1).strip())
                points += [l.strip()[2:] for l in body.group(2).splitlines() if l.strip()]
            title = f"{m.group(1)} · {m.group(2).strip()}"
            out.append({
                "id": f"{src}::{title}", "record_id": f.get("ID", ""), "src": src, "date": m.group(1), "title": m.group(2).strip(),
                "requirement": (owner["record_id"] or owner["name"]) if owner else f.get("Requirement", ""),
                "source": f.get("Source", ""),
                "impact": f.get("Impact", ""), "points": points, "status": st, "checked": f.get("Last checked", ""),
                "open": (NOT_IN_DESIGN in st or UNCONFIRMED in st) and OVERTURNED not in st,
                "updates": extra["Update"], "supplements": extra["Supplement"],
                "closed_on": _last_date(extra["Update"]),
                "file": os.path.relpath(path, ROOT),
            })
    return out


def _feedback_rows(md):
    for match, start, end in _blocks(md, FEEDBACK_HEAD):
        fields, _ = _fields(md[start:end])
        yield match[1], match[2], fields


def _feedback_path(requirement, name):
    status = _ws_file(requirement["folder"], "status.md")
    path = os.path.join(WORKSPACE, requirement["folder"], name)
    if (not status.startswith(ROOT + os.sep) or not os.path.realpath(path).startswith(ROOT + os.sep)
            or os.path.dirname(os.path.realpath(path)) != os.path.dirname(status)
            or os.path.islink(path) or os.path.islink(path + ".tmp")):
        raise ValueError("Feedback records must be stored in the requirement folder.")
    return path


def parse_feedback(requirement):
    if not requirement["folder"]:
        return []
    rows = {}
    for name in (FEEDBACK_FILE, "decisions.md"):
        path = os.path.realpath(os.path.join(WORKSPACE, requirement["folder"], name))
        if path.startswith(ROOT + os.sep):
            rows.update({id_: (title, fields) for id_, title, fields in _feedback_rows(_read(path))})
    return [{"id": id_, "summary": title, "key": fields.get("Feedback key", ""),
             "source_type": fields.get("Source type", ""), "source": fields.get("Source", ""),
             "first_seen": fields.get("First seen", ""), "outcome": fields.get("Outcome", FEEDBACK_NEW),
             "detail": fields.get("Detail", "")}
            for id_, (title, fields) in rows.items()]


# ---------- write ----------


def _source_type(source):
    """Use the existing source text and link without saving the original source in the log."""
    if source in ("", "—", "-"):
        return "Unknown"
    checks = (
        ("Chat", r"\b(?:chat|message|channel|thread|slack)\b|/chat/|/launch/chat|聊天|消息|群聊|频道"),
        ("Meeting", r"\b(?:meeting|recording|webinar)\b|/rec/|/j/|/meeting/|my\s*notes|会议|纪要|录屏"),
        ("Document", r"\b(?:doc(?:s|ument)?|canvas|figma|roadmap|prd|jira)\b|/doc/|/docs/|文档|路线图"),
    )
    return next((kind for kind, pattern in checks if re.search(pattern, source, re.I)), "Other")


def _dismissal_file(path):
    if os.path.realpath(path) != path or os.path.islink(path + ".tmp"):
        raise ValueError("The dismissal records must be stored inside the workspace.")
    return _read(path)


def _apply_discard(id_, match, edit, reason, today):
    previous = _dismissal_file(DISMISSALS)
    ledger = previous or "# Dismissals\n"

    def record_and_edit(block):
        nonlocal ledger
        fields, history = _fields(block)
        if fields.get("Status") != PROPOSED:
            raise ValueError("Only items marked To confirm can be discarded. Refresh and try again.")
        count = sum(line.endswith(f" · dashboard · {DISCARD_UPDATE}") for line in history["Update"])
        event_id = f"{id_}/{count + 1}"
        if not any(row["id"] == event_id for row in DISMISSAL_ROW.finditer(ledger)):
            source = _source_type(fields.get("Source", ""))
            summary = _clean(ITEM_HEAD.match(block)[2], 160) or id_
            ledger = ledger.rstrip("\n") + f"\n- {today} · {event_id} · {reason or NO_DISMISSAL_REASON} · {source} · Pending · {summary}\n"
        return edit(block)

    updated = _updated_block(_read(ITEMS), ITEM_HEAD, match, record_and_edit)
    # Save the ledger first so a failed ledger write leaves the finding available for retry.
    _write(DISMISSALS, ledger)
    try:
        _write(ITEMS, updated)
    except OSError:
        if previous:
            _write(DISMISSALS, previous)
        else:
            os.unlink(DISMISSALS)
        raise


PREFERENCES_TEMPLATE = (
    "# Preferences\n\n"
    "How the designer likes to work, and feedback on the morning brief. Newest first within each section. "
    "Format: `<plugin>/rules/formats.md`.\n\n"
    "## Morning brief\n\n"
    "## Writing voice\n\n"
    "## Schedule\n\n"
    "## General\n"
)
DESIGN_TASTE_TEMPLATE = (
    "# Design taste & review pitfalls\n\n"
    "Personal design preferences and recurring review pitfalls confirmed by the designer. "
    "Loaded before drafting wireframes and prototypes.\n\n"
    "## Design preferences\n\n"
    "## Recurring review pitfalls\n"
)


def _consumed_receipts(pattern, text):
    """Collect all evidence IDs already recorded in receipt comments (dismissals or feedback)."""
    return {eid for marker in pattern.findall(text) for eid in marker.split()}


def _has_exact_receipt(pattern, text, selected):
    """True when the exact set of evidence IDs is already recorded as a receipt."""
    return any(set(marker.split()) == selected for marker in pattern.findall(text))


def _insert_under_heading(md, heading, line, default_doc):
    """Insert a bullet newest-first under `## <heading>`, preserving legacy content if the heading is absent."""
    base = md if md.strip() else default_doc
    m = re.search(rf"^## {re.escape(heading)}[ \t]*\n?", base, re.M)
    if not m:
        return base.rstrip("\n") + f"\n\n## {heading}\n\n{line}\n"
    head = base[:m.end()].rstrip("\n")
    tail = base[m.end():].lstrip("\n")
    if not tail:
        return f"{head}\n\n{line}\n"
    sep = "\n\n" if tail.startswith("## ") else "\n"
    return f"{head}\n\n{line}{sep}{tail}".rstrip("\n") + "\n"


def _dismissal_groups(ledger, preferences):
    accepted = _consumed_receipts(PREFERENCE_DISMISSALS, preferences)
    pending = [row.groupdict() for row in DISMISSAL_ROW.finditer(ledger)
               if row["state"] == "Pending" and row["id"] not in accepted]
    for reason in DISMISSAL_REASONS:
        rows = [row for row in pending if row["reason"] == reason]
        if len({row["id"].split("/", 1)[0] for row in rows}) >= DISMISSAL_THRESHOLD:
            yield {"reason": reason, "records": rows}


def dismissal_suggestions():
    """Return eligible evidence, which is independent of the open-item archive."""
    with workspace_lock():
        return list(_dismissal_groups(_dismissal_file(DISMISSALS), _dismissal_file(PREFERENCES)))


def accept_dismissal_preference(ids, preference):
    """Save the designer-approved rule and settle just the evidence used in it."""
    selected = set(ids)
    preference = _clean(preference)
    if not preference or "<!-- dismissals:" in preference:
        raise ValueError("Give the exact preference approved by the designer.")
    with workspace_lock():
        ledger = _dismissal_file(DISMISSALS)
        preferences = _dismissal_file(PREFERENCES)
        existing = _has_exact_receipt(PREFERENCE_DISMISSALS, preferences, selected)
        if not existing:
            groups = _dismissal_groups(ledger, preferences)
            if (len({id_.split("/", 1)[0] for id_ in selected}) < DISMISSAL_THRESHOLD
                    or not any(selected <= {row["id"] for row in group["records"]} for group in groups)):
                raise ValueError("Choose at least three different pending findings with the same dismissal reason.")
            today, _ = _now()
            marker = " ".join(sorted(selected))
            line = f"- **{today}**: {preference} <!-- dismissals: {marker} -->"
            os.makedirs(os.path.dirname(PREFERENCES), exist_ok=True)
            _write(PREFERENCES, _insert_under_heading(preferences, PREFERENCE_SECTIONS["brief"], line, PREFERENCES_TEMPLATE))
        # The receipt in preferences makes processing safe to retry even after an interrupted write.
        updated = DISMISSAL_ROW.sub(lambda row: row[0].replace(" · Pending · ", " · Processed · ", 1)
                                    if row["id"] in selected and row["state"] == "Pending" else row[0], ledger)
        if updated != ledger:
            _write(DISMISSALS, updated)


PREF_BULLET = re.compile(r"^- (?:\*\*(\d{4}-\d{2}-\d{2})\*\*:\s*)?(.+?)\s*$")
SCHEDULE_LINE = re.compile(r"^- (?:\*\*\d{4}-\d{2}-\d{2}\*\*:\s*)?Morning brief schedule:.*$", re.M | re.I)


def parse_preferences(md=None):
    """Parse memory/preferences.md into canonical section buckets; legacy unsectioned bullets map to 'general'."""
    text = _read(PREFERENCES) if md is None else md
    heading_to_key = {heading.casefold(): key for key, heading in PREFERENCE_SECTIONS.items()}
    buckets = {key: [] for key in PREFERENCE_SECTIONS}
    current = "general"
    for raw in _strip_fences(text).splitlines():
        h = re.match(r"^## (.+?)\s*$", raw)
        if h:
            current = heading_to_key.get(h.group(1).strip().casefold(), "general")
            continue
        b = PREF_BULLET.match(raw)
        if b:
            buckets[current].append({"date": b.group(1) or "", "text": b.group(2).strip()})
    return buckets


def add_preference(text, *, section="general"):
    """Add a dated preference under the requested section (brief, voice, schedule, general)."""
    if section not in PREFERENCE_SECTIONS:
        raise ValueError(f"Choose section from: {', '.join(PREFERENCE_SECTIONS)}.")
    cleaned = _clean(text, 500)
    if not cleaned:
        raise ValueError("Preference text is empty.")
    heading = PREFERENCE_SECTIONS[section]
    today, _ = _now()
    line = f"- **{today}**: {cleaned}"
    with workspace_lock():
        cur = _read(PREFERENCES)
        existing = parse_preferences(cur)[section]
        if any(entry["text"].casefold() == cleaned.casefold() for entry in existing):
            return {"saved": False, "duplicate": True, "section": section, "text": cleaned}
        os.makedirs(os.path.dirname(PREFERENCES), exist_ok=True)
        _write(PREFERENCES, _insert_under_heading(cur, heading, line, PREFERENCES_TEMPLATE))
    return {"saved": True, "duplicate": False, "section": section, "text": cleaned}


def set_schedule_preference(value):
    """Set or update the morning brief schedule in-place (compatible with legacy unsectioned lines)."""
    val = _clean(value, 200)
    if not val:
        raise ValueError("Give a schedule value such as 'workdays 09:00', 'declined', or 'manual'.")
    today, _ = _now()
    line = f"- **{today}**: Morning brief schedule: {val}"
    with workspace_lock():
        cur = _read(PREFERENCES)
        os.makedirs(os.path.dirname(PREFERENCES), exist_ok=True)
        if SCHEDULE_LINE.search(cur):
            replaced = SCHEDULE_LINE.sub(line, cur, count=1)
            _write(PREFERENCES, replaced.rstrip("\n") + "\n")
            return {"updated": True, "value": val}
        _write(PREFERENCES, _insert_under_heading(cur, PREFERENCE_SECTIONS["schedule"], line, PREFERENCES_TEMPLATE))
    return {"updated": False, "value": val}


def remove_preference(match_text):
    """Remove one uniquely matching preference bullet from memory/preferences.md."""
    needle = _clean(match_text, 300)
    if not needle:
        raise ValueError("Pass --match text to identify the preference to remove.")
    with workspace_lock():
        cur = _read(PREFERENCES)
        lines = cur.splitlines(keepends=True)
        hits = [idx for idx, ln in enumerate(lines)
                if ln.lstrip().startswith("- ") and needle.casefold() in ln.casefold()]
        if not hits:
            raise ValueError(f"No preference line matches {needle!r}.")
        if len(hits) > 1:
            raise ValueError(f"{len(hits)} preference lines match {needle!r}; pass a more specific --match.")
        removed = lines.pop(hits[0]).strip()
        new_text = re.sub(r"\n{3,}", "\n\n", "".join(lines)).rstrip("\n") + "\n"
        _write(PREFERENCES, new_text)
    return {"removed": removed}


def apply(kind, id_, action, note="", requirement="", reason=""):
    """Change one item or decision. kind: item / decision. action: a key above, or 'note' (supplement only).
    requirement: when confirming a proposed item, which requirement to link it to (optional)."""
    note = _clean(note)
    requirement = _clean(requirement, 200)
    actions = ITEM_ACTIONS if kind == "item" else DECISION_ACTIONS if kind == "decision" else None
    if actions is None:
        raise ValueError("Unknown kind.")
    if action != "note" and action not in actions:
        raise ValueError("Unknown action.")
    if action == "note" and not note:
        raise ValueError("The note is empty.")
    if reason != "" and (action != "discard" or reason not in DISMISSAL_REASONS):
        raise ValueError("Choose a valid dismissal reason.")
    today, _ = _now()

    if kind == "item":
        path, head, match = ITEMS, ITEM_HEAD, (lambda m: m.group(1) == id_)
    elif DECISION_ID.fullmatch(id_):
        path, head, match = None, DECISION_HEAD, None
    else:
        src, _, title = id_.partition("::")
        if not title:
            raise ValueError("Can't find this entry. The file may have just changed; refresh and try again.")
        path = DECISIONS if src == "memory" else _ws_file(src, "decisions.md")
        head, match = DECISION_HEAD, (lambda m: f"{m.group(1)} · {m.group(2).strip()}" == title)

    def edit(block):
        if action != "note":
            new = actions[action]
            block, old = _set_field(block, "Status", new)
            what = {"confirm": "confirmed the AI finding", "discard": DISCARD_UPDATE}.get(
                action, f"status set to \"{new}\"")
            block += f"\n- Update: {today} · dashboard · {what}" + (f" (was: {old})" if old and kind == "decision" else "")
        if linked:
            block, old = _set_field(block, "Requirement", linked["record_id"] or linked["name"])
            block += f"\n- Update: {today} · dashboard · linked to requirement \"{linked['name']}\"" + (
                f" (was: {old})" if old and old not in ("—", linked["record_id"], linked["name"]) else "")
        if note:
            block += f"\n- Supplement: {today} · dashboard · {note}{PENDING}"
        return block

    with workspace_lock():
        linked = _active_requirement(requirement) if requirement else None
        if action == "discard":
            _apply_discard(id_, match, edit, reason, today)
            return
        if kind == "decision" and path is None:
            dec_src, dec_path, dec_short, _ = _find_decision(id_, parse_requirements())
            path = DECISIONS if dec_src == "memory" else dec_path
            match = (lambda m, t=dec_short: f"{m.group(1)} · {m.group(2).strip()}" == t)
        if path == ITEMS:
            _active(ITEMS, "open-items", head, match)
        elif path == DECISIONS:
            _active(DECISIONS, "decisions", head, match)
        _replace_block(path, head, match, edit)


def move(req_id, column):
    """Drag a requirement card to another column: change Column and add an Updates line."""
    if column not in COLUMNS:
        raise ValueError("Unknown column.")
    today, _ = _now()
    with workspace_lock():
        matches = [r for r in parse_requirements()
                   if r["id"] == req_id or (r["folder"] and "ws:" + r["folder"] == req_id)]
        if len(matches) != 1:
            raise ValueError("Can't find this requirement. The file may have just changed; refresh and try again.")
        req = matches[0]
        if req["column"] == column:
            return
        if not req["folder"]:
            raise ValueError("This requirement is archived and has no folder; it can't be moved.")
        path = _ws_file(req["folder"], "status.md")
        md = _read(path)
        md, old = _set_field_text(md, "Column", column)
        line = f"- {today} · dashboard · Column: {old} → {column}"
        m = re.search(r"^## Updates[^\n]*\n", md, re.M)
        if m:
            nxt = re.search(r"^## ", md[m.end():], re.M)
            at = m.end() + (nxt.start() if nxt else len(md) - m.end())
            md = md[:at].rstrip("\n") + "\n" + line + "\n" + ("\n" + md[at:] if md[at:] else "")
        else:
            md = md.rstrip("\n") + "\n\n## Updates\n\n" + line + "\n"
        _write(path, md.rstrip("\n") + "\n")


def _folder_requirement(value):
    """A requirement with a folder, by its dashboard id, fixed ID, or exact title."""
    reqs = parse_requirements()
    matches = [r for r in reqs if r["id"] == value or (r["folder"] and "ws:" + r["folder"] == value)]
    if not matches:
        found = resolve_requirement(value, reqs)
        matches = [found] if found else []
    if len(matches) != 1:
        raise ValueError("Can't find this requirement. The file may have just changed; refresh and try again.")
    if not matches[0]["folder"]:
        raise ValueError("This requirement is archived and has no folder.")
    return matches[0]


def _clean_url(url):
    url = str(url or "").strip().replace("(", "%28").replace(")", "%29")
    if len(url) > 2000 or not re.fullmatch(r"https?://[^\s<>\[\]]+", url) or not urlsplit(url).hostname:
        raise ValueError("Paste a full link that starts with http:// or https://.")
    return url


def _figma_file_key(url):
    parts = urlsplit(url)
    if link_kind(url) != "Figma":
        return ""
    segments = parts.path.strip("/").split("/")
    if len(segments) < 2 or segments[0] not in ("design", "file", "board", "slides", "make"):
        return ""
    key = segments[3] if len(segments) >= 4 and segments[2] == "branch" else segments[1]
    return key if re.fullmatch(r"[A-Za-z0-9]+", key) else ""


def _figma_assets(requirement):
    return [{**link, "file_key": _figma_file_key(link["url"])}
            for link in requirement["links"] if link_kind(link["url"]) == "Figma"]


def feedback_context(requirement):
    """List the scoped Figma files and existing feedback for one requirement."""
    with workspace_lock():
        req = _folder_requirement(requirement)
        return {"requirement": req["id"], "name": req["name"], "figma_assets": _figma_assets(req),
                "feedback": parse_feedback(req)}


def _feedback_input(row, file_keys):
    if not isinstance(row, dict) or row.get("source_type") not in FEEDBACK_SOURCES:
        raise ValueError("Choose a valid feedback source type.")
    source_type = row["source_type"]
    summary = _clean(row.get("summary"), 240) if isinstance(row.get("summary"), str) else ""
    if not summary:
        raise ValueError("Give the feedback a short summary.")
    if source_type == "AI review":
        source = row.get("source", "")
        if not isinstance(source, str) or not re.fullmatch(r"review-lofi\.md#round-[1-9]\d*", source):
            raise ValueError("Use review-lofi.md#round-N for AI review feedback.")
    elif source_type == "Prototype pin":
        source = row.get("source", "")
        if not isinstance(source, str) or not re.fullmatch(r"prototype-(?:lofi|hifi)/index\.html#[A-Za-z0-9_.:-]{1,160}", source):
            raise ValueError("Use prototype-lofi/index.html#pin-N or prototype-hifi/index.html#pin-N for prototype pin feedback.")
    else:
        source = _clean_url(row.get("source"))
    if source_type == "Figma comment":
        file_key = _figma_file_key(source)
        thread_id = str(row.get("thread_id") or "")
        if file_key not in file_keys or not re.fullmatch(r"[A-Za-z0-9_-]{1,160}", thread_id):
            raise ValueError("Figma feedback must identify a thread on an attached Figma file.")
        key = f"figma:{file_key}:{thread_id}"
    else:
        fingerprint = f"{source_type}\n{source}\n{summary.casefold()}"
        key = hashlib.sha256(fingerprint.encode()).hexdigest()
    return key, source_type, source, summary


def _feedback_block(id_, summary, key, source_type, source, first_seen):
    return (f"## Feedback · {id_} · {summary}\n"
            f"- Feedback key: {key}\n- Source type: {source_type}\n- Source: {source}\n- First seen: {first_seen}")


def import_feedback(requirement, rows):
    """Record new feedback without revising earlier intake or the designer's outcomes."""
    if not isinstance(rows, list):
        raise ValueError("Expected a JSON array of feedback records.")
    with workspace_lock():
        req = _folder_requirement(requirement)
        path = _feedback_path(req, FEEDBACK_FILE)
        file_keys = {asset["file_key"] for asset in _figma_assets(req) if asset["file_key"]}
        incoming = [_feedback_input(row, file_keys) for row in rows]
        existing = parse_feedback(req)
        known = {row["key"] for row in existing}
        number = max((int(row["id"].split("-", 1)[1]) for row in existing), default=0)
        added = []
        blocks = []
        today, _ = _now()
        for key, source_type, source, summary in incoming:
            if key in known:
                continue
            known.add(key)
            number += 1
            id_ = f"FB-{number:03d}"
            blocks.append(_feedback_block(id_, summary, key, source_type, source, today))
            added.append(id_)
        if blocks:
            header = _read(path).rstrip() or f"# Review feedback: {req['name']}"
            _write(path, header + "\n\n" + "\n\n".join(blocks) + "\n")
        return {"added": added, "duplicates": len(incoming) - len(added)}


def _resolve_feedback_locked(req, id_, outcome, detail="", *, via="dashboard"):
    """Record a feedback outcome while holding workspace_lock(). Returns True if changed."""
    detail = _clean(detail, 500)
    if outcome not in FEEDBACK_OUTCOMES:
        raise ValueError("Choose a feedback outcome.")
    if outcome == "Changed" and not detail:
        raise ValueError("Enter the prototype version that includes the change.")
    if outcome == "Won't change" and not detail:
        raise ValueError("Enter why you won't make this change.")
    path = _feedback_path(req, "decisions.md")
    row = next((row for row in parse_feedback(req) if row["id"] == id_), None)
    if row is None:
        raise ValueError(f"Can't find feedback {id_}. Refresh and try again.")
    if (row["outcome"], row["detail"]) == (outcome, detail):
        return False
    today, _ = _now()
    update = f"\n- Update: {today} · {via} · {outcome}" + (f" · {detail}" if detail else "")

    def edit(block):
        block, _ = _set_field(block, "Outcome", outcome)
        block, _ = _set_field(block, "Detail", detail)
        return block + update

    md = _read(path)
    if row["outcome"] == FEEDBACK_NEW:
        md = md.rstrip() or f"# Decisions: {req['name']}\n\nMaintained by Chief of Staff (Design Brain plugin). Format: <plugin>/rules/formats.md."
        block = _feedback_block(id_, row["summary"], row["key"], row["source_type"], row["source"], row["first_seen"])
        _write(path, md + "\n\n" + edit(block) + "\n")
    else:
        _write(path, _updated_block(md, FEEDBACK_HEAD, lambda match: match[1] == id_, edit))
    return True


def resolve_feedback(requirement, id_, outcome, detail="", *, via="dashboard"):
    """Confirm a finding and record the selected outcome in the requirement's decisions.md."""
    with workspace_lock():
        req = _folder_requirement(requirement)
        _resolve_feedback_locked(req, id_, outcome, detail, via=via)


def _requirement_decisions(req, requirements):
    """All decisions belonging to one requirement (local decisions.md plus linked memory/decisions.md)."""
    out = []
    for decision in parse_decisions(requirements):
        if decision["src"] == req["folder"]:
            out.append(decision)
            continue
        matched = resolve_requirement(decision["requirement"], requirements, legacy_decision=True)
        if matched and matched["id"] == req["id"]:
            out.append(decision)
    return out


def pending_changes(requirement):
    """List open decisions (Not in design yet / Unconfirmed) and unresolved feedback for one requirement."""
    with workspace_lock():
        requirements = parse_requirements()
        req = _folder_requirement(requirement)
        decisions = [
            {
                "id": d["id"], "record_id": d["record_id"], "date": d["date"], "title": d["title"], "status": d["status"],
                "points": d["points"], "impact": d["impact"], "source": d["source"], "file": d["file"],
            }
            for d in _requirement_decisions(req, requirements) if d["open"]
        ]
        feedback = [
            row for row in parse_feedback(req)
            if row["outcome"] in FEEDBACK_UNRESOLVED
        ]
        return {
            "requirement": req["id"],
            "name": req["name"],
            "folder": f"workspaces/{req['folder']}",
            "files": [f["path"] for f in req["files"]],
            "links": req["links"],
            "decisions": decisions,
            "feedback": feedback,
        }


def apply_pending_changes(requirement, *, decision_ids=None, feedback_ids=None, version="", via="apply-changes"):
    """Batch-mark designer-confirmed decisions as In design and feedback items as Changed."""
    decision_ids = list(decision_ids or [])
    feedback_ids = list(feedback_ids or [])
    version = _clean(version, 500)
    if not decision_ids and not feedback_ids:
        raise ValueError("Pass at least one decision ID (--apply-decisions) or feedback ID (--apply-feedback).")
    if feedback_ids and not version:
        raise ValueError("Enter the prototype version with --version when marking feedback as Changed.")
    today, _ = _now()
    decisions_updated = []
    feedback_updated = []
    with workspace_lock():
        requirements = parse_requirements()
        req = _folder_requirement(requirement)
        req_decisions = _requirement_decisions(req, requirements)

        resolved_decisions = []
        for raw_id in decision_ids:
            matches = [
                d for d in req_decisions
                if d["id"] == raw_id
                or f"{d['date']} · {d['title']}" == raw_id
                or (d["record_id"] and d["record_id"] == raw_id)
            ]
            if len(matches) != 1:
                raise ValueError(f"Can't find a unique decision {raw_id!r} on requirement {req['id']}.")
            resolved_decisions.append(matches[0])

        # Validate feedback IDs before mutating any file.
        existing_fb = {row["id"] for row in parse_feedback(req)}
        for fb_id in feedback_ids:
            if fb_id not in existing_fb:
                raise ValueError(f"Can't find feedback {fb_id!r} on requirement {req['id']}.")

        for decision in resolved_decisions:
            if decision["status"] == IN_DESIGN:
                continue
            src, _, title = decision["id"].partition("::")
            path = DECISIONS if src == "memory" else _ws_file(src, "decisions.md")
            head = DECISION_HEAD
            match = (lambda m, t=title: f"{m.group(1)} · {m.group(2).strip()}" == t)
            if path == DECISIONS:
                _active(DECISIONS, "decisions", head, match)

            def edit_decision(block, ver=version):
                block, old = _set_field(block, "Status", IN_DESIGN)
                suffix = f" · {ver}" if ver else ""
                was = f" (was: {old})" if old else ""
                block += f"\n- Update: {today} · {via} · status set to \"{IN_DESIGN}\"{was}{suffix}"
                return block

            _replace_block(path, head, match, edit_decision)
            decisions_updated.append(decision["id"])

        for fb_id in feedback_ids:
            if _resolve_feedback_locked(req, fb_id, "Changed", version, via=via):
                feedback_updated.append(fb_id)

    return {
        "requirement": req["id"],
        "decisions_updated": decisions_updated,
        "feedback_updated": feedback_updated,
        "version": version,
    }


def _product_of(folder):
    if not folder:
        return ""
    return folder.replace("\\", "/").split("/", 1)[0]


def sibling_requirements(requirement=None, product=None):
    """List other active (non-Closed) requirements under the same product line."""
    with workspace_lock():
        requirements = parse_requirements()
        decisions = parse_decisions(requirements)
        exclude_id = None
        if requirement:
            req = _folder_requirement(requirement)
            exclude_id = req["id"]
            product = product or _product_of(req["folder"])
        product = _clean(product or "", 60)
        if not product:
            raise ValueError("Pass --requirement or --product to list sibling requirements.")
        siblings = []
        for r in requirements:
            if not r["folder"] or r["column"] == CLOSED or r["id"] == exclude_id:
                continue
            if _product_of(r["folder"]).casefold() != product.casefold():
                continue
            open_dec_count = sum(
                1 for d in decisions
                if d["open"] and (
                    d["src"] == r["folder"]
                    or (d["src"] == "memory" and (resolve_requirement(d["requirement"], requirements, legacy_decision=True) or {}).get("id") == r["id"])
                )
            )
            siblings.append({
                "id": r["id"],
                "name": r["name"],
                "column": r["column"],
                "month": r["month"],
                "folder": f"workspaces/{r['folder']}",
                "situation": r["situation"],
                "files": [f["label"] or f["path"].rsplit("/", 1)[-1] for f in r["files"]],
                "links": [{"kind": l["kind"], "title": l["title"], "url": l["url"]} for l in r["links"]],
                "open_decisions": open_dec_count,
            })
        return {"product": product, "requirement": exclude_id, "siblings": siblings}


def _taste_evidence_id(req, fb_id):
    token = req["record_id"] or hashlib.sha1((req["folder"] or req["id"]).encode("utf-8")).hexdigest()[:8]
    return f"{token}/{fb_id}"


def _taste_theme(summary, source_type):
    for theme, pattern in TASTE_THEMES:
        if re.search(pattern, summary or "", re.I):
            return theme
    return f"Recurring {source_type} feedback" if source_type else "Recurring feedback"


def _taste_groups(requirements, taste_md):
    consumed = _consumed_receipts(TASTE_RECEIPTS, taste_md)
    buckets = {}
    for req in requirements:
        if not req["folder"]:
            continue
        for fb in parse_feedback(req):
            eid = _taste_evidence_id(req, fb["id"])
            if eid in consumed:
                continue
            theme = _taste_theme(fb["summary"], fb["source_type"])
            buckets.setdefault(theme, []).append({
                "id": eid,
                "requirement": req["name"],
                "requirement_id": req["record_id"] or req["id"],
                "feedback_id": fb["id"],
                "source_type": fb["source_type"],
                "outcome": fb["outcome"],
                "summary": fb["summary"],
            })
    return [
        {"theme": theme, "count": len(rows), "records": rows}
        for theme, rows in buckets.items()
        if len(rows) >= TASTE_THRESHOLD
    ]


def taste_suggestions():
    """Return review feedback themes with at least 3 distinct unprocessed signals."""
    with workspace_lock():
        requirements = parse_requirements()
        taste_md = _read(DESIGN_TASTE)
        return _taste_groups(requirements, taste_md)


def accept_taste_rule(ids, rule):
    """Save a designer-approved pitfall/taste rule to personal/design-taste.md with its evidence receipt."""
    selected = set(ids or [])
    rule = _clean(rule, 500)
    if not rule or "<!-- feedback:" in rule:
        raise ValueError("Give the exact design taste rule approved by the designer.")
    if len(selected) < TASTE_THRESHOLD:
        raise ValueError(f"Choose at least {TASTE_THRESHOLD} distinct feedback signals before saving a rule.")
    with workspace_lock():
        taste_md = _read(DESIGN_TASTE)
        if _has_exact_receipt(TASTE_RECEIPTS, taste_md, selected):
            return {"saved": False, "duplicate": True, "ids": sorted(selected)}
        groups = _taste_groups(parse_requirements(), taste_md)
        if not any(selected <= {row["id"] for row in g["records"]} for g in groups):
            raise ValueError(f"Choose at least {TASTE_THRESHOLD} unprocessed feedback signals from the same recurring theme.")
        today, _ = _now()
        marker = " ".join(sorted(selected))
        line = f"- **{today}**: {rule} <!-- feedback: {marker} -->"
        body = _insert_under_heading(taste_md, "Recurring review pitfalls", line, DESIGN_TASTE_TEMPLATE)
        os.makedirs(os.path.dirname(DESIGN_TASTE), exist_ok=True)
        _write(DESIGN_TASTE, body)
        return {"saved": True, "duplicate": False, "ids": sorted(selected), "path": "personal/design-taste.md"}


def export_requirement(requirement, output_path=""):
    """Export one requirement folder as a clean offline handover zip (no personal/memory/records files)."""
    with workspace_lock():
        req = _folder_requirement(requirement)
        folder = workspace_folder_path(req["folder"])
        slug = os.path.basename(folder)
        today, _ = _now()
        if output_path:
            out = os.path.abspath(output_path) if os.path.isabs(output_path) else os.path.abspath(os.path.join(ROOT, output_path))
        else:
            out = os.path.join(ROOT, "outputs", f"{today}-export-{slug}.zip")
        if not out.lower().endswith(".zip"):
            out += ".zip"

        included = []
        for dirpath, dirnames, filenames in os.walk(folder):
            dirnames[:] = sorted(d for d in dirnames if not _skip_dir(d) and d != "__pycache__")
            for fn in sorted(filenames):
                if fn.startswith(".") or fn.endswith((".pyc", ".tmp")):
                    continue
                full = os.path.join(dirpath, fn)
                if os.path.islink(full) or not os.path.isfile(full):
                    continue
                rel = os.path.relpath(full, folder).replace(os.sep, "/")
                included.append((full, rel))

        links_md = "\n".join(f"- {l['kind']}: [{l['title']}]({l['url']})" for l in req["links"]) or "- None recorded"
        files_md = "\n".join(f"- `{rel}`" for _, rel in included) or "- (no files)"
        readme = (
            f"# Handover: {req['name']}\n\n"
            f"- Exported: {today}\n"
            f"- Requirement ID: {req['record_id'] or req['id']}\n"
            f"- Column: {req['column']}\n"
            f"- Delivery month: {req['month'] or '—'}\n"
            f"- Owner: {req['owner'] or '—'}\n\n"
            "## External links\n\n"
            f"{links_md}\n\n"
            "## Included files\n\n"
            f"{files_md}\n\n"
            "---\n"
            "Generated by Design Brain (`workbench.py export`). Personal workspace folders (`personal/`, `memory/`, `records/`) are excluded.\n"
        )

        os.makedirs(os.path.dirname(out), exist_ok=True)
        tmp = out + ".tmp"
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"{slug}/HANDOVER-README.md", readme.encode("utf-8"))
            for full, rel in included:
                zf.write(full, arcname=f"{slug}/{rel}")
        os.replace(tmp, out)
        return {
            "requirement": req["id"],
            "name": req["name"],
            "output": out,
            "files": ["HANDOVER-README.md"] + [rel for _, rel in included],
            "bytes": os.path.getsize(out),
        }


def _assets_span(md):
    """(heading match, end of the ## Assets section) or (None, None)."""
    m = ASSETS_HEAD.search(_strip_fences(md))
    if not m:
        return None, None
    nxt = SECTION_START.search(md, m.end())
    return m, nxt.start() if nxt else len(md)


def add_link(requirement, url, title="", kind="", stage=""):
    """Add a link under ## Assets in a requirement's status.md, filed under a design-flow stage. Returns the saved link."""
    url = _clean_url(url)
    kind = kind or link_kind(url)
    if kind not in LINK_KINDS:
        raise ValueError("Unknown link type.")
    stage = stage or "input"
    if stage not in LINK_STAGES:
        raise ValueError("Pick the design stage this link belongs to.")
    title = re.sub(r"[\[\]]", "", _clean(title, 120)).strip()
    if not title:
        parts = urlsplit(url)
        segments = [s for s in parts.path.split("/") if s]
        title = (unquote(segments[2]).replace("-", " ") if kind == "Figma" and len(segments) >= 3 else parts.hostname)
        title = re.sub(r"[\[\]]", "", _clean(title, 120))
    line = f"- {kind}: [{title}]({url})" + ("" if stage == "input" else f" · Stage: {stage}")
    with workspace_lock():
        req = _folder_requirement(requirement)
        if any(link["url"] == url for link in req["links"]):
            raise ValueError("This link is already on the requirement.")
        path = _ws_file(req["folder"], "status.md")
        md = _read(path)
        m, end = _assets_span(md)
        if m:
            body = md[m.end():end].strip()
            section = f"{m.group(0)}\n{body + chr(10) if body else ''}{line}\n" + ("\n" if md[end:] else "")
            md = md[:m.start()] + section + md[end:]
        else:
            updates = re.search(r"^## Updates", _strip_fences(md), re.M)
            section = f"## Assets\n\n{line}\n"
            md = (md[:updates.start()] + section + "\n" + md[updates.start():] if updates
                  else md.rstrip("\n") + "\n\n" + section)
        _write(path, md.rstrip("\n") + "\n")
    return {"kind": kind, "title": title, "url": url, "stage": stage}


def remove_link(requirement, url):
    """Remove a link from ## Assets; drop the section when it is empty."""
    if not isinstance(url, str) or not url:
        raise ValueError("Can't find this link. The file may have just changed; refresh and try again.")
    url = url.strip().replace("(", "%28").replace(")", "%29")
    with workspace_lock():
        req = _folder_requirement(requirement)
        path = _ws_file(req["folder"], "status.md")
        md = _read(path)
        m, end = _assets_span(md)
        lines = md[m.end():end].strip().splitlines() if m else []
        keep = [l for l in lines if not ((found := ASSET_LINK.match(l.strip())) and found.group(3) == url)]
        if len(keep) == len(lines):
            raise ValueError("Can't find this link. The file may have just changed; refresh and try again.")
        body = "\n".join(keep).strip()
        section = f"{m.group(0)}\n{body}\n" + ("\n" if md[end:] else "") if body else ""
        _write(path, (md[:m.start()] + section + md[end:]).rstrip("\n") + "\n")


def _set_field_text(md, key, value):
    """Change only the line in the header field block (before the first ##)."""
    cut = md.find("\n## ")
    top, rest = (md, "") if cut < 0 else (md[:cut], md[cut:])
    body = top.rstrip("\n")
    changed, old = _set_field(body, key, value)
    return changed + top[len(body):] + rest, old


def create(kind, title, requirement="", note=""):
    """New item from the dashboard. kind: reply (to do) / wait (waiting on others). Returns the new id."""
    title, note, requirement = _clean(title, 200), _clean(note), _clean(requirement, 200)
    if kind not in ("reply", "wait"):
        raise ValueError("Unknown kind.")
    if not title:
        raise ValueError("The title is empty.")
    today, _ = _now()
    prefix = "R" if kind == "reply" else "W"
    with workspace_lock():
        if requirement:
            linked = _active_requirement(requirement)
            requirement = linked["record_id"] or linked["name"]
        md = _read(ITEMS)
        nums = [int(n) for p in [ITEMS] + archives("open-items")
                for n in re.findall(rf"^## {prefix}-(\d+) · ", _strip_fences(_read(p)), re.M)]
        new_id = f"{prefix}-{(max(nums) if nums else 0) + 1:03d}"
        block = (f"## {new_id} · {title}\n"
                 f"- Type: {'To do' if kind == 'reply' else 'Waiting'}\n"
                 f"- Status: {OPEN}\n"
                 f"- Requirement: {requirement or '—'}\n"
                 f"- Source: added on the dashboard\n"
                 f"- First seen: {today} (dashboard)\n"
                 f"- Note: {note or title}\n"
                 f"- Update: {today} · dashboard · Created")
        os.makedirs(os.path.dirname(ITEMS), exist_ok=True)
        _write(ITEMS, md.rstrip("\n") + "\n\n" + block + "\n")
    return new_id


ITEMS_HEADER = ("# Open items\n\nTo-dos (R-) and waits (W-). The only record; the dashboard reads and writes it. "
                "Format: `<plugin>/rules/formats.md`.\n\n---\n")
MEM_DECISIONS_HEADER = ("# Decisions: cross-requirement and team-wide\n\nDecisions that belong to one requirement go "
                        "in that requirement folder's `decisions.md`. Newest first. Format: `<plugin>/rules/formats.md`.\n\n---\n")
RESOLVED_ITEM_HINT = re.compile(
    r"(?<!not )(?<!n't )(?<!hasn't )(?<!haven't )\b(?:done|replied|settled|closed|confirmed|resolved|answered|complete(?:d)?)\b"
    r"|(?<!未)(?:已回复|已完成|已确认|已解决)",
    re.I,
)


def _dashboard_changed_status(updates):
    """True when the most recent status-changing Update line came from the dashboard."""
    for uline in reversed(updates):
        if any(marker in uline for marker in ("status set to", DISCARD_UPDATE, "confirmed the AI finding")):
            return " · dashboard · " in uline
    return False


def _resolve_optional_requirement(value, requirements):
    cleaned = _clean(value, 200)
    if not cleaned or cleaned in ("—", "-"):
        return "—"
    matched = resolve_requirement(cleaned, requirements)
    if not matched:
        raise ValueError(f"Can't find requirement {cleaned!r}. Pass an existing ID/title or '—'.")
    return matched["record_id"] or matched["name"]


def add_item(kind, title, *, status=OPEN, item_type="", requirement="", source="—", via="conversation",
             note="", first_seen_date=""):
    """Add an R-/W- entry to memory/open-items.md with workspace lock, validation, and unique ID."""
    if kind not in ("reply", "wait"):
        raise ValueError("Choose kind 'reply' (R-) or 'wait' (W-).")
    title = _clean(title, 200)
    if not title:
        raise ValueError("The title is empty.")
    allowed_types = ("To do", "To reply") if kind == "reply" else ("Waiting",)
    item_type = _clean(item_type, 40) or allowed_types[0]
    if item_type not in allowed_types:
        raise ValueError(f"Invalid type {item_type!r} for {kind} (allowed: {', '.join(allowed_types)}).")
    allowed_statuses = R_STATUSES if kind == "reply" else W_STATUSES
    status = _clean(status, 40) or OPEN
    if status not in allowed_statuses:
        raise ValueError(f"Invalid status {status!r} for {kind} (allowed: {', '.join(allowed_statuses)}).")
    today, _ = _now()
    seen_date = _clean(first_seen_date, 20) or today
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", seen_date):
        raise ValueError("Use YYYY-MM-DD for --date.")
    via = _clean(via, 80) or "conversation"
    source = _clean(source, 500) or "—"
    note = _clean(note, 1000) or title
    prefix = "R" if kind == "reply" else "W"
    with workspace_lock():
        req_val = _resolve_optional_requirement(requirement, parse_requirements())
        md = _read(ITEMS) or ITEMS_HEADER
        nums = [int(num) for pth in [ITEMS] + archives("open-items")
                for num in re.findall(rf"^## {prefix}-(\d+) · ", _strip_fences(_read(pth)), re.M)]
        new_id = f"{prefix}-{(max(nums) if nums else 0) + 1:03d}"
        block = (f"## {new_id} · {title}\n"
                 f"- Type: {item_type}\n"
                 f"- Status: {status}\n"
                 f"- Requirement: {req_val}\n"
                 f"- Source: {source}\n"
                 f"- First seen: {seen_date} ({via})\n"
                 f"- Note: {note}\n"
                 f"- Update: {today} · {via} · Created")
        os.makedirs(os.path.dirname(ITEMS), exist_ok=True)
        _write(ITEMS, md.rstrip("\n") + "\n\n" + block + "\n")
    return {"id": new_id, "status": status, "requirement": req_val}


def update_item(id_, *, status="", note="", requirement="", via="conversation", summary=""):
    """Update an item in memory/open-items.md while enforcing dashboard ownership and To confirm rules."""
    id_ = _clean(id_, 40)
    if not re.fullmatch(r"[RW]-\d+", id_):
        raise ValueError("Give an item ID like R-001 or W-001.")
    status = _clean(status, 40)
    note = _clean(note, 1000)
    requirement = _clean(requirement, 200)
    via = _clean(via, 80) or "conversation"
    summary = _clean(summary, 500)
    if not any((status, note, requirement, summary)):
        raise ValueError("Pass at least one of --status, --note, --requirement, or --summary.")
    allowed_statuses = R_STATUSES if id_.startswith("R-") else W_STATUSES
    if status and status not in allowed_statuses:
        raise ValueError(f"Invalid status {status!r} for {id_} (allowed: {', '.join(allowed_statuses)}).")
    today, _ = _now()
    match = (lambda m: m.group(1) == id_)
    with workspace_lock():
        located = _locate([ITEMS] + archives("open-items"), ITEM_HEAD, match)
        if located is None:
            raise ValueError(f"Can't find item {id_}.")
        located_md = _read(located)
        cur_block = next(located_md[s:e] for m, s, e in _blocks(located_md, ITEM_HEAD) if match(m))
        cur_fields, cur_extra = _fields(cur_block)
        cur_status = cur_fields.get("Status", OPEN)
        if status and status != cur_status:
            if cur_status not in (OPEN, PROPOSED) and _dashboard_changed_status(cur_extra["Update"]):
                raise ValueError(
                    f"{id_} was closed on the dashboard ({cur_status}) and cannot be changed by the AI; "
                    "mention any contradicting evidence in conversation instead."
                )
            if cur_status == PROPOSED and status == OPEN and via != "dashboard":
                raise ValueError(
                    f"Never auto-confirm To confirm item {id_}; update Note with new evidence and let the designer confirm."
                )
        req_val = _resolve_optional_requirement(requirement, parse_requirements()) if requirement else ""
        if located != ITEMS:
            _restore(located, ITEMS, ITEM_HEAD, match)

        def edit(block):
            changes = []
            if status and status != cur_status:
                block, old_st = _set_field(block, "Status", status)
                changes.append(f'status set to "{status}"' + (f" (was: {old_st})" if old_st else ""))
            if req_val:
                block, old_rq = _set_field(block, "Requirement", req_val)
                if req_val != old_rq:
                    changes.append(f'requirement set to "{req_val}"')
            if note:
                block, _ = _set_field(block, "Note", note)
                if not changes:
                    changes.append("updated note")
            detail = summary or "; ".join(changes) or "updated"
            block += f"\n- Update: {today} · {via} · {detail}"
            return block

        _replace_block(ITEMS, ITEM_HEAD, match, edit)
        final_status = status or cur_status
    return {"id": id_, "status": final_status}


def check_items(ids, *, via="morning brief"):
    """Set `- Last checked:` on one or more active items in memory/open-items.md."""
    cleaned_ids = []
    for raw in ids or []:
        cid = _clean(raw, 40)
        if not re.fullmatch(r"[RW]-\d+", cid):
            raise ValueError(f"Invalid item ID: {raw!r}.")
        if cid not in cleaned_ids:
            cleaned_ids.append(cid)
    if not cleaned_ids:
        raise ValueError("Pass at least one item ID.")
    via = _clean(via, 80) or "morning brief"
    _, stamp = _now()
    value = f"{stamp} ({via})"
    with workspace_lock():
        md = _read(ITEMS)
        existing = {m.group(1) for m, _, _ in _blocks(md, ITEM_HEAD)}
        missing = [cid for cid in cleaned_ids if cid not in existing]
        if missing:
            raise ValueError(f"Can't find active item(s) in memory/open-items.md: {', '.join(missing)}.")
        for cid in cleaned_ids:
            md = _updated_block(md, ITEM_HEAD, lambda m, target=cid: m.group(1) == target,
                                lambda blk: _set_field(blk, "Last checked", value)[0])
        _write(ITEMS, md)
    return {"checked": cleaned_ids, "last_checked": value}


def _insert_newest_decision(md, block):
    """Insert a decision block newest-first: after the first `---` separator, else after the header."""
    sep = re.search(r"^---\s*$", _strip_fences(md), re.M)
    if sep:
        head = md[:sep.end()].rstrip("\n")
        tail = md[sep.end():].lstrip("\n")
        return head + "\n\n" + block + ("\n\n" + tail if tail else "\n")
    first_entry = re.search(r"^## ", _strip_fences(md), re.M)
    if first_entry:
        head = md[:first_entry.start()].rstrip("\n")
        tail = md[first_entry.start():].lstrip("\n")
        return head + "\n\n" + block + "\n\n" + tail
    return md.rstrip("\n") + "\n\n" + block + "\n"


def _next_decision_id(requirements=None):
    """Allocate the next workspace-wide unique D-NNN decision ID across active files and archives."""
    nums = []
    for _, pth, _ in _decision_files(requirements):
        for found in re.findall(r"^- ID:[ \t]*D-(\d+)\s*$", _strip_fences(_read(pth)), re.M):
            nums.append(int(found))
    return f"D-{(max(nums) if nums else 0) + 1:03d}"


def _find_decision(decision_id, requirements):
    """Locate one decision by stable ID (D-NNN), full id (src::date · title), or unique date · title."""
    target = _clean(decision_id, 400)
    if not target:
        raise ValueError("Give a decision ID.")
    hits = []
    for src, pth, _ in _decision_files(requirements):
        md = _read(pth)
        for m, s, e in _blocks(md, DECISION_HEAD):
            blk = md[s:e]
            blk_fields, _ = _fields(blk)
            rec_id = blk_fields.get("ID", "")
            short = f"{m.group(1)} · {m.group(2).strip()}"
            full = f"{src}::{short}"
            if target in (full, short) or (rec_id and target == rec_id):
                hits.append((src, pth, short, blk))
    if not hits:
        raise ValueError(f"Can't find decision {target!r}.")
    if len(hits) > 1:
        raise ValueError(f"Decision {target!r} matches multiple entries; pass its D-NNN ID or full ID (<src>::<date> · <title>).")
    return hits[0]


def add_decision(title, *, points, decided_by="—", source="—", impact="—", status=NOT_IN_DESIGN,
                 requirement="", date_str="", via="conversation", summary="Recorded"):
    """Add a settled decision newest-first to memory/decisions.md or workspaces/<req>/decisions.md."""
    title = _clean(title, 240)
    if not title:
        raise ValueError("The decision title is empty.")
    cleaned_points = [_clean(pt, 500) for pt in (points or []) if _clean(pt, 500)]
    if not cleaned_points:
        raise ValueError("Pass at least one --point.")
    status = _clean(status, 200) or NOT_IN_DESIGN
    base_status = status.split("(", 1)[0].strip()
    if base_status not in DECISION_STATUSES:
        raise ValueError(f"Invalid decision status {status!r} (allowed: {', '.join(DECISION_STATUSES)}).")
    today, _ = _now()
    dec_date = _clean(date_str, 20) or today
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", dec_date):
        raise ValueError("Use YYYY-MM-DD for --date.")
    decided_by = _clean(decided_by, 200) or "—"
    source = _clean(source, 500) or "—"
    impact = _clean(impact, 500) or "—"
    via = _clean(via, 80) or "conversation"
    summary = _clean(summary, 500) or "Recorded"
    req_arg = _clean(requirement, 200)
    with workspace_lock():
        if req_arg and req_arg not in ("—", "-"):
            req = _folder_requirement(req_arg)
            src = req["folder"]
            path = _feedback_path(req, "decisions.md")
            req_field = req["record_id"] or req["name"]
            default_header = (f"# Decisions: {req['name']}\n\nMaintained by Chief of Staff (Design Brain plugin). "
                              "Format: `<plugin>/rules/formats.md`.\n\n---\n")
        else:
            src = "memory"
            path = DECISIONS
            req_field = "—"
            default_header = MEM_DECISIONS_HEADER
        md = _read(path) or default_header
        short_key = f"{dec_date} · {title}"
        if any(f"{m.group(1)} · {m.group(2).strip()}" == short_key for m, _, _ in _blocks(md, DECISION_HEAD)):
            raise ValueError(f"Decision {short_key!r} already exists in {os.path.relpath(path, ROOT)}; use `decision update`.")
        if len(cleaned_points) == 1:
            points_block = f"- Points: {cleaned_points[0]}"
        else:
            points_block = "- Points:\n" + "\n".join(f"  - {pt}" for pt in cleaned_points)
        rec_id = _next_decision_id()
        block = (f"## {short_key}\n"
                 f"- ID: {rec_id}\n"
                 f"- Requirement: {req_field}\n"
                 f"- Decided by: {decided_by}\n"
                 f"- Source: {source}\n"
                 f"{points_block}\n"
                 f"- Impact: {impact}\n"
                 f"- Status: {status}\n"
                 f"- Update: {today} · {via} · {summary}")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        _write(path, _insert_newest_decision(md, block).rstrip("\n") + "\n")
    return {"id": f"{src}::{short_key}", "record_id": rec_id, "file": os.path.relpath(path, ROOT), "status": status}


def update_decision(decision_id, *, status="", impact="", requirement="", via="conversation",
                    summary="", checked=False):
    """Update a decision's status, impact, requirement, or Last checked with dashboard ownership protection."""
    status = _clean(status, 200)
    impact = _clean(impact, 500)
    requirement = _clean(requirement, 200)
    via = _clean(via, 80) or "conversation"
    summary = _clean(summary, 500)
    if not any((status, impact, requirement, summary, checked)):
        raise ValueError("Pass at least one of --status, --impact, --requirement, --summary, or --checked.")
    if status:
        base_status = status.split("(", 1)[0].strip()
        if base_status not in DECISION_STATUSES:
            raise ValueError(f"Invalid decision status {status!r} (allowed: {', '.join(DECISION_STATUSES)}).")
    today, stamp = _now()
    with workspace_lock():
        reqs = parse_requirements()
        src, located, short_key, cur_block = _find_decision(decision_id, reqs)
        cur_fields, cur_extra = _fields(cur_block)
        cur_status = cur_fields.get("Status", "")
        if status and status != cur_status and _dashboard_changed_status(cur_extra["Update"]):
            raise ValueError(
                f"Decision {short_key!r} status was set on the dashboard ({cur_status}) and cannot be changed by the AI; "
                "mention any contradicting evidence in conversation instead."
            )
        req_val = _resolve_optional_requirement(requirement, reqs) if requirement else ""
        match = (lambda m, t=short_key: f"{m.group(1)} · {m.group(2).strip()}" == t)
        target_path = located
        if src == "memory" and located != DECISIONS:
            _restore(located, DECISIONS, DECISION_HEAD, match)
            target_path = DECISIONS

        def edit(block):
            changes = []
            if status and status != cur_status:
                block, old_st = _set_field(block, "Status", status)
                changes.append(f'status set to "{status}"' + (f" (was: {old_st})" if old_st else ""))
            if impact:
                block, _ = _set_field(block, "Impact", impact)
                changes.append("updated impact")
            if req_val:
                block, old_rq = _set_field(block, "Requirement", req_val)
                if req_val != old_rq:
                    changes.append(f'requirement set to "{req_val}"')
            if checked:
                block, _ = _set_field(block, "Last checked", f"{stamp} ({via})")
            if summary or changes:
                detail = summary or "; ".join(changes)
                block += f"\n- Update: {today} · {via} · {detail}"
            return block

        _replace_block(target_path, DECISION_HEAD, match, edit)
        final_status = status or cur_status
    return {
        "id": f"{src}::{short_key}",
        "record_id": cur_fields.get("ID", ""),
        "file": os.path.relpath(target_path, ROOT),
        "status": final_status,
    }


def overturn_decision(decision_id, *, by="", via="conversation", reason=""):
    """Mark an existing decision Overturned without deleting it."""
    by = _clean(by, 200)
    reason = _clean(reason, 400)
    status = f"{OVERTURNED} (overturned by {by})" if by else OVERTURNED
    detail = f'status set to "{status}"' + (f" · {reason}" if reason else "")
    return update_decision(decision_id, status=status, via=via, summary=detail)


def resolve_pending_note(rel_path, line_no, summary, *, via="dashboard note"):
    """Atomically mark one `(pending AI)` dashboard note as `(processed)` and append a matching Update line."""
    rel = str(rel_path or "").replace("\\", "/").strip()
    parts = rel.split("/")
    if (not rel or os.path.isabs(rel) or parts[0] not in ("memory", "workspaces")
            or not rel.endswith(".md") or any(p in ("", ".", "..") or p.startswith(".") for p in parts)):
        raise ValueError("Path must be a Markdown file inside memory/ or workspaces/.")
    summary = _clean(summary, 500)
    if not summary:
        raise ValueError("Give a short --summary of what changed.")
    via = _clean(via, 80) or "dashboard note"
    try:
        line_num = int(line_no)
    except (TypeError, ValueError) as exc:
        raise ValueError("Line number must be a positive integer.") from exc
    if line_num < 1:
        raise ValueError("Line number must be a positive integer.")
    today, _ = _now()
    with workspace_lock():
        target = os.path.realpath(os.path.join(ROOT, *parts))
        raw_target = os.path.join(ROOT, *parts)
        if not target.startswith(ROOT + os.sep) or os.path.islink(raw_target) or not os.path.isfile(target):
            raise ValueError(f"Can't find Markdown file {rel!r} inside the workspace.")
        md = _read(target)
        lines = md.splitlines(keepends=True)
        if line_num > len(lines):
            raise ValueError(f"Line {line_num} is past the end of {rel} ({len(lines)} lines).")
        if PENDING not in lines[line_num - 1]:
            raise ValueError(f"Line {line_num} in {rel} does not contain `{PENDING.strip()}`.")
        offset = sum(len(ln) for ln in lines[:line_num - 1])
        lines[line_num - 1] = lines[line_num - 1].replace(PENDING, PROCESSED, 1)
        updated = "".join(lines)
        fname = os.path.basename(target)
        if fname == "status.md":
            update_line = f"- {today} · {via} · {summary}"
            m = re.search(r"^## Updates[^\n]*\n", updated, re.M)
            if m:
                nxt = re.search(r"^## ", updated[m.end():], re.M)
                at = m.end() + (nxt.start() if nxt else len(updated) - m.end())
                updated = updated[:at].rstrip("\n") + "\n" + update_line + "\n" + ("\n" + updated[at:] if updated[at:] else "")
            else:
                updated = updated.rstrip("\n") + "\n\n## Updates\n\n" + update_line + "\n"
        else:
            head = ITEM_HEAD if target == ITEMS or fname.endswith("-open-items.md") else DECISION_HEAD
            found_span = None
            for _, s, e in _blocks(updated, head):
                if s <= offset < e:
                    found_span = (s, e)
                    break
            if found_span is None:
                raise ValueError(f"Line {line_num} in {rel} is not inside a recognized item or decision entry.")
            s, e = found_span
            blk = updated[s:e].rstrip("\n") + f"\n- Update: {today} · {via} · {summary}"
            updated = updated[:s] + blk + "\n\n" + updated[e:].lstrip("\n")
        _write(target, updated.rstrip("\n") + "\n")
    return {"path": rel, "line": line_num, "resolved": True}


def write_today(payload):
    """Validate and atomically write memory/today.md from structured JSON."""
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object for today-write.")
    _, default_stamp = _now()
    generated = _clean(payload.get("generated") or default_stamp, 30)
    try:
        datetime.strptime(generated, "%Y-%m-%d %H:%M")
    except ValueError as exc:
        raise ValueError("generated must use YYYY-MM-DD HH:MM.") from exc
    title = _clean(payload.get("title") or f"Today · {generated[:10]}", 160)
    window = _clean(payload.get("window") or "", 200)
    top_items = payload.get("top_items")
    if top_items is None:
        top_items = []
    if not isinstance(top_items, list):
        raise ValueError("top_items must be a list of strings.")
    cleaned_top = [_clean(entry, 600) for entry in top_items if _clean(entry, 600)]
    empty_top = _clean(payload.get("empty_top_text") or "Nothing needs special attention today", 200)
    meetings = payload.get("meetings")
    if meetings is None:
        meetings = []
    if not isinstance(meetings, list):
        raise ValueError("meetings must be a list of objects.")
    meetings_note = _clean(payload.get("meetings_note") or "", 300)
    not_retrieved = payload.get("not_retrieved") or []
    if not isinstance(not_retrieved, list):
        raise ValueError("not_retrieved must be a list of strings.")
    cleaned_nr = [_clean(entry, 400) for entry in not_retrieved if _clean(entry, 400)]
    raw_suggestions = payload.get("preference_suggestions") or []
    if not isinstance(raw_suggestions, list):
        raise ValueError("preference_suggestions must be a list of objects.")
    coverage = payload.get("coverage")
    if not isinstance(coverage, dict):
        raise ValueError("coverage must be an object with 'checked' and optional 'not_covered'.")
    checked_text = _clean(coverage.get("checked") or "", 400)
    if not checked_text:
        raise ValueError("coverage.checked is required.")
    not_covered = _clean(coverage.get("not_covered") or "—", 400) or "—"

    with workspace_lock():
        closed_ids = {it["id"]: it["status"] for it in parse_items() if not it["open"] and not it["proposed"]}
        for top_line in cleaned_top:
            for iid in re.findall(r"\b[RW]-\d+\b", top_line):
                if iid in closed_ids and not RESOLVED_ITEM_HINT.search(top_line):
                    raise ValueError(
                        f"Top items cites closed item {iid} ({closed_ids[iid]}) without noting it is resolved."
                    )
        suggestion_lines = []
        if raw_suggestions:
            pending_groups = [{row["id"] for row in grp["records"]}
                              for grp in _dismissal_groups(_dismissal_file(DISMISSALS), _dismissal_file(PREFERENCES))]
            for sug in raw_suggestions:
                if not isinstance(sug, dict):
                    raise ValueError("Each preference_suggestions item must be an object with 'ids' and 'text'.")
                ids_list = [_clean(x, 40) for x in (sug.get("ids") or []) if _clean(x, 40)]
                sug_text = _clean(sug.get("text") or "", 400)
                if not ids_list or not sug_text:
                    raise ValueError("Each preference suggestion requires non-empty 'ids' and 'text'.")
                selected = set(ids_list)
                if (len({x.split("/", 1)[0] for x in selected}) < DISMISSAL_THRESHOLD
                        or not any(selected <= grp for grp in pending_groups)):
                    raise ValueError(
                        f"Preference suggestion IDs {' '.join(ids_list)} do not match at least {DISMISSAL_THRESHOLD} "
                        "pending dismissals with the same reason."
                    )
                suggestion_lines.append(f"- {' '.join(ids_list)} · {sug_text}")

        meta = f"Generated {generated}" + (f" · {window}" if window else "")
        out = [f"# {title}", f"> {meta}", "", "## Top items", ""]
        if cleaned_top:
            for idx, top_line in enumerate(cleaned_top, 1):
                out.append(f"{idx}. {top_line}")
        else:
            out.append(empty_top)
        out.extend(["", "## Today's meetings", ""])
        if meetings:
            out.extend(["| Time | Meeting | Prep |", "|---|---|---|"])
            for mt in meetings:
                if not isinstance(mt, dict):
                    raise ValueError("Each meeting must be an object with time, meeting, prep.")
                t_cell = _clean(mt.get("time") or "", 60).replace("|", "/")
                m_cell = _clean(mt.get("meeting") or "", 200).replace("|", "/")
                p_cell = _clean(mt.get("prep") or "", 400).replace("|", "/")
                if not m_cell:
                    raise ValueError("Each meeting row requires a non-empty 'meeting' name.")
                out.append(f"| {t_cell} | {m_cell} | {p_cell} |")
            if meetings_note:
                out.extend(["", meetings_note])
        else:
            out.append(meetings_note or "No working meetings today.")
        if cleaned_nr:
            out.extend(["", "## Not retrieved", ""])
            out.extend(f"- {nr}" for nr in cleaned_nr)
        if suggestion_lines:
            out.extend(["", "## Preference suggestions", ""])
            out.extend(suggestion_lines)
        out.extend(["", "## Coverage", "", f"- Checked: {checked_text}", f"- Not covered: {not_covered}", ""])
        os.makedirs(os.path.dirname(TODAY), exist_ok=True)
        _write(TODAY, "\n".join(out))
    return {
        "file": "memory/today.md",
        "generated": generated,
        "top_items": len(cleaned_top),
        "meetings": len(meetings),
        "preference_suggestions": len(suggestion_lines),
    }


def _requirement_ids(requirements, today):
    prefix = f"req-{today[2:4]}{today[5:7]}-"
    known = {r["record_id"] for r in requirements}
    # A link to a removed card still reserves its ID.
    paths = [ITEMS] + archives("open-items") + [path for _, path, _ in _decision_files(requirements)]
    for path in paths:
        known.update(REQUIREMENT_FIELD.findall(_strip_fences(_read(path))))
    for path in archives("requirements"):
        known.update(value.strip() for key, value in FIELD.findall(_strip_fences(_read(path))) if key == "ID")
    used = [int(record_id[len(prefix):]) for record_id in known
            if record_id.startswith(prefix) and REQUIREMENT_ID.fullmatch(record_id)]
    number = max(used, default=0)
    while True:
        number += 1
        yield f"{prefix}{number:02d}"


def _backfill_links(path, head, requirements, owner=None):
    """Replace only existing Requirement values and report links that need review."""
    md = _read(path)
    clean = _strip_fences(md)
    replacements = []
    unresolved = []
    for _, start, end in _blocks(md, head):
        field = REQUIREMENT_FIELD.search(clean, start, end)
        if not field:
            continue
        value = field.group(1)
        if value in ("", "—"):
            continue
        if owner and not REQUIREMENT_ID.fullmatch(value):
            req = owner
        else:
            req = resolve_requirement(value, requirements, legacy_decision=head == DECISION_HEAD)
        if not req or (owner and req is not owner):
            line = md.count("\n", 0, field.start()) + 1
            unresolved.append(f"{os.path.relpath(path, ROOT)}:{line}")
        elif req["record_id"] and value != req["record_id"]:
            replacements.append((*field.span(1), req["record_id"]))
    if replacements:
        if not os.path.realpath(path).startswith(ROOT + os.sep):
            raise ValueError(f"Can't update a record outside the workspace: {os.path.relpath(path, ROOT)}")
        for start, end, record_id in reversed(replacements):
            md = md[:start] + record_id + md[end:]
        _write(path, md)
    return len(replacements), unresolved


def backfill_requirement_ids():
    """Add IDs to old status files before converting any existing references."""
    added = updated = linked = 0
    unresolved = []
    with workspace_lock():
        requirements = parse_requirements()
        existing = [r["record_id"] for r in requirements if r["record_id"]]
        if len(existing) != len(set(existing)):
            raise ValueError("Duplicate requirement IDs found. Resolve them before backfilling.")
        ids = _requirement_ids(requirements, _now()[0])
        for req in requirements:
            if not req["folder"] or req["record_id"]:
                continue
            path = _ws_file(req["folder"], "status.md")
            if not path.startswith(ROOT + os.sep):
                raise ValueError(f"Can't update a record outside the workspace: {req['source']}")
            record_id = next(ids)
            md, _ = _set_field_text(_read(path), "ID", record_id)
            _write(path, md)
            req["id"] = req["record_id"] = record_id
            added += 1

        for req in requirements:
            if not req["folder"] or roadmap_row_name(req["roadmap"]):
                continue
            row, _, link = _roadmap_row(req["name"])
            if not row:
                continue
            path = _ws_file(req["folder"], "status.md")
            old = req["roadmap"] if req["roadmap"] not in ("", "—") else ""
            value = f"{old} · Row: {row['name']}" if old else _roadmap_value(row, link)
            md, _ = _set_field_text(_read(path), "Roadmap", value)
            _write(path, md)
            req["roadmap"] = value
            linked += 1

        files = [(path, ITEM_HEAD, None) for path in [ITEMS] + archives("open-items")]
        files += [(path, DECISION_HEAD, owner) for _, path, owner in _decision_files(requirements)]
        for path, head, owner in files:
            count, review = _backfill_links(path, head, requirements, owner)
            updated += count
            unresolved.extend(review)
    return added, updated, linked, unresolved


def pending_notes():
    """Dashboard supplements still waiting for the AI: lines ending with (pending AI)."""
    files = [ITEMS, DECISIONS] + [p for s, p, _ in _decision_files() if s != "memory"]
    files += [os.path.join(WORKSPACE, rel, "status.md") for rel in _walk_workspace()]
    return sum(_read(p).count(PENDING) for p in set(files))


# ---------- roadmap snapshot: not-started requirements ----------

def _snapshot_row(cells, quarter, section, link):
    """One board row: the fields the dashboard uses, plus every column as written on the board."""
    return {"name": cells.get("Name", ""), "section": section or cells.get("Section", "") or "—",
            "month": cells.get("Month of Delivery", ""), "owner": cells.get("Owner", ""),
            "designer": cells.get("Designer", ""), "status": cells.get("Design Status", ""),
            "design_needed": cells.get("Design needed", ""), "prd": cells.get("PRD", ""),
            "quarter": quarter, "link": link, "columns": cells}


def parse_snapshot():
    """records/roadmap-snapshot.md → rows, quarter, source link.

    The single-roadmap layout (one - Source: and - Quarter: line, one table with a Section column) returns its
    quarter and link. The several-boards layout written by snapshot-write (## <quarter>, ### <product line> · <board
    link>) returns "" for both; each row then carries its own "quarter" and "link"."""
    md = _strip_fences(_read(SNAPSHOT))
    q = re.search(r"^- Quarter: ?(\d{4}-Q[1-4])", md, re.M)
    src = re.search(r"^- Source: ?(.+)$", md, re.M)
    legacy_quarter = q.group(1) if q else ""
    legacy_link = src.group(1).strip() if src else ""
    quarter, section, link = legacy_quarter, "", legacy_link
    rows, head = [], None
    for line in md.splitlines():
        group = re.match(r"^## (\d{4}-Q[1-4]|Unscheduled)\s*$", line)
        if group:
            quarter, section, link, head = ("" if group.group(1) == UNSCHEDULED else group.group(1)), "", "", None
            continue
        board = re.match(r"^### (.+?)(?: · (.+))?\s*$", line)
        if board:
            section, link, head = board.group(1).strip(), (board.group(2) or "").strip(), None
            continue
        if not line.startswith("|"):
            if line.strip():
                head = None
            continue
        if re.match(r"^\|[\s|:-]+\|$", line):
            continue
        cells = _table_cells(line)
        if head is None:
            head = cells
            continue
        row = dict(zip(head, cells))
        if row.get("Name"):
            rows.append(_snapshot_row(row, quarter, section, link if link not in ("", "—") else ""))
    return rows, legacy_quarter, legacy_link


def snapshot_read_at():
    m = re.search(r"^- Read at: ?(\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?)", _read(SNAPSHOT), re.M)
    return m.group(1) if m else ""


MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                      "dec"), 1)}


def _row_quarter(columns, today):
    """Quarter column, else Month of Delivery (a month name or number in the nearest year ahead, or YYYY-MM)."""
    q = (columns.get("Quarter") or "").strip()
    m = re.search(r"(\d{4})\s*-?\s*Q([1-4])", q, re.I)
    if m:
        return f"{m.group(1)}-Q{m.group(2)}"
    month = (columns.get("Month of Delivery") or "").strip().lower()
    ym = re.match(r"(\d{4})-(\d{1,2})$", month)
    if ym:
        year, number = int(ym.group(1)), int(ym.group(2))
    else:
        number = MONTHS.get(month[:3]) or (int(month) if month.isdigit() and 1 <= int(month) <= 12 else None)
        if not number:
            return UNSCHEDULED
        year = today.year + (1 if number < today.month - 3 else 0)
    if not 1 <= number <= 12:
        return UNSCHEDULED
    return f"{year}-Q{(number - 1) // 3 + 1}"


def write_snapshot(data, read_at=None):
    """Overwrite the snapshot in the several-boards layout. Skills parse the boards; only this writes the file.

    data: {"rows": [{"product_line": "...", "board": "[Name](link)", "quarter": "2027-Q1" (optional),
                     "prd": "https://..." (optional), "columns": {"Name": ..., ...}}]}
    Returns {"rows": count, "quarters": [...]}."""
    if not isinstance(data, dict) or not isinstance(data.get("rows"), list):
        raise ValueError('Expected {"rows": [...]}.')
    groups = {}
    today = datetime.now().date()
    for raw in data["rows"]:
        if not isinstance(raw, dict) or not isinstance(raw.get("columns"), dict):
            raise ValueError("Each row needs a columns object.")
        columns = {_cell(k): _cell(v) for k, v in raw["columns"].items() if _cell(k)}
        if not columns.get("Name"):
            continue
        if raw.get("prd"):
            columns["PRD"] = _cell(raw["prd"])
        quarter = _cell(raw.get("quarter")) or _row_quarter(columns, today)
        if quarter != UNSCHEDULED and not re.fullmatch(r"\d{4}-Q[1-4]", quarter):
            raise ValueError(f"Invalid quarter: {quarter}")
        product = _cell(raw.get("product_line")) or "—"
        board = _cell(raw.get("board")) or "—"
        groups.setdefault(quarter, {}).setdefault((product, board), []).append(columns)
    dated = sorted((q for q in groups if q != UNSCHEDULED), reverse=True)[:SNAPSHOT_QUARTERS]
    keep = dated + ([UNSCHEDULED] if UNSCHEDULED in groups else [])
    stamp = _cell(read_at) or datetime.now().strftime("%Y-%m-%d %H:%M")
    out = ["# Roadmap snapshot", "",
           "Rows on my requirement boards assigned to me, grouped by quarter. Written by `workbench.py snapshot-write`; "
           "do not edit by hand. Format: `<plugin>/rules/formats.md`.", "", f"- Read at: {stamp}", ""]
    count = 0
    for quarter in keep:
        out += [f"## {quarter}", ""]
        for (product, board), rows in groups[quarter].items():
            head = []
            for row in rows:
                head += [k for k in row if k not in head and k != "PRD"]
            if any("PRD" in row for row in rows):
                head.append("PRD")
            out += [f"### {product} · {board}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
            out += ["| " + " | ".join(row.get(k, "") for k in head) + " |" for row in rows]
            out.append("")
            count += len(rows)
    with workspace_lock():
        os.makedirs(os.path.dirname(SNAPSHOT), exist_ok=True)
        _write(SNAPSHOT, "\n".join(out).rstrip("\n") + "\n")
    return {"rows": count, "quarters": keep}


def board_row(req):
    """The snapshot row this requirement is bound to (Roadmap "· Row: <name>"), or None."""
    name = roadmap_row_name(req.get("roadmap", ""))
    if not name:
        return None
    rows, _, _ = parse_snapshot()
    return next((r for r in rows if r["name"] == name), None)


# ---------- requirement boards: ## Item sources in personal/sources.md (optional) ----------

def item_sources(text=None):
    """Rows of the ## Item sources table, as dicts keyed by ITEM_SOURCE_COLUMNS. [] when the table is absent."""
    rows, head = [], None
    for line in _section(_read(SOURCES) if text is None else text, "Item sources").splitlines():
        if not line.startswith("|") or re.match(r"^\|[\s|:-]+\|$", line):
            continue
        cells = _table_cells(line)
        if head is None:
            head = cells
            continue
        row = dict(zip(head, cells))
        if row.get("Product line"):
            rows.append({k: row.get(k, "") or "—" for k in ITEM_SOURCE_COLUMNS})
    return rows


def _write_item_sources(md, rows):
    table = ["| " + " | ".join(ITEM_SOURCE_COLUMNS) + " |", "|" + "---|" * len(ITEM_SOURCE_COLUMNS)]
    table += ["| " + " | ".join(_cell(r.get(c)) or "—" for c in ITEM_SOURCE_COLUMNS) + " |" for r in rows]
    m = re.search(r"^## Item sources[ \t]*\n", md, re.M)
    if not m:
        return md.rstrip("\n") + "\n\n## Item sources\n\n" + "\n".join(table) + "\n"
    nxt = SECTION_START.search(md, m.end())
    end = nxt.start() if nxt else len(md)
    lines = md[m.end():end].split("\n")
    first = next((i for i, l in enumerate(lines) if l.startswith("|")), None)
    if first is None:
        body = "\n".join(lines).rstrip("\n") + "\n\n" + "\n".join(table) + "\n\n"
    else:
        last = first
        while last + 1 < len(lines) and lines[last + 1].startswith("|"):
            last += 1
        lines[first:last + 1] = table
        body = "\n".join(lines)
    return md[:m.end()] + body + md[end:]


def change_item_source(action, product, board="", slug="", file_id=""):
    """Add, edit (board link, slug, fileId), or remove one row of the Item sources table. Returns the rows."""
    if action not in ("add", "set", "remove"):
        raise ValueError("Unknown action.")
    product = _clean(product, 60)
    if not PRODUCT_NAME.fullmatch(product or ""):
        raise ValueError("Product line: letters, numbers, spaces, and - & + . only.")
    if board:
        board = _clean_url(board)
        host = (urlsplit(board).hostname or "").lower()
        if urlsplit(board).scheme != "https" or not (host == "zoom.us" or host.endswith(".zoom.us")):
            raise ValueError("A requirement board is a Zoom Doc: give its https://docs.zoom.us/... link.")
    if slug and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,59}|pending", slug):
        raise ValueError("Slug: lowercase letters, numbers, and hyphens only.")
    if file_id and not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", file_id):
        raise ValueError("fileId: letters, numbers, - and _ only.")
    with workspace_lock():
        md = _read(SOURCES)
        if not md:
            raise ValueError("personal/sources.md is missing; run onboarding first.")
        rows = item_sources(md)
        found = next((r for r in rows if r["Product line"].lower() == product.lower()), None)
        if action == "add":
            if found:
                raise ValueError("This product line is already in the table.")
            rows.append({"Product line": product, "Slug": slug or "pending",
                         "Board": f"[{product} board]({board})" if board else "—", "fileId": file_id or "—",
                         "Folder": product, "Filter": "default"})
        elif not found:
            raise ValueError("Can't find this product line in the Item sources table.")
        elif action == "remove":
            rows.remove(found)
        else:
            if board:
                found["Board"], found["fileId"] = f"[{product} board]({board})", "—"
            if slug:
                found["Slug"] = slug
            if file_id:
                found["fileId"] = file_id
        _write(SOURCES, _write_item_sources(md, rows).rstrip("\n") + "\n")
        return rows


def roadmap_row_name(roadmap):
    """The roadmap row a card was created from: the "· Row: <name>" part of its Roadmap line, else ""."""
    m = ROADMAP_ROW.search(roadmap or "")
    return m.group(1) if m else ""


def _roadmap_value(row, link):
    """Roadmap line for a card made from a snapshot row. The row name stays even if the card is renamed."""
    section = f" · {row['section']}" if row.get("section") not in (None, "", "—") else ""
    return f"{link or '—'}{section} · Row: {row['name']}"


def norm_name(name):
    """For comparing requirement names: drop [O421]-style tags and punctuation."""
    s = re.sub(r"\[[^\]]*\]", " ", name).lower()
    return re.sub(r"[^a-z0-9一-鿿]+", "", s)


def slugify(name):
    s = re.sub(r"\[[^\]]*\]|（[^）]*）|\([^)]*\)", " ", name).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60]
    if not slug or _skip_dir(slug) or re.fullmatch(r"\d{4}-q[1-4]", slug):
        return "new-requirement"
    return slug


def products():
    """Product-line folders under workspaces/."""
    if not os.path.isdir(WORKSPACE):
        return []
    return sorted(d for d in os.listdir(WORKSPACE)
                  if os.path.isdir(os.path.join(WORKSPACE, d)) and not _skip_dir(d))


PRODUCT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 &+.-]{0,59}")


def _roadmap_row(name):
    """The roadmap snapshot row for this requirement name (exact, else same normalized name), the quarter, the link."""
    rows, quarter, link = parse_snapshot()
    row = next((r for r in rows if r["name"] == name), None) \
        or next((r for r in rows if norm_name(r["name"]) and norm_name(r["name"]) == norm_name(name)), None)
    if row:   # the several-boards layout keeps quarter and link per row
        quarter, link = row["quarter"] or quarter, row["link"] or link
    return row, quarter, link


def new_requirement(name, product, quarter=None, slug="", column=IN_PROGRESS, source="conversation",
                    via="design-brain", *, reuse_folder=True):
    """Create a requirement folder and status.md. A None quarter uses the roadmap default; empty skips the level.

    Roadmap matches supply Delivery month, Owner, and Roadmap. An explicit slug can reuse a folder
    without status.md when reuse_folder is enabled. Returns the path relative to workspaces/.
    """
    name = _clean(name, 200)
    if not name:
        raise ValueError("Give the requirement a name.")
    if name.startswith("#"):
        raise ValueError("The name can't start with #.")
    row, snap_quarter, link = _roadmap_row(name)
    if quarter is None:
        quarter = snap_quarter if row else ""
    if not isinstance(quarter, str):
        raise ValueError("Write the quarter like 2027-Q1 or leave it blank.")
    quarter = quarter.strip()
    product = _clean(product, 60)
    slug = (slug or "").strip()
    if not PRODUCT_NAME.fullmatch(product or "") or _skip_dir(product):
        raise ValueError("Product line: letters, numbers, spaces, and - & + . only.")
    if quarter and not re.fullmatch(r"\d{4}-Q[1-4]", quarter):
        raise ValueError("Write the quarter like 2027-Q1 or leave it blank.")
    if slug and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,59}", slug):
        raise ValueError("Folder name: lowercase letters, numbers, and hyphens only.")
    if slug and (_skip_dir(slug) or (not quarter and re.fullmatch(r"\d{4}-q[1-4]", slug))):
        raise ValueError("This folder name is reserved. Pick another folder name.")
    if column not in COLUMNS[:3]:
        raise ValueError("Only Not started, In progress, or Waiting.")
    source, via = _clean(source, 60) or "conversation", _clean(via, 60) or "design-brain"
    parent = os.path.join(product, quarter) if quarter else product
    workspace_path = os.path.realpath(WORKSPACE)
    parent_path = os.path.realpath(os.path.join(WORKSPACE, parent))
    if not parent_path.startswith(workspace_path + os.sep):
        raise ValueError("This folder is outside workspaces/.")
    roadmap = _roadmap_value(row, link) if row else "—"
    row = row or {}
    with workspace_lock():
        requirements = parse_requirements()
        existing = next((r for r in requirements if r["name"] == name), None)
        if existing:
            where = f"workspaces/{existing['folder']}" if existing["folder"] else existing["source"]
            raise ValueError(f"This requirement already has a card: {where}. Use it instead of creating another.")
        if os.path.exists(parent_path) and not os.path.isdir(parent_path):
            raise ValueError("A file already uses the product line or quarter path.")
        base = slug or slugify(name)
        folder = base
        number = 2
        while not slug and os.path.lexists(os.path.join(parent_path, folder)):
            suffix = f"-{number}"
            folder = base[:60 - len(suffix)].rstrip("-") + suffix
            number += 1
        rel = os.path.join(parent, folder)
        path = os.path.realpath(os.path.join(parent_path, folder))
        if not path.startswith(workspace_path + os.sep):
            raise ValueError("This folder is outside workspaces/.")
        if os.path.exists(os.path.join(path, "status.md")):
            raise ValueError("This folder already has a status.md; pick another folder name.")
        if os.path.exists(path) and not os.path.isdir(path):
            raise ValueError("A file with this name already exists; pick another folder name.")
        if not reuse_folder and os.path.isdir(path):
            raise ValueError("This folder already exists; pick another name.")
        today, _ = _now()
        record_id = next(_requirement_ids(requirements, today))
        body = (f"# {name}\n\n"
                "> Where this requirement stands. Written for people and read by the dashboard: dragging the card changes Column and adds a line under Updates.\n>\n"
                f"> Column is one of: {', '.join(COLUMNS)}.\n\n"
                f"- ID: {record_id}\n- Column: {column}\n"
                f"- Delivery month: {row.get('month') or '—'}\n- Owner: {row.get('owner') or '—'}\n"
                f"- Roadmap: {roadmap}\n- Discussion: —\n\n"
                "## Current situation\n\n—\n\n## Updates\n\n"
                f"- {today} · {source} · Created ({via}), column \"{column}\"\n")
        os.makedirs(path, exist_ok=True)
        _write(os.path.join(path, "status.md"), body)
    return rel


def start(name, product, quarter, slug, column=IN_PROGRESS):
    """Start on the dashboard: create a not-yet-started roadmap requirement. Returns the relative path."""
    rows, _, _ = parse_snapshot()
    if not any(r["name"] == name for r in rows):
        raise ValueError("This requirement is not in the roadmap snapshot.")
    return new_requirement(name, product, quarter or None, slug, column, source="dashboard",
                           via="Start on the dashboard", reuse_folder=False)


# ---------- new input (ported from v2.2) ----------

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


def add_new_input(requirement, source, text, via="morning brief"):
    """Append "New input: NI-xxx · board|zoom · text" under Updates. Returns the new NI id.

    A board input for a requirement whose Requirement board capability is Off is not written; returns None."""
    if source not in INPUT_SOURCES:
        raise ValueError("Source must be board or zoom.")
    text, via = _clean(text, 300).replace(" · ", " - "), _clean(via, 60) or "morning brief"
    if not text:
        raise ValueError("Say what changed.")
    today, _ = _now()
    with workspace_lock():
        req = _folder_requirement(requirement)
        if source == "board" and effective_capabilities(req)["Requirement board"]["value"] == "Off":
            return None
        path = _ws_file(req["folder"], "status.md")
        md = _read(path)
        used = [int(m.group(2)) for line in md.splitlines() for m in [NEW_INPUT.search(line)] if m]
        ni = f"NI-{max(used, default=0) + 1:03d}"
        _write(path, append_update(md, f"- {today} · {via} · New input: {ni} · {source} · {text}"))
    return ni


def handle_input(requirement, ni, outcome, via="conversation"):
    """Append "Handled: NI-xxx → vN|ignored". Only for a pending input; never edits existing lines."""
    if not re.fullmatch(r"NI-\d{3,}", ni or "") or not re.fullmatch(r"v[1-9]\d*|ignored", outcome or ""):
        raise ValueError("Give an input like NI-004 and an outcome like v3 or ignored.")
    today, _ = _now()
    with workspace_lock():
        req = _folder_requirement(requirement)
        if ni not in req["pending_inputs"]:
            raise ValueError(f"{ni} is not a pending input on this requirement.")
        path = _ws_file(req["folder"], "status.md")
        _write(path, append_update(_read(path), f"- {today} · {_clean(via, 60)} · Handled: {ni} → {outcome}"))


# ---------- scope, capabilities, research.md (ported from v2.2) ----------

MD_LINK = re.compile(r"^\[([^\]\n]+)\]\((https?://[^\s)]+)\)$")
SESSION_ID = re.compile(r"[A-Za-z0-9_-]{8,80}")


def _table_cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _cell(value):
    return re.sub(r"\s+", " ", str(value if value is not None else "")).replace("|", "/").strip()[:500]


def profile_capabilities(text=None):
    """Capability defaults from ## Capabilities in profile.md; a missing section or line uses CAPABILITIES."""
    out = dict(CAPABILITIES)
    for line in _section(_read(PROFILE) if text is None else text, "Capabilities").splitlines():
        m = re.match(r"^- ([A-Za-z ]+): (On|Off)\s*$", line.strip())
        if m and m.group(1) in out:
            out[m.group(1)] = m.group(2)
    return out


def _scope_text(value, limit=120):
    text = _clean(value, limit).replace(" · ", " - ")
    if not text:
        raise ValueError("The scope entry is empty.")
    return text


def _scope_entries(md):
    """Lines under ## Scope -> (entries, capability overrides)."""
    entries, overrides = [], {}
    for line in _section(md, "Scope").splitlines():
        m = SCOPE_LINE.match(line.strip())
        if not m:
            continue
        kind, rest = m.group(1), m.group(2)
        if kind == "Capability":
            name, _, value = rest.rpartition(" · ")
            if name in CAPABILITIES and value in CAPABILITY_VALUES:
                overrides[name] = value
            continue
        if kind == "Keyword":
            entries.append({"kind": kind, "name": rest.strip(), "link": "", "role": "", "state": "confirmed",
                            "unresolved": "", "no_hits": 0})
            continue
        parts = [x.strip() for x in rest.split(" · ")]
        first, extra = parts[0], parts[1:]
        link = MD_LINK.match(first)
        entry = {"kind": kind, "name": link.group(1) if link else first, "link": link.group(2) if link else "",
                 "role": "", "state": "proposed", "unresolved": "", "no_hits": 0}
        for x in extra:
            if x in SCOPE_STATES:
                entry["state"] = x
            elif x.startswith("unresolved: "):
                entry["unresolved"] = x[len("unresolved: "):]
            elif re.fullmatch(r"no hits: \d+", x):
                entry["no_hits"] = int(x.split(": ")[1])
            elif not entry["role"]:
                entry["role"] = x
        entries.append(entry)
    return entries, overrides


def _scope_line(e):
    if e["kind"] == "Keyword":
        return f"- Keyword: {e['name']}"
    label = f"[{e['name']}]({e['link']})" if e["link"] else e["name"]
    parts = [label] + ([e["role"]] if e["role"] else []) + [e["state"]]
    if e["unresolved"]:
        parts.append(f"unresolved: {e['unresolved']}")
    if e["no_hits"]:
        parts.append(f"no hits: {e['no_hits']}")
    return f"- {e['kind']}: " + " · ".join(parts)


def _write_scope(md, entries, overrides):
    """Rewrite ## Scope (placed before ## Updates); drop the section when it is empty."""
    lines = [f"- Capability: {k} · {v}" for k, v in overrides.items()] + [_scope_line(e) for e in entries]
    clean = _strip_fences(md)
    m = SCOPE_HEAD.search(clean)
    if m:
        nxt = SECTION_START.search(md, m.end())
        end = nxt.start() if nxt else len(md)
        md = md[:m.start()] + md[end:]
    if lines:
        section = "## Scope\n\n" + "\n".join(lines) + "\n\n"
        updates = re.search(r"^## Updates", _strip_fences(md), re.M)
        md = md[:updates.start()] + section + md[updates.start():] if updates else md.rstrip("\n") + "\n\n" + section
    return re.sub(r"\n{3,}", "\n\n", md).rstrip("\n") + "\n"


def _match_scope(entry, kind, value):
    value = (value or "").strip()
    return entry["kind"] == kind and (entry["name"].lower() == value.lower() or (entry["link"] and entry["link"] == value))


def _research_path(req):
    status = _ws_file(req["folder"], "status.md")
    path = os.path.join(os.path.dirname(status), RESEARCH_FILE)
    if os.path.islink(path) or os.path.islink(path + ".tmp"):
        raise ValueError("research.md must be a regular file in the requirement folder.")
    return path


def _research_skeleton(req):
    return (f"# Research: {req['name']}\n\n> Written by design-brain through workbench.py. "
            "Format: <plugin>/shared/research.md.\n\n- Checked through: —\n\n## Execution status\n\n"
            f"{RESEARCH_STATUS_HEADER}\n|---|---|---|---|---|---|---|---|\n\n## Excluded\n")


def _research_add(md, section, lines):
    """Append lines at the end of a ## section (created at the end when missing)."""
    m = re.search(rf"^## {re.escape(section)}[ \t]*\n", md, re.M)
    if not m:
        return md.rstrip("\n") + f"\n\n## {section}\n\n" + "\n".join(lines) + "\n"
    nxt = SECTION_START.search(md, m.end())
    at = nxt.start() if nxt else len(md)
    body = md[m.end():at].rstrip("\n")
    return md[:m.end()] + (body + "\n" if body.strip() else "\n") + "\n".join(lines) + "\n" + ("\n" + md[at:] if md[at:] else "")


def excluded(req):
    """[(kind, name, link)] listed under ## Excluded in research.md."""
    out = []
    for line in _section(_read(_research_path(req)), "Excluded").splitlines():
        m = re.match(r"^- (Person|Channel|Meeting|Doc|Keyword): (.+?) · ", line.strip())
        if m:
            link = MD_LINK.match(m.group(2))
            out.append((m.group(1), link.group(1) if link else m.group(2), link.group(2) if link else ""))
    return out


def _exclude(req, entry, reason, today):
    path = _research_path(req)
    md = _read(path) or _research_skeleton(req)
    name = f"[{entry['name']}]({entry['link']})" if entry.get("link") else entry["name"]
    _write(path, _research_add(md, "Excluded", [f"- {entry['kind']}: {name} · {reason} · {today}"]).rstrip("\n") + "\n")


def scope_change(requirement, action, kind, value, *, link="", role="", state="proposed", unresolved="", via="dashboard"):
    """Add, confirm, remove, resolve, or count a hit/miss on one ## Scope entry. Returns the entry list."""
    if kind not in SCOPE_KINDS:
        raise ValueError(f"Kind must be one of: {', '.join(SCOPE_KINDS)}.")
    if action not in ("add", "confirm", "remove", "resolve", "miss", "hit"):
        raise ValueError("Unknown scope action.")
    if state not in SCOPE_STATES:
        raise ValueError("State must be proposed or confirmed.")
    value = _scope_text(value)
    link = _clean_url(link) if link else ""
    role, unresolved = (_clean(role, 40).replace(" · ", " - ") if role else ""), _clean(unresolved, 60).replace(" · ", " - ")
    today, _ = _now()
    with workspace_lock():
        req = _folder_requirement(requirement)
        path = _ws_file(req["folder"], "status.md")
        md = _read(path)
        entries, overrides = _scope_entries(md)
        found = next((e for e in entries if _match_scope(e, kind, value) or (link and _match_scope(e, kind, link))), None)
        if action == "add":
            if found:
                if state == "confirmed" and found["state"] != "confirmed":
                    found["state"] = "confirmed"
                else:
                    return entries
            else:
                if state == "proposed" and any(k == kind and (n.lower() == value.lower() or (link and l == link))
                                               for k, n, l in excluded(req)):
                    raise ValueError("This entry was excluded earlier; it is not proposed again.")
                entries.append({"kind": kind, "name": value, "link": link, "role": role,
                                "state": "confirmed" if kind == "Keyword" else state,
                                "unresolved": "" if link or kind == "Keyword" else (unresolved or ""), "no_hits": 0})
        else:
            if not found:
                raise ValueError("Can't find this scope entry. The file may have just changed; refresh and try again.")
            if action == "confirm":
                found["state"] = "confirmed"
            elif action == "resolve":
                if link:
                    found["link"], found["unresolved"] = link, ""
                elif unresolved:
                    found["unresolved"] = unresolved
                else:
                    raise ValueError("Give a link, or the reason it could not be resolved.")
            elif action == "hit":
                found["no_hits"] = 0
            elif action == "miss":
                if found["state"] != "proposed" or found["kind"] == "Keyword":
                    return entries
                found["no_hits"] += 1
                if found["no_hits"] >= SCOPE_NO_HITS_LIMIT:
                    entries.remove(found)
                    _exclude(req, found, f"no hits ×{SCOPE_NO_HITS_LIMIT}", today)
            else:
                entries.remove(found)
                _exclude(req, found, f"removed by the designer ({_clean(via, 40)})", today)
        _write(path, _write_scope(md, entries, overrides))
        return entries


def effective_capabilities(req, profile_text=None):
    """{name: {"value": On|Off, "default": On|Off, "overridden": bool}} for one requirement."""
    defaults = profile_capabilities(profile_text)
    _, overrides = _scope_entries(_read(_ws_file(req["folder"], "status.md")))
    return {k: {"value": overrides.get(k, v), "default": v, "overridden": k in overrides} for k, v in defaults.items()}


def data_tools(root=ROOT):
    """Whether line C (online data) can run here: which data tools are on PATH and the last recorded sign-in check."""
    installed = [t for t in DATA_TOOLS if shutil.which(t)]
    ready = "mms-dashboard-cli" in installed and "mms-semantic-cli" in installed
    check = connector_checks(root).get("data")
    return {"installed": installed, "ready": ready, "last_check": check,
            "status": "Not installed" if not ready else ("OK" if check and check["status"] == "ok" else "Check sign-in")}


def set_capability(name, value, requirement=""):
    """Workspace default (profile ## Capabilities) or a requirement override (## Scope Capability line)."""
    if name not in CAPABILITIES or value not in CAPABILITY_VALUES:
        raise ValueError(f"Capability must be one of: {', '.join(CAPABILITIES)}; value On or Off.")
    with workspace_lock():
        if not requirement:
            md = _read(PROFILE)
            if not re.search(r"^## Capabilities", md, re.M):
                md = (md.rstrip("\n") + "\n\n## Capabilities\n\nWorkspace defaults for requirements. A requirement can "
                      "override them in its status.md (## Scope). A missing line means the default (On, except Continuous tracking: Off).\n\n")
            m = re.search(rf"^- {re.escape(name)}: (On|Off)[ \t]*$", md, re.M)
            if m:
                md = md[:m.start()] + f"- {name}: {value}" + md[m.end():]
            else:
                md = _research_add(md, "Capabilities", [f"- {name}: {value}"])
            _write(PROFILE, md.rstrip("\n") + "\n")
            return
        req = _folder_requirement(requirement)
        path = _ws_file(req["folder"], "status.md")
        md = _read(path)
        entries, overrides = _scope_entries(md)
        if profile_capabilities().get(name) == value:
            overrides.pop(name, None)
        else:
            overrides[name] = value
        _write(path, _write_scope(md, entries, overrides))


def research_log(requirement, data):
    """Append Execution status rows and Tracking log lines to research.md and move Checked through.

    data: {"status": [{"line", "source", "status", "results", "in_scope", "tokens", "estimated", "note"}],
           "checked_through": "YYYY-MM-DD HH:MM", "tracking": ["- YYYY-MM-DD · Chat · … · [source](link)"]}"""
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")
    today, _ = _now()
    rows = []
    for row in data.get("status") or []:
        if not isinstance(row, dict) or row.get("line") not in RESEARCH_LINES or row.get("status") not in RESEARCH_STATUSES:
            raise ValueError(f"Each status row needs line ({', '.join(RESEARCH_LINES)}) and status ({', '.join(RESEARCH_STATUSES)}).")

        def num(key):
            value = row.get(key, "")
            if value in ("", None):
                return "—"
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f"{key} must be a whole number.")
            return str(value)
        tokens = num("tokens")
        if tokens != "—" and row.get("estimated"):
            tokens = "~" + tokens
        rows.append("| " + " | ".join([today, row["line"], _cell(row.get("source")) or "—", row["status"], num("results"),
                                       num("in_scope"), tokens, _cell(row.get("note")) or ""]) + " |")
    tracking = [_clean(x, 600) for x in data.get("tracking") or []]
    if any(not x.startswith("- ") for x in tracking):
        raise ValueError("Tracking lines start with '- '.")
    checked = data.get("checked_through")
    if checked and not re.fullmatch(r"\d{4}-\d{2}-\d{2}( \d{2}:\d{2})?", str(checked)):
        raise ValueError("checked_through is YYYY-MM-DD HH:MM.")
    with workspace_lock():
        req = _folder_requirement(requirement)
        path = _research_path(req)
        md = _read(path) or _research_skeleton(req)
        if rows:
            if RESEARCH_STATUS_HEADER not in md:
                md = _research_add(md, "Execution status", [RESEARCH_STATUS_HEADER, "|---|---|---|---|---|---|---|---|"])
            md = _research_add(md, "Execution status", rows)
        if tracking:
            md = _research_add(md, "Tracking log", [f"### {today}", ""] + tracking)
        if checked:
            md = re.sub(r"^- Checked through: .*$", f"- Checked through: {checked}", md, count=1, flags=re.M)
        _write(path, md.rstrip("\n") + "\n")


def parse_research(req):
    """Checked through, the latest status row per (line, source), all rows, and the token total for one requirement."""
    md = _read(os.path.join(WORKSPACE, req["folder"], RESEARCH_FILE)) if req.get("folder") else ""
    checked = re.search(r"^- Checked through: (.+)$", md, re.M)
    rows = []
    for line in _section(md, "Execution status").splitlines():
        if not line.startswith("| 20"):
            continue
        cells = _table_cells(line)
        if len(cells) < 8:
            continue
        tokens = cells[6]
        rows.append({"date": cells[0], "line": cells[1], "source": cells[2], "status": cells[3],
                     "results": int(cells[4]) if cells[4].isdigit() else None,
                     "in_scope": int(cells[5]) if cells[5].isdigit() else None,
                     "tokens": int(tokens.lstrip("~")) if tokens.lstrip("~").isdigit() else None,
                     "estimated": tokens.startswith("~"), "note": cells[7]})
    latest = {}
    for r in rows:
        latest[(r["line"], r["source"])] = r
    return {"checked_through": checked.group(1).strip() if checked and checked.group(1).strip() != "—" else "",
            "latest": list(latest.values()), "rows": rows, "tokens": sum(r["tokens"] or 0 for r in rows),
            "estimated": any(r["estimated"] for r in rows)}


TRACKING_LIMIT = 5


def tracking_targets(requirement="", limit=TRACKING_LIMIT):
    """Requirements continuous tracking should search now, oldest Checked through first, and the ones skipped.

    Read only: unlike `scope list`, it does not mark the conversation, so the morning brief's other Zoom reads are
    never blocked by one requirement's switch. Without --requirement: Continuous tracking On, Zoom assets On, Column
    not Delivered or Closed, at most `limit`. With --requirement: that one, whatever its switches (reported)."""
    reqs = [r for r in parse_requirements() if r["folder"] and r["record_id"]]
    if requirement:
        reqs = [_folder_requirement(requirement)]
    picked, skipped = [], []
    for r in reqs:
        caps = {k: v["value"] for k, v in effective_capabilities(r).items()}
        entries, _ = _scope_entries(_read(_ws_file(r["folder"], "status.md")))
        item = {"requirement": r["record_id"], "name": r["name"], "column": r["column"],
                "checked_through": parse_research(r)["checked_through"], "tracking": caps["Continuous tracking"],
                "zoom_assets": caps["Zoom assets"], "pending_inputs": r["pending_inputs"],
                "scope": [e for e in entries if e["kind"] == "Keyword" or e["state"] == "confirmed"],
                "excluded": [{"kind": k, "name": n, "link": l} for k, n, l in excluded(r)]}
        if requirement:
            picked.append(item)
        elif caps["Continuous tracking"] != "On" or r["column"] in (DELIVERED, CLOSED):
            continue
        elif caps["Zoom assets"] != "On":
            skipped.append({**item, "reason": "Zoom assets Off"})
        else:
            picked.append(item)
    picked.sort(key=lambda x: x["checked_through"] or "0000")
    if not requirement and len(picked) > limit:
        skipped += [{**x, "reason": f"over the limit of {limit} this run"} for x in picked[limit:]]
        picked = picked[:limit]
    return {"track": picked, "skipped": skipped}


# ---------- which requirement a Claude conversation works on (for hooks/capability_guard.py) ----------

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


# ---------- materials (uploads), settings page, linked conversations (ported from v2.2) ----------

MATERIALS = "materials"
MATERIAL_TYPES = {".pdf": (b"%PDF",), ".docx": (b"PK\x03\x04",), ".png": (b"\x89PNG",), ".jpg": (b"\xff\xd8\xff",),
                  ".jpeg": (b"\xff\xd8\xff",), ".md": (), ".txt": ()}
MATERIAL_MAX = 25 * 1024 * 1024
MATERIALS_TOTAL_MAX = 200 * 1024 * 1024
SESSIONS_FILE = ".design-brain/sessions.json"
MAX_LINKED = 200   # conversations kept per requirement


def _mtime(path):
    """Modified time as 'YYYY-MM-DD HH:MM' (local), or '' when it can't be read."""
    try:
        return datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M")
    except OSError:
        return ""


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
                md = _research_add(md, "Languages", [f"- {label}: {value}"])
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


def requirement_choices():
    """Requirements with a folder and an ID, for /req: In progress first, then Waiting, Not started, the rest."""
    order = {IN_PROGRESS: 0, WAITING: 1, NOT_STARTED: 2}
    return sorted((r for r in parse_requirements() if r["folder"] and r["record_id"]),
                  key=lambda r: (order.get(r["column"], 3), r["name"].lower()))


def _cli(argv):
    if argv[:1] == ["history"]:     # version history (Design Git); the commands are in scripts/history.py
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import history
        return history.main(argv[1:])
    import argparse
    ap = argparse.ArgumentParser(prog="workbench.py", description="Create requirements and backfill their IDs.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="create a requirement")
    n.add_argument("--root", help="workspace folder (default: current directory)")
    n.add_argument("--name", required=True)
    n.add_argument("--product", required=True)
    n.add_argument("--quarter", help="quarter like 2027-Q1 (default: matching roadmap quarter, if available)")
    n.add_argument("--slug", default="")
    n.add_argument("--column", default=IN_PROGRESS)
    n.add_argument("--source", default="conversation")
    n.add_argument("--via", default="design-brain")
    backfill = sub.add_parser("backfill-requirement-ids", help="add missing IDs and update existing references")
    backfill.add_argument("--root", help="workspace folder (default: current directory)")
    link = sub.add_parser("link", help="add or remove a link under ## Assets in a requirement's status.md")
    link.add_argument("--root", help="workspace folder (default: current directory)")
    link.add_argument("--requirement", required=True, help="the requirement's ID or exact title")
    link.add_argument("--url", required=True)
    link.add_argument("--title", default="")
    link.add_argument("--kind", default="", choices=("",) + LINK_KINDS, help="default: from the domain")
    link.add_argument("--stage", default="", choices=("",) + LINK_STAGES, help="design stage (default: input)")
    link.add_argument("--remove", action="store_true")
    dismissals = sub.add_parser("dismissals", help="list repeated dismissal reasons or save an approved preference")
    dismissals.add_argument("--root", help="workspace folder (default: current directory)")
    dismissals.add_argument("--accept", nargs="+", metavar="DISMISSAL_ID")
    dismissals.add_argument("--preference", help="the rule approved by the designer")
    feedback = sub.add_parser("feedback", help="list, import, or record outcomes for requirement feedback")
    feedback.add_argument("--root", help="workspace folder (default: current directory)")
    feedback.add_argument("--requirement", required=True, help="the requirement's ID or exact title")
    feedback_action = feedback.add_mutually_exclusive_group()
    feedback_action.add_argument("--import", dest="ingest", action="store_true", help="read a JSON array from stdin")
    feedback_action.add_argument("--resolve", metavar="FEEDBACK_ID", help="record the outcome confirmed by the designer")
    feedback.add_argument("--outcome", choices=FEEDBACK_OUTCOMES)
    feedback.add_argument("--detail", default="", help="prototype version, reason, or discussion note")
    pending = sub.add_parser("pending-changes", help="list or batch-complete pending decisions and feedback for a requirement")
    pending.add_argument("--root", help="workspace folder (default: current directory)")
    pending.add_argument("--requirement", required=True, help="the requirement's ID or exact title")
    pending.add_argument("--apply-decisions", nargs="+", default=[], metavar="DECISION_ID",
                         help="mark these confirmed decisions as In design")
    pending.add_argument("--apply-feedback", nargs="+", default=[], metavar="FEEDBACK_ID",
                         help="mark these confirmed feedback items as Changed (requires --version)")
    pending.add_argument("--version", default="", help="prototype version containing the changes (e.g. Lo-fi v2)")
    sib = sub.add_parser("siblings", help="list other active requirements in the same product line")
    sib.add_argument("--root", help="workspace folder (default: current directory)")
    sib.add_argument("--requirement", default="", help="requirement ID or exact title (infers product line and excludes self)")
    sib.add_argument("--product", default="", help="product line folder name under workspaces/")
    taste = sub.add_parser("design-taste", help="list recurring review feedback themes (3+ signals) or save an approved taste rule")
    taste.add_argument("--root", help="workspace folder (default: current directory)")
    taste.add_argument("--accept", nargs="+", metavar="EVIDENCE_ID", help="evidence IDs from design-taste output")
    taste.add_argument("--rule", help="the designer-approved rule to save in personal/design-taste.md")
    exp = sub.add_parser("export", help="export a requirement folder as a clean offline handover zip")
    exp.add_argument("--root", help="workspace folder (default: current directory)")
    exp.add_argument("--requirement", required=True, help="the requirement's ID or exact title")
    exp.add_argument("--output", default="", help="output zip path (default: outputs/YYYY-MM-DD-export-<slug>.zip)")
    sc = sub.add_parser("scope", help="list, add, confirm, remove, resolve, or count hit/miss on ## Scope entries")
    sc.add_argument("action", choices=("list", "add", "confirm", "remove", "resolve", "miss", "hit"))
    sc.add_argument("--root", help="workspace folder (default: current directory)")
    sc.add_argument("--requirement", required=True, help="the requirement's ID or exact title")
    sc.add_argument("--kind", choices=tuple(k.lower() for k in SCOPE_KINDS))
    sc.add_argument("--value", default="", help="name (or the link for an existing entry)")
    sc.add_argument("--link", default="")
    sc.add_argument("--role", default="")
    sc.add_argument("--state", default="proposed", choices=SCOPE_STATES)
    sc.add_argument("--unresolved", default="", help="why only a name is known: pending, not found, 2 matches")
    cap = sub.add_parser("capability", help="set a capability default (workspace) or a requirement override")
    cap.add_argument("--root", help="workspace folder (default: current directory)")
    cap.add_argument("--scope", required=True, choices=("workspace", "requirement"))
    cap.add_argument("--requirement", default="")
    cap.add_argument("--name", required=True, choices=tuple(CAPABILITIES))
    cap.add_argument("--value", required=True, choices=CAPABILITY_VALUES)
    rl = sub.add_parser("research-log", help="append status rows and tracking lines to research.md (JSON on stdin)")
    rl.add_argument("--root", help="workspace folder (default: current directory)")
    rl.add_argument("--requirement", required=True, help="the requirement's ID or exact title")
    ni = sub.add_parser("new-input", help="flag something that may change a requirement's design (New input: NI-xxx)")
    ni.add_argument("--root", help="workspace folder (default: current directory)")
    ni.add_argument("--requirement", required=True, help="the requirement's ID or exact title")
    ni.add_argument("--source", required=True, choices=INPUT_SOURCES)
    ni.add_argument("--text", required=True, help="who · what changed, one line")
    ni.add_argument("--via", default="morning brief", help="where it was seen (Updates source)")
    hi = sub.add_parser("handle-input", help="record how a new input was handled")
    hi.add_argument("--root", help="workspace folder (default: current directory)")
    hi.add_argument("--requirement", required=True, help="the requirement's ID or exact title")
    hi.add_argument("--input", required=True, help="NI-xxx")
    hi.add_argument("--outcome", required=True, help="vN (the version that took it in) or ignored")
    tt = sub.add_parser("tracking-targets", help="requirements continuous tracking should search now (read only)")
    tt.add_argument("--root", help="workspace folder (default: current directory)")
    tt.add_argument("--requirement", default="", help="only this requirement, whatever its switches")
    snap = sub.add_parser("snapshot-write", help="overwrite records/roadmap-snapshot.md from board rows (JSON on stdin)")
    snap.add_argument("--root", help="workspace folder (default: current directory)")
    snap.add_argument("--json", default="-", help="- (stdin)")
    srcs = sub.add_parser("sources", help="list or change the ## Item sources table (requirement boards)")
    srcs.add_argument("action", choices=("list", "add", "set", "remove"))
    srcs.add_argument("--root", help="workspace folder (default: current directory)")
    srcs.add_argument("--product", default="", help="product line")
    srcs.add_argument("--board", default="", help="https://docs.zoom.us/... link")
    srcs.add_argument("--slug", default="")
    srcs.add_argument("--file-id", default="")
    act = sub.add_parser("active", help="show or clear the requirement this conversation works on")
    act.add_argument("--root", help="workspace folder (default: current directory)")
    act.add_argument("--clear", action="store_true")
    ls = sub.add_parser("link-session", help="link this Claude conversation to a requirement (sessions.json)")
    ls.add_argument("--root", help="workspace folder (default: current directory)")
    ls.add_argument("--requirement", required=True, help="the requirement's ID or exact title")
    ls.add_argument("--session", default=None, help="conversation id (default: CLAUDE_CODE_SESSION_ID)")
    rq = sub.add_parser("requirements", help="numbered list of requirements with a folder, In progress first (for /req)")
    rq.add_argument("--root", help="workspace folder (default: current directory)")
    prof = sub.add_parser("profile", help="show or change a settings field in personal/profile.md")
    prof.add_argument("action", choices=("show", "set"))
    prof.add_argument("--root", help="workspace folder (default: current directory)")
    prof.add_argument("--field", default="", help=", ".join(PROFILE_SETTABLE))
    prof.add_argument("--value", default="")
    it = sub.add_parser("item", help="add, update, or mark checked items in memory/open-items.md")
    it.add_argument("action", choices=("add", "update", "check"))
    it.add_argument("--root", help="workspace folder (default: current directory)")
    it.add_argument("--id", dest="item_id", default="", help="item ID like R-001 (for update)")
    it.add_argument("--ids", nargs="+", default=[], metavar="ITEM_ID", help="item IDs (for check)")
    it.add_argument("--kind", choices=("reply", "wait"), default="reply", help="reply (R-) or wait (W-) (for add)")
    it.add_argument("--title", default="", help="short summary, e.g. 'PM · send questions' (for add)")
    it.add_argument("--type", dest="item_type", default="", help="To do | To reply | Waiting (for add)")
    it.add_argument("--status", default="", help="item status (Open, To confirm, Done, ...)")
    it.add_argument("--requirement", default="", help="requirement ID, exact title, or '—'")
    it.add_argument("--source", default="—", help="source description or link (for add)")
    it.add_argument("--date", dest="seen_date", default="", help="First seen date YYYY-MM-DD (for add)")
    it.add_argument("--note", default="", help="context note")
    it.add_argument("--via", default="conversation", help="source label, e.g. 'morning brief', 'meeting follow-up'")
    it.add_argument("--summary", default="", help="Update line summary (for update)")
    dc = sub.add_parser("decision", help="add, update, or overturn a settled decision")
    dc.add_argument("action", choices=("add", "update", "overturn"))
    dc.add_argument("--root", help="workspace folder (default: current directory)")
    dc.add_argument("--id", dest="decision_id", default="", help="decision ID (D-NNN, <src>::<date> · <title>, or <date> · <title>)")
    dc.add_argument("--title", default="", help="decision title (for add)")
    dc.add_argument("--date", dest="dec_date", default="", help="decision date YYYY-MM-DD (for add)")
    dc.add_argument("--requirement", default="", help="requirement ID/title (omit or '—' for memory/decisions.md)")
    dc.add_argument("--decided-by", default="—", help="who decided (for add)")
    dc.add_argument("--source", default="—", help="source link or meeting (for add)")
    dc.add_argument("--point", action="append", default=[], dest="points", help="decision point (repeatable, for add)")
    dc.add_argument("--impact", default="", help="what it constrains or affects")
    dc.add_argument("--status", default="", help="In design | Not in design yet | Unconfirmed | Overturned")
    dc.add_argument("--by", default="", help="what overturned this decision (for overturn)")
    dc.add_argument("--reason", default="", help="optional overturn reason")
    dc.add_argument("--via", default="conversation", help="Update source label")
    dc.add_argument("--summary", default="", help="Update line summary")
    dc.add_argument("--checked", action="store_true", help="set Last checked timestamp (for update)")
    nt = sub.add_parser("note", help="resolve a (pending AI) dashboard note atomically")
    nt.add_argument("action", choices=("resolve",))
    nt.add_argument("--root", help="workspace folder (default: current directory)")
    nt.add_argument("--path", required=True, help="workspace-relative path, e.g. memory/open-items.md")
    nt.add_argument("--line", required=True, type=int, help="1-based line number from workspace.py pending-notes")
    nt.add_argument("--summary", required=True, help="what changed after processing the note")
    nt.add_argument("--via", default="dashboard note", help="Update source label (default: dashboard note)")
    tw = sub.add_parser("today-write", help="validate and overwrite memory/today.md from JSON on stdin")
    tw.add_argument("--root", help="workspace folder (default: current directory)")
    tw.add_argument("--json", default="-", help="- (stdin)")
    pr = sub.add_parser("preference", help="list, add, set-schedule, or remove entries in memory/preferences.md")
    pr.add_argument("action", choices=("list", "add", "set-schedule", "remove"))
    pr.add_argument("--root", help="workspace folder (default: current directory)")
    pr.add_argument("--section", choices=tuple(PREFERENCE_SECTIONS), default="general", help="target section (for add)")
    pr.add_argument("--text", default="", help="preference rule text (for add)")
    pr.add_argument("--value", default="", help="schedule value, e.g. 'workdays 09:00', 'declined', 'manual'")
    pr.add_argument("--match", default="", help="unique substring to remove (for remove)")
    a = ap.parse_args(argv)
    if not os.path.isfile(PROFILE):
        print(f"Not a Design Brain workspace (no personal/profile.md): {ROOT}", file=sys.stderr)
        return 1
    try:
        if a.cmd == "preference":
            if a.action == "list":
                res = parse_preferences()
            elif a.action == "add":
                res = add_preference(a.text, section=a.section)
            elif a.action == "set-schedule":
                res = set_schedule_preference(a.value)
            else:
                res = remove_preference(a.match)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "item":
            if a.action == "add":
                res = add_item(a.kind, a.title, status=a.status or OPEN, item_type=a.item_type,
                               requirement=a.requirement, source=a.source, via=a.via,
                               note=a.note, first_seen_date=a.seen_date)
            elif a.action == "update":
                res = update_item(a.item_id, status=a.status, note=a.note, requirement=a.requirement,
                                  via=a.via, summary=a.summary)
            else:
                ids = list(a.ids) + ([a.item_id] if a.item_id else [])
                res = check_items(ids, via=a.via if a.via != "conversation" else "morning brief")
            print(json.dumps(res, ensure_ascii=False))
            return 0
        if a.cmd == "decision":
            if a.action == "add":
                res = add_decision(a.title, points=a.points, decided_by=a.decided_by, source=a.source,
                                   impact=a.impact or "—", status=a.status or NOT_IN_DESIGN,
                                   requirement=a.requirement, date_str=a.dec_date, via=a.via,
                                   summary=a.summary or "Recorded")
            elif a.action == "update":
                res = update_decision(a.decision_id, status=a.status, impact=a.impact,
                                      requirement=a.requirement, via=a.via, summary=a.summary, checked=a.checked)
            else:
                res = overturn_decision(a.decision_id, by=a.by, via=a.via, reason=a.reason)
            print(json.dumps(res, ensure_ascii=False))
            return 0
        if a.cmd == "note":
            res = resolve_pending_note(a.path, a.line, a.summary, via=a.via)
            print(json.dumps(res, ensure_ascii=False))
            return 0
        if a.cmd == "today-write":
            if a.json != "-":
                raise ValueError("Pass the Today payload as JSON on stdin with --json -.")
            print(json.dumps(write_today(json.load(sys.stdin)), ensure_ascii=False))
            return 0
        if a.cmd == "scope":
            if a.action == "list":
                req = _folder_requirement(a.requirement)
                entries, _ = _scope_entries(_read(_ws_file(req["folder"], "status.md")))
                session = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
                if req["record_id"]:
                    set_active(session, req["record_id"])   # the capability guard now applies this requirement's switches
                    link_session(req["record_id"], session)  # shows on the dashboard's Conversations tab
                print(json.dumps({"requirement": req["record_id"] or req["name"], "entries": entries,
                                  "capabilities": effective_capabilities(req),
                                  "data_tools": data_tools(),
                                  "excluded": [{"kind": k, "name": n, "link": l} for k, n, l in excluded(req)]},
                                 ensure_ascii=False, indent=2))
                return 0
            if not a.kind or not (a.value or a.link):
                raise ValueError("Give --kind and --value.")
            entries = scope_change(a.requirement, a.action, a.kind.capitalize(), a.value or a.link, link=a.link,
                                   role=a.role, state=a.state, unresolved=a.unresolved, via="conversation")
            print(json.dumps(entries, ensure_ascii=False))
            return 0
        if a.cmd == "capability":
            if (a.scope == "requirement") != bool(a.requirement):
                raise ValueError("Use --requirement with --scope requirement only.")
            set_capability(a.name, a.value, a.requirement)
            print(f"{a.name}: {a.value}")
            return 0
        if a.cmd == "research-log":
            research_log(a.requirement, json.load(sys.stdin))
            print("research.md updated")
            return 0
        if a.cmd == "snapshot-write":
            if a.json != "-":
                raise ValueError("Pass the rows as JSON on stdin with --json -.")
            print(json.dumps(write_snapshot(json.load(sys.stdin)), ensure_ascii=False))
            return 0
        if a.cmd == "sources":
            if a.action == "list":
                rows = item_sources()
            elif not a.product:
                raise ValueError("Give --product.")
            else:
                rows = change_item_source(a.action, a.product, a.board, a.slug, a.file_id)
            print(json.dumps(rows, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "tracking-targets":
            print(json.dumps(tracking_targets(a.requirement), ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "new-input":
            ni = add_new_input(a.requirement, a.source, a.text, a.via)
            print(ni or "Not recorded: Requirement board is Off for this requirement.")
            return 0
        if a.cmd == "handle-input":
            handle_input(a.requirement, a.input, a.outcome)
            print(f"{a.input} → {a.outcome}")
            return 0
        if a.cmd == "link-session":
            req = _folder_requirement(a.requirement)
            if not req["record_id"]:
                raise ValueError("This requirement has no ID yet, so a conversation can't be linked to it.")
            if not link_session(req["record_id"], a.session, unhide=True):
                print("No conversation id: run this inside a Claude Code conversation, or pass --session.", file=sys.stderr)
                return 1
            print(f"Linked this conversation to {req['record_id']} · {req['name']}.")
            return 0
        if a.cmd == "requirements":
            reqs = requirement_choices()
            for i, r in enumerate(reqs, 1):
                print(f"{i}. {r['record_id']} · {r['name']} · {r['column']}")
            if not reqs:
                print("No requirements with a folder yet.")
            return 0
        if a.cmd == "profile":
            if a.action == "show":
                print(json.dumps(profile_settings(), ensure_ascii=False, indent=2))
            else:
                set_profile(a.field, a.value)
                print(f"Saved {a.field}.")
            return 0
        if a.cmd == "active":
            session = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
            if a.clear:
                set_active(session, "")
                print("Cleared: this conversation no longer works on a requirement.")
            else:
                print(active_requirement(session) or "No requirement recorded for this conversation.")
            return 0
        if a.cmd == "export":
            result = export_requirement(a.requirement, a.output)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "design-taste":
            if a.accept:
                result = accept_taste_rule(a.accept, a.rule)
                print(json.dumps(result, ensure_ascii=False, indent=2))
            elif a.rule is not None:
                raise ValueError("Use --accept with the evidence IDs to save a design taste rule.")
            else:
                print(json.dumps(taste_suggestions(), ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "siblings":
            result = sibling_requirements(a.requirement or None, a.product or None)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "pending-changes":
            if a.apply_decisions or a.apply_feedback:
                result = apply_pending_changes(
                    a.requirement, decision_ids=a.apply_decisions, feedback_ids=a.apply_feedback, version=a.version,
                )
            else:
                if a.version:
                    raise ValueError("Use --apply-decisions or --apply-feedback when passing --version.")
                result = pending_changes(a.requirement)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "feedback":
            if a.resolve:
                resolve_feedback(a.requirement, a.resolve, a.outcome, a.detail, via="conversation")
                print(f"Recorded {a.outcome} for {a.resolve}.")
            else:
                if a.outcome or a.detail:
                    raise ValueError("Use --resolve with a feedback ID to record an outcome.")
                result = import_feedback(a.requirement, json.load(sys.stdin)) if a.ingest else feedback_context(a.requirement)
                print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "dismissals":
            if a.accept:
                accept_dismissal_preference(a.accept, a.preference)
                print("Preference saved. The selected dismissals are processed.")
            elif a.preference is not None:
                raise ValueError("Use --accept with the dismissal IDs to save a preference.")
            else:
                print(json.dumps(dismissal_suggestions(), ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "backfill-requirement-ids":
            added, updated, linked, unresolved = backfill_requirement_ids()
            print(f"Added {added} requirement IDs. Updated {updated} references. Linked {linked} cards to roadmap rows.")
            for entry in unresolved:
                print(f"Needs review: {entry}")
            return 0
        if a.cmd == "link":
            if a.remove:
                remove_link(a.requirement, a.url)
                print(f"Removed {a.url}")
            else:
                saved = add_link(a.requirement, a.url, a.title, a.kind, a.stage)
                print(f"Added {saved['kind']}: [{saved['title']}]({saved['url']}) · Stage: {saved['stage']}")
            return 0
        rel = new_requirement(a.name, a.product, a.quarter, a.slug, a.column, a.source, a.via)
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    print(f"workspaces/{rel}/status.md")
    return 0


if __name__ == "__main__":
    sys.exit(_cli(sys.argv[1:]))
