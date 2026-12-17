"""Read requirements, assets, open items, decisions and feedback without changing records."""
import os
import re
from urllib.parse import urlsplit
from schema import (
    ADMIN_PREFIX, ASSET_LINK, CLOSED, COLUMNS, DECISION_FIELDS, DECISION_HEAD, DESIGN_FILES,
    FEEDBACK_FIELDS, FEEDBACK_FILE, FEEDBACK_HEAD, FEEDBACK_NEW, FIELD_LABEL, HANDLED, IN_PROGRESS,
    ITEM_FIELDS, ITEM_HEAD, LINK_KINDS, LINK_STAGES, NEW_INPUT, NOT_IN_DESIGN, NOT_STARTED, OPEN,
    OVERTURNED, PENDING, PROFILE_FIELDS, PROPOSED, RECORD_FILES, REQUIREMENT_ID, REQ_HEAD, SECTION_START,
    SNAPSHOT_FIELDS, STATUS_FIELDS, TABLE_START, UNCONFIRMED, WAITING,
)
from wb_records import (
    DECISIONS, ITEMS, PROFILE, ROOT, SNAPSHOT, WORKSPACE, _blocks, _fields, _last_date, _mtime, _read,
    _section, _strip_fences, _walk_workspace, _ws_file, archives,
)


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


def _legacy_inputs(updates):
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
    parts = (folder or "").split(os.sep)
    quarter = f.get("Quarter") or (parts[1] if len(parts) >= 3 else "")
    return {
        "id": f.get("ID") or id_, "record_id": f.get("ID", ""),
        "name": name, "column": col if col in COLUMNS else NOT_STARTED,
        "quarter": quarter if re.fullmatch(r"[0-9]{4}-Q[1-4]", quarter) else "",
        "month": f.get("Delivery month", ""), "owner": f.get("Owner", ""), "roadmap": f.get("Roadmap", ""),
        "discussion": f.get("Discussion", ""), "situation": situation, "updates": updates, "timeline": _timeline(updates),
        "folder": folder, "source": source, "last_update": _last_date(updates), "archived": False,
        "files": [], "links": [],
        "legacy_inputs": _legacy_inputs(updates),
    }


def parse_requirements(*, folders=None, assets=True, archived=True):
    reqs = []
    for rel in (_walk_workspace() if folders is None else folders):
        md = _read(os.path.join(WORKSPACE, rel, "status.md"))
        h1 = re.search(r"^# (.+)$", md, re.M)
        top = md.split("\n## ", 1)[0]
        f, _ = _fields(top)
        updates = [l[2:].strip() for l in _section(md, "Updates").splitlines() if l.startswith("- ")]
        r = _req("ws:" + rel, h1.group(1).strip() if h1 else os.path.basename(rel), f,
                 _section(md, "Current situation"), updates, rel, f"workspaces/{rel}/status.md")
        r["files"], r["links"] = design_files(rel) if assets else [], _links(md)
        reqs.append(r)
    if not archived:
        return reqs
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


def _decision_files(requirements=None, *, archived=True):
    """[(src, path, owning requirement)]: src is 'memory' or a relative requirement folder."""
    files = [("memory", p, None) for p in [DECISIONS] + (archives("decisions") if archived else [])]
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


def parse_decisions(requirements=None, *, archived=True):
    out = []
    for src, path, owner in _decision_files(requirements, archived=archived):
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
                "source": f.get("Source", ""), "decided_by": f.get("Decided by", ""),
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


def parse_feedback(requirement, *, only=None):
    """A named lookup must distinguish an outcome from a second item with the same ID."""
    if not requirement["folder"]:
        return []
    rows = {}
    for name in (FEEDBACK_FILE, "decisions.md"):
        path = os.path.realpath(os.path.join(WORKSPACE, requirement["folder"], name))
        if path.startswith(ROOT + os.sep):
            seen = set()
            for id_, title, fields in _feedback_rows(_read(path)):
                if only is not None:
                    if id_ not in only:
                        continue
                    if id_ in rows:
                        previous_title, previous = rows[id_]
                        # Normal intake and outcome share the same key. Older files may lack keys.
                        key, prior = fields.get("Feedback key"), previous.get("Feedback key")
                        same = key == prior if key and prior else (
                            title == previous_title and fields.get("Source") == previous.get("Source"))
                        if id_ in seen or not same:
                            raise ValueError(f"Ambiguous feedback {id_} in {requirement['id']}. Check the source records.")
                    seen.add(id_)
                rows[id_] = (title, fields)
    if only is not None:
        missing = sorted(set(only) - rows.keys())
        if missing:
            raise ValueError(f"Can't find feedback {', '.join(missing)} on requirement {requirement['id']}.")
    return [{"id": id_, "summary": title, "key": fields.get("Feedback key", ""),
             "source_type": fields.get("Source type", ""), "source": fields.get("Source", ""),
             "first_seen": fields.get("First seen", ""), "outcome": fields.get("Outcome", FEEDBACK_NEW),
             "detail": fields.get("Detail", ""), "evidence": fields.get("Preference evidence", "")}
            for id_, (title, fields) in rows.items()]


def _folder_requirement(value, requirements=None):
    """A requirement with a folder, by its dashboard id, fixed ID, or exact title."""
    reqs = parse_requirements(assets=False) if requirements is None else requirements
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


def pending_notes(requirements=None):
    """Dashboard supplements still waiting for the AI: lines ending with (pending AI)."""
    files = [ITEMS, DECISIONS] + [p for s, p, _ in _decision_files(requirements) if s != "memory"]
    folders = _walk_workspace() if requirements is None else [r["folder"] for r in requirements if r["folder"]]
    files += [os.path.join(WORKSPACE, rel, "status.md") for rel in folders]
    return sum(_read(p).count(PENDING) for p in set(files))


def requirement_choices():
    """Requirements with a folder and an ID, for /req: In progress first, then Waiting, Not started, the rest."""
    order = {IN_PROGRESS: 0, WAITING: 1, NOT_STARTED: 2}
    return sorted((r for r in parse_requirements() if r["folder"] and r["record_id"]),
                  key=lambda r: (order.get(r["column"], 3), r["name"].lower()))
