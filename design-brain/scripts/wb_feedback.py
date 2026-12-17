"""Import feedback, apply changes and review design taste evidence."""
import hashlib
import json
import os
import re
from urllib.parse import urlsplit
from pathlib import Path
import behavior
import history
from schema import (
    DECISION_HEAD, FEEDBACK_FILE, FEEDBACK_HEAD, FEEDBACK_NEW, FEEDBACK_OUTCOMES, FEEDBACK_SOURCES,
    FEEDBACK_UNRESOLVED, IN_DESIGN, TASTE_RECEIPTS, TASTE_THRESHOLD,
)
from wb_index import (
    _clean_url, _feedback_path, _folder_requirement, design_files, link_kind, parse_decisions, parse_feedback,
    parse_requirements, resolve_requirement,
)
from wb_preferences import (
    DESIGN_TASTE_TEMPLATE, _consumed_receipts, _has_exact_receipt, _insert_under_heading,
)
from wb_records import (
    DECISIONS, DESIGN_TASTE, ROOT, _active, _blocks, _clean, _fields, _now, _read, _replace_block, _set_field, _updated_block,
    _write, _ws_file, workspace_folder_path, workspace_lock,
)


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
        block = re.sub(r"^- Preference evidence:.*(?:\n|$)", "", block, flags=re.M).rstrip("\n")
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
        if outcome == "Changed":
            row = parse_feedback(req, only={id_})[0]
            if row["outcome"] == outcome and row["detail"] == _clean(detail, 500):
                return
            if not _clean(detail, 500):
                raise ValueError("Enter the prototype version that includes the change.")
            checks = _verify_changes(req, {id_: _label_stages(detail)})
        _resolve_feedback_locked(req, id_, outcome, detail, via=via)
        if outcome == "Changed":
            _record_settlement(checks)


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


def _find_decision(req, decisions, ref):
    matches = [d for d in decisions if d["id"] == ref or f"{d['date']} · {d['title']}" == ref
               or (d["record_id"] and d["record_id"] == ref)]
    # Updates locate a block by source and heading, even when lookup used a stable ID.
    if len(matches) != 1 or sum(d["id"] == matches[0]["id"] for d in decisions) != 1:
        raise ValueError(f"Can't find a unique decision {ref!r} on requirement {req['id']}.")
    return matches[0]


PROTOTYPES = {"lofi": "Lo-fi", "hifi": "Hi-fi"}
LABEL = re.compile(r"(?<![a-z0-9])(?P<stage>lo|hi)[\s\-‑–]?fi\s*v\s*(?P<number>[0-9]+)(?![a-z0-9]|\.\d)", re.I)


def _label_stages(text):
    return {m["stage"].lower() + "fi" for m in LABEL.finditer(text)}


def _verify_changes(req, targets):
    """Preflight every record under the workspace lock before any outcome or version writes."""
    folder = Path(workspace_folder_path(req["folder"]))
    checks = behavior.evidence(folder, {})
    statuses = {}
    for ref, requested in targets.items():
        status = behavior.change_status(folder, checks, ref)
        statuses[ref] = status
        if not requested:
            # Only infer a custom label's stage if exactly one prototype exists.
            requested = {k for k, v in status.items() if v != "absent"}
            if len(requested) != 1:
                raise ValueError("Specify Lo-fi or Hi-fi for this change.")
        for stage in requested:
            if status.get(stage) != "verified":
                raise ValueError(f"{ref} · {PROTOTYPES[stage]} · {status[stage]}: "
                                 "Verify the linked change on the current prototype before closing it.")
    return folder, statuses


def _record_settlement(checks):
    # The outcome write itself changes decisions.md. Keep original hashes and observations intact.
    folder, statuses = checks
    if statuses:
        path = folder / behavior.RESULT_FILE
        receipt = json.loads(path.read_text(encoding="utf-8"))
        previous = receipt.get("settled", receipt)
        sources = dict(previous["sources"])
        inputs = dict(previous["inputs"])
        # Only the outcome records can change in this operation. Never refresh the flow,
        # Discovery, feedback intake, plan or prototype on a bookkeeping write.
        if (folder / "decisions.md").is_file():
            sources["decisions.md"] = behavior.file_id(folder / "decisions.md")
        if "shared" in inputs and os.path.isfile(DECISIONS):
            inputs["shared"] = behavior.file_id(Path(DECISIONS))
        receipt["settled"] = {"sources": sources, "inputs": inputs}
        _write(str(path), json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")


def _prototype_page(req, target):
    if target not in PROTOTYPES:
        raise ValueError("Choose lofi or hifi.")
    page = f"prototype-{target}/index.html"
    path = os.path.join(workspace_folder_path(req["folder"]), page)
    if not os.path.isfile(path) or os.path.islink(path) or os.path.islink(os.path.dirname(path)):
        raise ValueError(f"Can't find a local {page} on requirement {req['id']}. No other target selected.")
    return f"workspaces/{req['folder']}/{page}"


def _decision_labels(decision):
    for update in decision["updates"]:
        if ' · status set to "In design"' in update and update.count(" · ") >= 3:
            yield update.rsplit(" · ", 1)[-1]


def _saved_labels(req, decisions):
    """Use only recorded changes, never bare history numbers, notes or rejected feedback."""
    for decision in decisions:
        yield from _decision_labels(decision)
    for name in (FEEDBACK_FILE, "decisions.md"):
        md = _read(_feedback_path(req, name))
        for _, start, end in _blocks(md, FEEDBACK_HEAD):
            fields, extra = _fields(md[start:end])
            if fields.get("Outcome") == "Changed":
                yield fields.get("Detail", "")
            for update in extra["Update"]:
                parts = update.split(" · ", 3)
                if len(parts) == 4 and parts[2] == "Changed":
                    yield parts[3]
    if req["record_id"] and history.git_available():
        for entry in history.list_versions(ROOT, req["record_id"])["versions"]:
            yield entry["prototype_label"] or entry["summary"]


def _auto_versions(req, decisions, selected, feedback, targets):
    """Allocate under workspace_lock. An existing unlabeled page is the v1 baseline."""
    for stage in targets:
        _prototype_page(req, stage)
    prior = {}
    for decision in selected:
        if decision["status"] == IN_DESIGN:
            prior[decision["id"]] = next(reversed(list(_decision_labels(decision))), "")
    for item in feedback:
        if item["outcome"] == "Changed":
            prior[item["id"]] = item["detail"]

    # A retry must not relabel finished items, even in a batch with new ones.
    missing = {}
    for item in [*selected, *feedback]:
        key = item["id"]
        seen = _label_stages(prior.get(key, ""))
        if key in prior and not seen:
            continue  # A legacy custom label gives no authority to retag this record.
        remaining = set(targets) - seen
        if remaining:
            missing[key] = remaining
    if not missing:
        return {}, {}, {}

    high = dict.fromkeys(PROTOTYPES, 1)
    for text in _saved_labels(req, decisions):
        for match in LABEL.finditer(text):
            stage = match["stage"].lower() + "fi"
            high[stage] = max(high[stage], int(match["number"]))
    labels = {stage: f"{name} v{high[stage] + 1}" for stage, name in PROTOTYPES.items()
              if any(stage in stages for stages in missing.values())}
    details = {}
    for key, stages in missing.items():
        added = [label for stage, label in labels.items() if stage in stages]
        details[key] = " / ".join(([prior[key]] if key in prior else []) + added)
    return labels, details, missing


def pending_changes(requirement, *, only=None, target=None):
    """List open items, or inspect specific records including their existing outcomes."""
    with workspace_lock():
        requirements = parse_requirements(assets=False)
        req = _folder_requirement(requirement, requirements)
        records = _requirement_decisions(req, requirements)
        if only is None:
            selected = [d for d in records if d["open"]]
            feedback = [row for row in parse_feedback(req) if row["outcome"] in FEEDBACK_UNRESOLVED]
        else:
            refs = dict.fromkeys(only)
            feedback_ids = {ref for ref in refs if re.fullmatch(r"FB-\d+", ref)}
            selected = [_find_decision(req, records, ref) for ref in refs if ref not in feedback_ids]
            feedback = parse_feedback(req, only=feedback_ids) if feedback_ids else []
        decisions = [
            {
                "id": d["id"], "record_id": d["record_id"], "date": d["date"], "title": d["title"], "status": d["status"],
                "points": d["points"], "impact": d["impact"], "source": d["source"], "file": d["file"],
            }
            for d in selected
        ]
        result = {
            "requirement": req["id"],
            "name": req["name"],
            "folder": f"workspaces/{req['folder']}",
            "files": [f["path"] for f in design_files(req["folder"])],
            "links": req["links"],
            "decisions": decisions,
            "feedback": feedback,
        }
        if target is not None:
            result["target"] = _prototype_page(req, target)
        if only:
            folder = Path(workspace_folder_path(req["folder"]))
            checks = behavior.evidence(folder, {})
            result["verification"] = {ref: behavior.change_status(folder, checks, ref)
                                      for ref in [d["record_id"] or d["id"] for d in decisions] +
                                      [f["id"] for f in feedback]}
        return result


def apply_pending_changes(requirement, *, decision_ids=None, feedback_ids=None, version="", auto_version=None, stages=None,
                          via="apply-changes"):
    """Batch-mark designer-confirmed decisions as In design and feedback items as Changed."""
    decision_ids = list(decision_ids or [])
    feedback_ids = list(feedback_ids or [])
    version = _clean(version, 500)
    if not decision_ids and not feedback_ids:
        raise ValueError("Pass at least one decision ID (--apply-decisions) or feedback ID (--apply-feedback).")
    if auto_version and version:
        raise ValueError("Choose either --auto-version or --version.")
    if feedback_ids and not (version or auto_version):
        raise ValueError("Use --auto-version or --version when marking feedback as Changed.")
    today, _ = _now()
    decisions_updated = []
    feedback_updated = []
    with workspace_lock():
        requirements = parse_requirements(assets=False)
        req = _folder_requirement(requirement, requirements)
        req_decisions = _requirement_decisions(req, requirements)

        matches = [_find_decision(req, req_decisions, ref) for ref in decision_ids]
        resolved_decisions = {d["id"]: d for d in matches}.values()

        # Check the same identities again under the write lock before mutating any file.
        feedback = parse_feedback(req, only=set(feedback_ids)) if feedback_ids else []
        if auto_version:
            labels, details, missing = _auto_versions(req, req_decisions, resolved_decisions, feedback, auto_version)
            version = " / ".join(labels.values())
        else:
            requested = _label_stages(version)
            if stages and requested and requested != set(stages):
                raise ValueError("Prototype label and selected stages disagree.")
            requested = requested or set(stages or [])
            missing = {d["id"]: requested for d in resolved_decisions if d["status"] != IN_DESIGN}
            missing.update({r["id"]: requested for r in feedback
                            if (r["outcome"], r["detail"]) != ("Changed", version)})
        refs = {d["id"]: d["record_id"] or d["id"] for d in resolved_decisions}
        for decision in resolved_decisions:
            if decision["id"] in missing and decision["status"].split(" (")[0] not in ("Not in design yet", IN_DESIGN):
                raise ValueError("Confirm the decision before applying it.")
        if any(r["outcome"] == "Won't change" for r in feedback):
            raise ValueError("Reopen declined feedback before applying it.")
        checks = _verify_changes(req, {refs.get(k, k): v for k, v in missing.items()})

        for decision in resolved_decisions:
            if auto_version and decision["id"] not in details:
                continue
            if not auto_version and decision["status"] == IN_DESIGN:
                continue
            src, _, title = decision["id"].partition("::")
            path = DECISIONS if src == "memory" else _ws_file(src, "decisions.md")
            head = DECISION_HEAD
            match = (lambda m, t=title: f"{m.group(1)} · {m.group(2).strip()}" == t)
            if path == DECISIONS:
                _active(DECISIONS, "decisions", head, match)

            def edit_decision(block, ver=details[decision["id"]] if auto_version else version):
                block, old = _set_field(block, "Status", IN_DESIGN)
                suffix = f" · {ver}" if ver else ""
                was = f" (was: {old})" if old else ""
                block += f"\n- Update: {today} · {via} · status set to \"{IN_DESIGN}\"{was}{suffix}"
                return block

            _replace_block(path, head, match, edit_decision)
            decisions_updated.append(decision["id"])

        for fb_id in feedback_ids:
            if auto_version and fb_id not in details:
                continue
            label = details[fb_id] if auto_version else version
            if _resolve_feedback_locked(req, fb_id, "Changed", label, via=via):
                feedback_updated.append(fb_id)
        _record_settlement(checks)

    return {
        "requirement": req["id"],
        "decisions_updated": decisions_updated,
        "feedback_updated": feedback_updated,
        "verification": checks[1],
        "version": version,
        **({"prototype_labels": labels} if auto_version else {}),
    }


def _taste_evidence_id(req, fb_id):
    token = req["record_id"] or hashlib.sha1((req["folder"] or req["id"]).encode("utf-8")).hexdigest()[:8]
    return f"{token}/{fb_id}"


def record_evidence(requirement, feedback_id, evidence):
    """Attach an explained, final choice to existing feedback. This does not create a preference."""
    if not isinstance(evidence, dict) or evidence.get("kind") not in ("personal", "team", "exception"):
        raise ValueError("Classify the reason as personal, team or exception.")
    fields = {}
    for field in ("topic", "context", "choice", "reason", "event"):
        value = evidence.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > 200:
            raise ValueError(f"Expected a short, explicit {field}.")
        fields[field] = _clean(value, 200)
    with workspace_lock():
        req = _folder_requirement(requirement)
        row = next((r for r in parse_feedback(req) if r["id"] == feedback_id), None)
        if not row or row["outcome"] not in ("Changed", "Won't change"):
            raise ValueError("Only a designer-resolved outcome can be evidence.")
        fields.update(kind=evidence["kind"], outcome=row["outcome"], detail=row["detail"])
        path = _feedback_path(req, "decisions.md")
        md = _read(path)
        value = json.dumps(fields, sort_keys=True, ensure_ascii=False)
        new = _updated_block(md, FEEDBACK_HEAD, lambda m: m[1] == feedback_id,
                             lambda block: _set_field(block, "Preference evidence", value)[0])
        if new != md:
            _write(path, new)
        return {"id": feedback_id, "saved": new != md}


def _taste_groups(requirements, taste_md):
    consumed = _consumed_receipts(TASTE_RECEIPTS, taste_md)
    buckets = {}
    for req in requirements:
        if not req["folder"]:
            continue
        for fb in parse_feedback(req):
            try:
                ev = json.loads(fb.get("evidence", ""))
            except (TypeError, ValueError):
                continue
            if (not isinstance(ev, dict) or ev.get("kind") != "personal"
                    or fb["outcome"] not in ("Changed", "Won't change")
                    or (ev.get("outcome"), ev.get("detail")) != (fb["outcome"], fb["detail"])):
                continue
            if not all(isinstance(ev.get(k), str) and ev[k].strip()
                       for k in ("topic", "context", "choice", "reason", "event")):
                continue
            group = (ev["topic"].casefold(), ev["context"].casefold())
            eid = _taste_evidence_id(req, fb["id"])
            buckets.setdefault(group, []).append({
                "id": eid, "requirement": req["name"], "requirement_id": req["record_id"] or req["id"],
                "feedback_id": fb["id"], "outcome": fb["outcome"], "summary": fb["summary"],
                "source_type": fb["source_type"], "source": fb["source"], **ev,
            })
    groups = []
    for rows in buckets.values():
        # A contrary choice prevents proposing either direction, even after earlier approval.
        if len({r["choice"].casefold() for r in rows}) != 1:
            continue
        events, sources, evidence = set(), set(), []
        for row in sorted(rows, key=lambda r: r["id"] not in consumed):
            event = row["event"].casefold()
            source = row["source"] if row["source"].startswith("https://") else row["id"]
            duplicate = event in events or source in sources
            events.add(event)
            sources.add(source)
            if not duplicate and row["id"] not in consumed:
                evidence.append(row)
        if (len(evidence) < TASTE_THRESHOLD or len({r["requirement_id"] for r in evidence}) < 2
                or len({r["reason"].casefold() for r in evidence}) != 1):
            continue
        first = evidence[0]
        groups.append({"theme": first["topic"], "context": first["context"], "choice": first["choice"],
                       "reason": first["reason"], "count": len(evidence), "records": evidence})
    return groups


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
        if not any(selected <= {row["id"] for row in g["records"]} and
                   len({r["requirement_id"] for r in g["records"] if r["id"] in selected}) >= 2 for g in groups):
            raise ValueError(f"Choose at least {TASTE_THRESHOLD} unprocessed feedback signals from the same recurring theme.")
        today, _ = _now()
        marker = " ".join(sorted(selected))
        line = f"- **{today}**: {rule} <!-- feedback: {marker} -->"
        body = _insert_under_heading(taste_md, "Recurring review pitfalls", line, DESIGN_TASTE_TEMPLATE)
        os.makedirs(os.path.dirname(DESIGN_TASTE), exist_ok=True)
        _write(DESIGN_TASTE, body)
        return {"saved": True, "duplicate": False, "ids": sorted(selected), "path": "personal/design-taste.md"}
