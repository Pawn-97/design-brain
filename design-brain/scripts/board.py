"""Assemble the data the dashboard shows. Used by build-dashboard.py and dashboard-server.py.

Read only: memory/ (open-items, decisions, today) and their archives, records/roadmap-snapshot.md, outputs/*.md,
requirement folders under workspaces/ that hold a status.md (and the names of their design files),
.design-brain/connectors.json, and personal/profile.md (name, language, and timezone).
No data lives in this script; everything on the page comes from those files.
"""
import json
import os
import re
import sys
from datetime import date, datetime, timedelta

import identity
import workbench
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


def read(path):
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read()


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


def due_days(month_text, today):
    """"Jan" / "January" / "1" / "2027-01" → days until the 1st of that month. A month already past counts as next year."""
    t = (month_text or "").lower()
    mo = None
    m = re.search(r"\b(\d{4})-(\d{1,2})\b", t)
    if m:
        mo = int(m.group(2))
    else:
        m = re.search(r"\b(" + "|".join(MONTHS) + r")[a-z]*\b", t)
        if m:
            mo = MONTHS.index(m.group(1)) + 1
        else:
            m = re.search(r"\b(\d{1,2})\b", t)
            mo = int(m.group(1)) if m else None
    if not mo or not 1 <= mo <= 12:
        return None
    year = today.year if mo >= today.month else today.year + 1
    return (date(year, mo, 1) - today).days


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
        r["due_days"] = due_days(r["month"], today)
        linked_items = [i for i in items if i["requirement_id"] == r["id"]]
        linked_decisions = [d for d in decisions if d["requirement_id"] == r["id"]]
        r["open_items"] = [i["id"] for i in linked_items if i["open"]]
        r["closed_items"] = [i["id"] for i in linked_items if not i["open"] and not i["proposed"]]
        r["open_decisions"] = [d["id"] for d in linked_decisions if d["open"]]
        r["decisions"] = [d["id"] for d in linked_decisions]
        file_labels = {f["label"] for f in r.get("files", []) if f.get("label")}
        r["stages"] = [label in file_labels for label in STAGE_LABELS]
        r["pending_feedback"] = sum(
            1 for fb in r.get("feedback", []) if fb.get("outcome") in (workbench.PROPOSED, "To discuss")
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


def build_backlog(reqs, my_names):
    """Roadmap requirements assigned to the designer that have no card yet (and are not completed)."""
    rows, quarter, _ = workbench.parse_snapshot()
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
        out.append({**row, "quarter": quarter, "slug": workbench.slugify(row["name"]),
                    "due_days": due_days(row["month"], today)})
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


def build_data():
    today = date.today()
    name = owner()
    with workbench.workspace_lock():
        reqs = workbench.parse_requirements()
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
    outputs = parse_outputs()
    rows, _, _ = workbench.parse_snapshot()
    products = sorted(set(workbench.products()) | {r["section"] for r in rows if r["section"] not in ("", "—")})
    profile = read(workbench.PROFILE)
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
        "backlog": build_backlog(reqs, [name] + identity.profile_aliases(ROOT)), "products": products,
        "pending_notes": workbench.pending_notes(),
        "types": [[k, v] for k, v in OUTPUT_TYPES.items() if any(o["type"] == k for o in outputs)]
                 + sorted({(o["type"], o["type_name"]) for o in outputs if o["type"] not in OUTPUT_TYPES}),
        "outputs": outputs,
    }


def write_page(data=None):
    """Fill the template with the data and write dashboard.html in the workspace root."""
    data = data or build_data()
    tpl = read(TEMPLATE).replace("/*__COPY__*/", read(COPY), 1)
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    with open(PAGE, "w", encoding="utf-8") as f:
        f.write(tpl.replace("/*__DATA__*/null", payload, 1))
    return data
