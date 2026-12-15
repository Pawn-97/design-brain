"""Manage preference sections, schedules and dismissal evidence."""
import os
import re
from schema import (
    DISCARD_UPDATE, DISMISSAL_REASONS, DISMISSAL_ROW, DISMISSAL_THRESHOLD, ITEM_HEAD, NO_DISMISSAL_REASON,
    PREFERENCE_DISMISSALS, PREFERENCE_SECTIONS, PROPOSED,
)
from wb_records import (
    DISMISSALS, ITEMS, PREFERENCES, _clean, _fields, _now, _read, _strip_fences, _updated_block, _write,
    workspace_lock,
)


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
