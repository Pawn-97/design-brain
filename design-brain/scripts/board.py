"""Assemble the data the dashboard shows. Used by build-dashboard.py and dashboard-server.py.

Read only: memory/ (open-items, decisions, today) and their archives, records/roadmap-snapshot.md, outputs/*.md,
requirement folders under workspaces/ that hold a status.md (and the names of their design files),
.design-brain/connectors.json, and personal/profile.md (name, language, and timezone).
No data lives in this script; everything on the page comes from those files.
"""
import hashlib
import json
import os
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import asset_health
import behavior
import decision_evidence
import draft
import history
import identity
import workbench
from wb_records import read_batch, _read as read
import workspace
from workspace import IS_CODEX

ROOT = workbench.ROOT
ENDED_DAYS = 30   # the Closed column shows requirements closed in the last N days (or with open items); older ones are in History
WAIT_ALERT = 5    # flag Waiting items older than this many working days
TODAY_FILE = os.path.join(ROOT, "memory/today.md")
TEMPLATE = os.path.join(workbench.PLUGIN, "scripts/dashboard-template.html")
COPY = os.path.join(workbench.PLUGIN, "scripts/dashboard-copy.js")
PAGE = os.path.join(ROOT, "dashboard.html")
OUTPUT_TYPES = {"meeting-prep": "Meeting prep", "message-draft": "Message drafts"}
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
STAGE_LABELS = ("Discovery", "Wireframes", "UX flow", "Lo-fi prototype", "Lo-fi reviews", "Hi-fi prototype")


def owner():
    """The designer's real name: Name in personal/profile.md, else the computer account's full name."""
    return identity.workspace_name(ROOT)


def dashboard_language(profile):
    """Use the conversation language from the profile, or English when it is unset or unsupported."""
    languages = re.search(r"^## Languages[ \t]*\n(.*?)(?=^## |\Z)", profile, re.M | re.S)
    if not languages:
        return "en"
    field = re.search(r"^- Conversation and documents(?: \([^\n]*\))?:[ \t]*(.*)$", languages[1], re.M)
    if not field:
        return "en"
    value = field[1].strip().casefold()
    if re.search(r"\b(?:chinese|mandarin|zh(?:[-_][a-z0-9]+)*)\b|中文|汉语|漢語|普通话|普通話", value):
        return "zh"
    return "en"


def due_days(month_text, today, quarter=""):
    """Count down only when the delivery month and its year are known."""
    text = (month_text or "").strip().lower()
    dated = re.fullmatch(r"([0-9]{4})-(0?[1-9]|1[0-2])", text)
    if dated:
        year, mo = map(int, dated.groups())
    elif re.fullmatch(r"[0-9]{4}-Q[1-4]", quarter):
        year = int(quarter[:4])
        if re.fullmatch(r"0?[1-9]|1[0-2]", text):
            mo = int(text)
        elif text[:3] in MONTHS and text.isalpha():
            mo = MONTHS.index(text[:3]) + 1
        else:
            return None
        if (mo - 1) // 3 + 1 != int(quarter[-1]):
            return None
    else:
        return None
    return (date(year, mo, 1) - today).days if year else None


def workdays_since(text, today):
    """Working days (Mon–Fri) from First seen to today."""
    m = re.search(r"(\d{4}-\d{2}-\d{2})", text or "")
    if not m:
        return None
    d = datetime.strptime(m.group(1), "%Y-%m-%d").date()
    n = 0
    while d < today:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def build_requirements(reqs, items, decisions):
    today = date.today()
    for r in reqs:
        r["due_days"] = due_days(r["month"], today, r["quarter"])
        linked_items = [i for i in items if i["requirement_id"] == r["id"]]
        linked_decisions = [d for d in decisions if d["requirement_id"] == r["id"]]
        r["open_items"] = [i["id"] for i in linked_items if i["open"]]
        r["closed_items"] = [i["id"] for i in linked_items if not i["open"] and not i["proposed"]]
        r["open_decisions"] = [d["id"] for d in linked_decisions if d["open"]]
        r["decisions"] = [d["id"] for d in linked_decisions]
        for old in r["legacy_inputs"]:
            # Never infer an outcome. Only connect a unique direct source on the same requirement.
            matches = [(kind, row) for kind, rows in (("decision", linked_decisions), ("feedback", r["feedback"]))
                       for row in rows if row["source"].startswith("https://")
                       and row["source"] in re.findall(r"https://[^\s)]+", old["text"])]
            if len(matches) == 1:
                kind, row = matches[0]
                old["related"] = {"kind": kind, "id": row["id"], "title": row.get("title") or row.get("summary")}
        file_labels = {f["label"] for f in r.get("files", []) if f.get("label")}
        r["stages"] = [label in file_labels for label in STAGE_LABELS]
        r["pending_feedback"] = sum(
            1 for fb in r.get("feedback", []) if fb.get("outcome") in workbench.FEEDBACK_UNRESOLVED
        )
        r["overdue_waits"] = sum(
            1 for i in linked_items if i["open"] and i["kind"] == "wait" and (i.get("waited") or 0) >= WAIT_ALERT
        )
        ended_age = (today - datetime.strptime(r["last_update"], "%Y-%m-%d").date()).days if r["last_update"] else 999
        r["ended_on"] = r["last_update"] if r["column"] == workbench.CLOSED else None
        r["ended_recent"] = r["column"] != workbench.CLOSED or bool(r["open_items"]) or ended_age <= ENDED_DAYS


def _is_mine(designer, names):
    """The roadmap's Designer cell names this designer: their full name or one of their aliases, as a whole word.
    Never a surname or first name on its own, so Wei Wang does not match Peter Wang or Wei Zhang."""
    designer = designer.lower()
    if not designer:
        return False
    return any(re.search(rf"(?<!\w){re.escape(n.lower())}(?!\w)", designer) for n in names if n)


def build_backlog(reqs, my_names, snapshot=None):
    """Roadmap requirements assigned to the designer that have no card yet (and are not completed)."""
    rows, quarter, _ = snapshot or workbench.parse_snapshot()
    names = {r["name"] for r in reqs}
    started = {workbench.roadmap_row_name(r["roadmap"]) for r in reqs} - {""}   # survives renaming the card
    normed = {workbench.norm_name(r["name"]) for r in reqs}
    today = date.today()
    out = []
    for row in rows:
        if (row["designer"] and not _is_mine(row["designer"], my_names)) or "complet" in row["status"].lower():
            continue
        if row["design_needed"] and row["design_needed"].lower() != "yes":
            continue
        name = row["name"]
        normalized = workbench.norm_name(name)
        if name in names or name in started or (normalized and normalized in normed) \
                or any(name in r["roadmap"] for r in reqs if not workbench.roadmap_row_name(r["roadmap"])):
            continue
        out.append({**row, "quarter": row["quarter"] or quarter, "slug": workbench.slugify(row["name"]),
                    "due_days": due_days(row["month"], today, row["quarter"] or quarter)})
    out.sort(key=lambda x: (x["due_days"] if x["due_days"] is not None else 9999, x["name"]))
    return out


def parse_today():
    try:
        with open(TODAY_FILE, encoding="utf-8") as stream:
            text = stream.read()
            mtime = datetime.fromtimestamp(os.fstat(stream.fileno()).st_mtime).strftime("%Y-%m-%d %H:%M")
    except FileNotFoundError:
        return None
    body = text.lstrip()
    heading = re.match(r"# ([^\n]+)(?:\n|$)", body)
    if heading:
        body = body[heading.end():].lstrip()
    metadata = re.match(r"> ([^\n]+)(?:\n|$)", body)
    meta = metadata[1].strip() if metadata else ""
    if metadata:
        body = body[metadata.end():].strip()
    stamp = re.match(r"^(?:Generated\b|生成(?:于|时间)?)?[ :：]*(\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?)(?=$|[ \t·])", meta)
    generated = ""
    if stamp:
        try:
            datetime.fromisoformat(stamp[1])
            generated = stamp[1]
        except ValueError:
            pass
    coverage = {}
    section = re.search(r"^## Coverage[ \t]*\n(.*?)(?=^## |\Z)", body, re.M | re.S)
    if section:
        for field in ("Checked", "Not covered"):
            value = re.search(rf"^- {field}:[ \t]*([^\n]+)$", section[1], re.M)
            if value and value[1].strip():
                coverage[field] = value[1].strip()
        body = (body[:section.start()] + body[section.end():]).strip()
    suggestions = []
    section = re.search(r"^## Preference suggestions[ \t]*\n(.*?)(?=^## |\Z)", body, re.M | re.S)
    if section:
        pending = [{row["id"] for row in group["records"]} for group in workbench.dismissal_suggestions()]
        for ids, suggestion in re.findall(r"^- ([^\n]+?) · (.+)$", section[1], re.M):
            selected = set(ids.split())
            if (len({id_.split("/", 1)[0] for id_ in selected}) >= workbench.DISMISSAL_THRESHOLD
                    and any(selected <= group for group in pending)):
                suggestions.append(suggestion)
        body = (body[:section.start()] + body[section.end():]).strip()
    return {"title": heading[1].strip() if heading else "", "meta": meta, "body": body,
            "generated": generated, "mtime": mtime, "coverage": coverage, "preference_suggestions": suggestions}


def parse_outputs():
    d = os.path.join(ROOT, "outputs")
    items = []
    if not os.path.isdir(d):
        return items
    for fn in os.listdir(d):
        m = re.match(r"(\d{4}-\d{2}-\d{2})-(.+)\.md$", fn)
        if not m:
            continue
        rest = m.group(2)
        slug = max((k for k in OUTPUT_TYPES if rest == k or rest.startswith(k + "-")), key=len, default=rest)
        text = read(os.path.join(d, fn))
        h1 = re.search(r"^# (.+)$", text, re.M)
        items.append({"file": fn, "date": m.group(1), "type": slug, "type_name": OUTPUT_TYPES.get(slug, slug),
                      "title": h1.group(1).strip() if h1 else fn,
                      "mtime": os.path.getmtime(os.path.join(d, fn)), "content": text})
    items.sort(key=lambda x: (x["date"], x["mtime"]), reverse=True)
    for o in items:
        o.pop("mtime")
    return items


_HISTORY_CACHE = {}   # (ref state, requirement ID, folder, files present) → (versions, stale); refs change on every commit


def _history_token():
    try:
        return history._git(ROOT, "show-ref", "--head", ok=(0, 1))[1]
    except (history.HistoryError, OSError):
        return None


def _history_of(req, token):
    """list_versions and stale for one requirement, reused until the history repository changes."""
    top = os.path.join(workbench.WORKSPACE, req["folder"])
    present = tuple(os.path.exists(os.path.join(top, n.rstrip("/"))) for s_ in history.STAGES for n in history.STAGE_FILES[s_])
    key = (token, req["record_id"], req["folder"], present)
    if token is None or key not in _HISTORY_CACHE:
        try:
            value = (history.list_versions(ROOT, req["record_id"])["versions"], history.stale(ROOT, req["record_id"], folder="workspaces/" + req["folder"]))
        except (history.HistoryError, OSError, ValueError):
            value = ([], None)
        if token is None:
            return value
        if len(_HISTORY_CACHE) > 500:
            _HISTORY_CACHE.clear()
        _HISTORY_CACHE[key] = value
    return _HISTORY_CACHE[key]


def _history_state():
    """(usable, reason) for version history in this workspace."""
    if not history.git_available():
        return False, "git not found"
    if not history._ready(ROOT):
        return False, "no versions yet"
    return True, ""


def _stages(req, stale, row, mats):
    """Flow-chart nodes. Stage states come from history.stale (formal versions only); without history, from files."""
    inputs = len(mats) + sum(1 for l in req.get("links") or [] if l.get("stage", "input") == "input") + (1 if row else 0)
    nodes = [{"stage": "input", "state": "done" if inputs else "not_started", "files": [m["path"] for m in mats],
              "versions": [], "reason": None, "count": inputs}]
    if stale:
        return nodes + [dict(n) for n in stale["stages"]]   # copies: stale is cached and the nodes get links added
    top = os.path.join(workbench.WORKSPACE, req["folder"])
    present = {s_: [n for n in history.STAGE_FILES[s_] if os.path.exists(os.path.join(top, n.rstrip("/")))]
               for s_ in history.STAGES}
    last = max((i for i, s_ in enumerate(history.STAGES) if present[s_]), default=-1)
    for i, s_ in enumerate(history.STAGES):
        state = "in_progress" if present[s_] else "skipped" if s_ == "direction" and i < last else "not_started"
        nodes.append({"stage": s_, "state": state, "files": present[s_], "versions": [], "reason": None})
    return nodes


LANG_COPY = re.compile(r"^(.+?)\.[a-z]{2}(?:-[a-z]{2,4})?\.(md|html)$", re.I)   # discovery.en.md → discovery.md
EXTRA_STAGE_FILES = {"prototype-hifi-share.html": "hifi"}


def _place_files(nodes, req):
    """Give each flow node its links and its extra files (language copies such as discovery.en.md, the shareable
    hi-fi HTML). Returns the design files that match no stage."""
    owner = {name.rstrip("/"): s_ for s_ in history.STAGES for name in history.STAGE_FILES[s_]}
    owner.update(EXTRA_STAGE_FILES)
    staged = {f.rstrip("/") for n in nodes for f in (n["files"] if n["stage"] != "input" else [])}
    by_stage = {n["stage"]: n for n in nodes}
    for n in nodes:
        n["links"] = [l for l in req.get("links") or [] if l.get("stage", "input") == n["stage"]]
        n["extra"] = []
    other = []
    for f in req.get("files") or []:
        name = f["path"][len(req["folder"]) + 1:]
        top = name.split("/")[0]
        if top in staged:
            continue
        copy = LANG_COPY.match(name)
        stage = owner.get(name) or owner.get(top) or (owner.get(f"{copy.group(1)}.{copy.group(2)}") if copy else None)
        (by_stage[stage]["extra"] if stage in by_stage else other).append(f["path"])
    return other


def requirement_detail(req, versions_ok, token=None, rows=None):
    """Research, access, board, materials, versions and conversations for one requirement."""
    md = read(os.path.join(workbench.WORKSPACE, req["folder"], "status.md"))
    row = workbench.board_row(req, rows)
    mats = workbench.materials(req)
    versions, stale = _history_of(req, token) if versions_ok and req["record_id"] else ([], None)
    stages = _stages(req, stale, row, mats)
    linked = {ref["path"] for ref in req.get("explorations", [])}
    other = [p for p in _place_files(stages, req) if p not in linked]
    return {
        "capabilities": workbench.effective_capabilities(req, status_text=md),
        "research": workbench.parse_research(req),
        "sessions": workbench.sessions(req["record_id"]) if req["record_id"] else [],
        "materials": mats, "row": row, "versions": versions,
        "stages": stages, "other_files": other,
        "health": asset_health.inspect_assets(ROOT, req, versions, stages),
    }


def settings_data():
    """Settings-page data (v2.2): profile fields, Item sources, capability defaults, and what can run now."""
    try:
        report = workspace.capability_report(ROOT, workbench)
    except (OSError, ValueError) as e:
        report = {"error": f"{type(e).__name__}: {e}"}
    return {"profile": workbench.profile_settings(), "profile_fields": list(workbench.PROFILE_SETTABLE),
            "sources": workbench.item_sources(), "capabilities": workbench.profile_capabilities(),
            "doctor": report}


def map_source_state(folder, language):
    """Check the whole source and detect a changed page or a replaced source marker."""
    try:
        with open(os.path.join(folder, "requirement-map.html"), "rb") as page:
            head = page.read(1024)
            source = re.search(rb'<meta name="design-brain-source" content="([a-f0-9]{64})"', head)
            if b'design-brain-integrity' in head:
                seal = re.search(rb'<meta name="design-brain-integrity" content="([a-f0-9]{64})" />', head)
                if not seal:
                    return "unavailable"
                body = hashlib.sha256(head[:seal.start(1)] + head[seal.end(1):])
                body.update(page.read())
                if body.hexdigest() != seal[1].decode("ascii"):
                    return "unavailable"
        if not source:
            return "legacy"
        with open(os.path.join(folder, "discovery.md"), "rb") as document:
            digest = hashlib.sha256((language + "\n").encode("utf-8") + document.read()).hexdigest()
        return "current" if source[1].decode("ascii") == digest else "changed"
    except OSError:
        return "unavailable"


@read_batch()
def build_data():
    today = date.today()
    name = owner()
    with workbench.workspace_lock():
        reqs = workbench.parse_requirements()
        explorations = draft.catalog(reqs)
        items = workbench.parse_items()
        decisions = workbench.parse_decisions(reqs)
        for req in reqs:
            req["feedback"] = workbench.parse_feedback(req)
        field_issues = workbench.field_issues(reqs)
    active = {r["id"] for r in reqs if r["folder"] and r["column"] != workbench.CLOSED}
    by_folder = {r["folder"]: r for r in reqs if r["folder"]}
    for i in items:
        req = workbench.resolve_requirement(i["requirement"], reqs)
        i["requirement_id"] = req["id"] if req else None
        i["loose"] = i["requirement_id"] not in active
        i["waited"] = workdays_since(i["first_seen"], today) if i["kind"] == "wait" and i["open"] else None
    for d in decisions:
        req = (workbench.resolve_requirement(d["requirement"], reqs, legacy_decision=True)
               if d["src"] == "memory" else by_folder.get(d["src"]))
        d["requirement_id"] = req["id"] if req else None
    build_requirements(reqs, items, decisions)
    versions_ok, history_reason = _history_state()
    token = _history_token() if versions_ok else None
    snapshot = workbench.parse_snapshot()
    rows = snapshot[0]
    profile = read(workbench.PROFILE)
    language = workbench.profile_settings(profile)["Document language"] or "—"
    for r in reqs:
        for asset in r.get("files", []):
            if asset["label"] == "Requirement map":
                asset["map_source"] = map_source_state(os.path.join(workbench.WORKSPACE, r["folder"]), language)
        r["detail"] = requirement_detail(r, versions_ok, token, rows) if r["folder"] else None
        if r["detail"]:
            checks = r["detail"]["health"]["checks"]
            for row in r["feedback"]:
                if row["outcome"] == "Changed" or any(c.get("feedback") == row["id"] for c in checks):
                    row["verification"] = behavior.change_status(Path(workbench.WORKSPACE, r["folder"]), checks, row["id"])
    by_id = {r["id"]: r for r in reqs}
    for decision in decisions:
        req = by_folder.get(decision["src"]) or by_id.get(decision["requirement_id"])
        if req and req.get("detail"):
            ref = decision["record_id"] or decision["id"]
            decision["checks"] = [c for c in req["detail"]["health"]["checks"]
                                  if c["decision"] == ref]
            if decision["checks"] or decision["status"] == "In design":
                decision["verification"] = behavior.change_status(Path(workbench.WORKSPACE, req["folder"]),
                                                                   decision["checks"], ref)
    decision_evidence.attach(reqs, decisions)
    outputs = parse_outputs()
    products = sorted(set(workbench.products()) | {r["section"] for r in rows if r["section"] not in ("", "—")})
    timezone_field = re.search(r"^- Timezone:[ \t]*(.+)$", profile, re.M)
    timezone = timezone_field[1].strip() if timezone_field else ""
    return {
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "platform": sys.platform,
        "host": "codex" if IS_CODEX else "claude",
        "language": dashboard_language(profile),
        "timezone": "" if identity.PLACEHOLDER.match(timezone) else timezone,
        "connectors": workbench.connector_checks(),
        "owner": name, "owner_first": name.split()[0] if name else "",
        "columns": workbench.COLUMNS,
        "dismissal_reasons": workbench.DISMISSAL_REASONS,
        "feedback_outcomes": workbench.FEEDBACK_OUTCOMES,
        "ended_days": ENDED_DAYS, "wait_alert": WAIT_ALERT,
        "today": parse_today(),
        "field_issues": field_issues,
        "requirements": reqs, "items": items, "decisions": decisions,
        "backlog": build_backlog(reqs, [name] + identity.profile_aliases(ROOT), snapshot), "products": products,
        "pending_notes": workbench.pending_notes(reqs),
        "types": [[k, v] for k, v in OUTPUT_TYPES.items() if any(o["type"] == k for o in outputs)]
                 + sorted({(o["type"], o["type_name"]) for o in outputs if o["type"] not in OUTPUT_TYPES}),
        "outputs": outputs, "explorations": explorations,
        "board_read_at": workbench.snapshot_read_at(),
        "history": {"ok": versions_ok, "reason": history_reason},
        "settings": settings_data(),
    }


def write_page(data=None):
    """Fill the template with the data and write dashboard.html in the workspace root."""
    data = data or build_data()
    tpl = read(TEMPLATE).replace("/*__COPY__*/", read(COPY), 1)
    tpl = tpl.replace("/*__EXPLORATIONS__*/", read(os.path.join(workbench.PLUGIN, "scripts/dashboard-explorations.js")), 1)
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    with open(PAGE, "w", encoding="utf-8") as f:
        f.write(tpl.replace("/*__DATA__*/null", payload, 1))
    return data
