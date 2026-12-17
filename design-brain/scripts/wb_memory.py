"""Validated updates to items, decisions, pending notes and Today."""
import os
import re
from contextlib import nullcontext
from datetime import datetime
from schema import (
    DECISION_ACTIONS, DECISION_HEAD, DECISION_ID, DECISION_STATUSES, DISCARD_UPDATE, DISMISSAL_REASONS,
    DISMISSAL_THRESHOLD, ITEM_ACTIONS, ITEM_HEAD, NOT_IN_DESIGN, OPEN, OVERTURNED, PENDING, PROCESSED,
    PROPOSED, R_STATUSES, W_STATUSES,
)
from wb_index import (
    _active_requirement, _decision_files, _parse_items, _feedback_path, _folder_requirement, parse_items,
    parse_requirements, resolve_requirement,
)
from wb_preferences import _apply_discard, _dismissal_file, _dismissal_groups
from wb_records import (
    DECISIONS, DISMISSALS, ITEMS, PREFERENCES, ROOT, TODAY, read_batch, _active, _blocks, _clean, _fields, _locate,
    _now, _read, _replace_block, _restore, _set_field, _strip_fences, _updated_block, _write, _ws_file,
    archives, workspace_lock,
)


def _check_design_status(src, short, block, requirements):
    """A team convention has no prototype. A requirement decision needs evidence."""
    fields, _ = _fields(block)
    if fields.get("Status") == "In design":
        return None
    if src == "memory":
        owner = fields.get("Requirement", "")
        if owner in ("", "—", "-"):
            return None
        req = resolve_requirement(owner, requirements, legacy_decision=True)
    else:
        req = _folder_requirement("ws:" + src, requirements)
    if not req or not req["folder"] or fields.get("Status") != NOT_IN_DESIGN:
        raise ValueError("Confirm the requirement and decision before applying it.")
    from wb_feedback import _verify_changes
    return _verify_changes(req, {fields.get("ID") or f"{src}::{short}": set()})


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
        checks = None
        if kind == "decision" and (path is None or action == "done"):
            reqs = parse_requirements(assets=False)
            dec_src, dec_path, dec_short, block = _find_decision(id_, reqs)
            if action == "done":
                checks = _check_design_status(dec_src, dec_short, block, reqs)
            path = DECISIONS if dec_src == "memory" else dec_path
            match = (lambda m, t=dec_short: f"{m.group(1)} · {m.group(2).strip()}" == t)
        if path == ITEMS:
            _active(ITEMS, "open-items", head, match)
        elif path == DECISIONS:
            _active(DECISIONS, "decisions", head, match)
        _replace_block(path, head, match, edit)
        if checks:
            from wb_feedback import _record_settlement
            _record_settlement(checks)


def create(kind, title, requirement="", note=""):
    """New item from the dashboard. kind: reply (to do) / wait (waiting on others). Returns the new id."""
    return add_item(kind, title, requirement=requirement, note=note, source="added on the dashboard",
                    via="dashboard", _dashboard=True)["id"]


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
             note="", first_seen_date="", _dashboard=False):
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
    with workspace_lock(), read_batch():
        if _dashboard and requirement:
            linked = _active_requirement(_clean(requirement, 200))
            req_val = linked["record_id"] or linked["name"]
        else:
            req_val = _resolve_optional_requirement(requirement, parse_requirements(assets=False)) if requirement else "—"
        if not _dashboard and "https://" in source:
            # A single meeting can yield several actions. Only an exact replay is safe to reuse.
            for path in [ITEMS] + archives("open-items"):
                for old in _parse_items(path):
                    if (old["source"], old["kind"], old["requirement"], old["title"].casefold()) == (
                            source, kind, req_val, title.casefold()):
                        return {"id": old["id"], "status": old["status"], "requirement": req_val, "existing": True}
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
        req_val = _resolve_optional_requirement(requirement, parse_requirements(assets=False)) if requirement else ""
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
        if "https://" in source:
            for m, start, end in _blocks(md, DECISION_HEAD):
                fields, _ = _fields(md[start:end])
                if fields.get("Source") == source and m[2].strip().casefold() == title.casefold():
                    key = fields.get("ID") or f"{src}::{m[1]} · {m[2].strip()}"
                    stored = ([fields["Points"]] if fields.get("Points") else
                              re.findall(r"^  - (.*)$", md[start:end], re.M))
                    if stored == cleaned_points:
                        return {"id": f"{src}::{m[1]} · {m[2].strip()}", "record_id": fields.get("ID", ""),
                                "status": fields.get("Status"), "file": os.path.relpath(path, ROOT),
                                "existing": True}
                    raise ValueError(f"Review conflicting evidence against {key} before updating.")
        if src != "memory" and base_status == "In design":
            raise ValueError("Record the decision first, then verify and apply it to the prototype.")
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
        checks = None
        if status and base_status == "In design" and status != cur_status:
            if impact or req_val:
                raise ValueError("Save the revised decision before verifying its prototype.")
            checks = _check_design_status(src, short_key, cur_block, reqs)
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
        if checks:
            from wb_feedback import _record_settlement
            _record_settlement(checks)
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


def write_today(payload, *, locked=False):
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
    if any(not isinstance(entry, str) for entry in top_items):
        raise ValueError("top_items must be a list of strings.")
    # Keep distinct commitments even when their wording is similar.
    cleaned_top = list(dict.fromkeys(line for entry in top_items if (line := _clean(entry, 600))))
    extra = payload.get("fourth_reason")
    if len(cleaned_top) > 4:
        raise ValueError("Today supports at most four separate priorities.")
    reason = ""
    if len(cleaned_top) == 4:
        reason = _clean(extra, 400) if isinstance(extra, str) else ""
        if not reason or payload.get("fourth_due") != generated[:10]:
            raise ValueError("A fourth independent priority needs fourth_reason and fourth_due matching the brief date.")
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

    with (nullcontext() if locked else workspace_lock()):
        closed_ids = {it["id"]: it["status"] for it in parse_items() if not it["open"] and not it["proposed"]}
        for top_line in cleaned_top + [reason]:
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
        if reason:
            out.extend(["", "## Why today", "", f"{generated[:10]} · {reason}"])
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
