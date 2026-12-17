"""Command entry point and stable Python exports for dashboard, hooks and workspace tools."""
import json
import os
import sys

if __name__ == "__main__" and "--root" in sys.argv[:-1]:
    os.environ["DESIGN_BRAIN_WORKSPACE"] = os.path.abspath(sys.argv[sys.argv.index("--root") + 1])

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from schema import (
    ARCHIVE_DAYS, CAPABILITIES, CAPABILITY_VALUES, CLOSED, COLUMNS, CONNECTORS, CONNECTOR_FILE,
    CONNECTOR_STATUSES, DATA_TOOLS, DECISION_HEAD, DISMISSAL_REASONS, DISMISSAL_ROW, DISMISSAL_THRESHOLD,
    FEEDBACK_OUTCOMES, FEEDBACK_UNRESOLVED, IN_PROGRESS, ITEM_HEAD, LINK_KINDS,
    LINK_STAGES, NOT_IN_DESIGN, OPEN, OPTIONAL_CONNECTORS, OVERTURNED, PREFERENCE_SECTIONS, PROPOSED,
    REQUIREMENT_ID,
)
from wb_feedback import (
    accept_taste_rule, apply_pending_changes, feedback_context, import_feedback, pending_changes,
    resolve_feedback, record_evidence, taste_suggestions,
)
from wb_index import (
    _folder_requirement, design_files, field_issues, link_kind, parse_decisions,
    parse_feedback, parse_items, parse_requirements, pending_notes, requirement_choices,
    resolve_requirement,
)
from wb_memory import (
    add_decision, add_item, apply, check_items, create, overturn_decision, resolve_pending_note,
    update_decision, update_item, write_today,
)
from wb_preferences import (
    accept_dismissal_preference, add_preference, dismissal_suggestions, parse_preferences,
    remove_preference, set_schedule_preference,
)
from wb_records import (
    ARCHIVE_DIRS, DECISIONS, ITEMS, PLUGIN, PROFILE, ROOT, SOURCES, WORKSPACE, _blocks, _cut_block,
    _fields, _last_date, _read, _section, _write, _ws_file, append_update, archives, connector_checks,
    save_connector_checks, workspace_file_path, workspace_folder_path, workspace_lock,
)
from wb_requirements import (
    add_link, backfill_requirement_ids, export_requirement, move, new_requirement, products, remove_link,
    set_quarter, sibling_requirements, slugify, start,
)
from wb_research import (
    effective_capabilities, parse_research, profile_capabilities, research_log, set_capability,
    source_context, upgrade_report,
)
from wb_roadmap import (
    _roadmap_row, board_row, change_item_source, item_sources, norm_name, parse_snapshot,
    roadmap_row_name, snapshot_read_at, write_snapshot,
)
from wb_sessions import (
    MATERIAL_MAX, PROFILE_SETTABLE, SESSIONS_FILE, active_requirement, link_session, materials,
    profile_settings, save_material, sessions, set_active, set_profile,
)


def _cli(argv):
    if argv[:1] == ["history"]:     # version history (Design Git); the commands are in scripts/history.py
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import history
        return history.main(argv[1:])
    import argparse
    ap = argparse.ArgumentParser(prog="workbench.py", description="Read and update Design Brain workspace records.")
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
    sched = sub.add_parser("set-quarter", help="update an existing card's quarter without moving its folder")
    sched.add_argument("--root", help="workspace folder (default: current directory)")
    sched.add_argument("--requirement", required=True, help="requirement ID or unique title")
    sched.add_argument("--quarter", required=True, help="quarter like 2027-Q1")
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
    feedback_action.add_argument("--evidence", metavar="FEEDBACK_ID", help="record explained final choice from JSON stdin")
    feedback.add_argument("--outcome", choices=FEEDBACK_OUTCOMES)
    feedback.add_argument("--detail", default="", help="prototype version, reason, or discussion note")
    pending = sub.add_parser("pending-changes", help="list or batch-complete pending decisions and feedback for a requirement")
    pending.add_argument("--root", help="workspace folder (default: current directory)")
    pending.add_argument("--requirement", required=True, help="the requirement's ID or exact title")
    pending.add_argument("--only", nargs="+", metavar="ID",
                         help="inspect named feedback or decisions, including settled records (read-only)")
    pending.add_argument("--target", choices=("lofi", "hifi"), help="locate the requested existing prototype (read-only)")
    pending.add_argument("--apply-decisions", nargs="+", default=[], metavar="DECISION_ID",
                         help="mark these confirmed decisions as In design")
    pending.add_argument("--apply-feedback", nargs="+", default=[], metavar="FEEDBACK_ID",
                         help="mark these confirmed feedback items as Changed (requires --auto-version or --version)")
    labels = pending.add_mutually_exclusive_group()
    labels.add_argument("--auto-version", nargs="+", choices=("lofi", "hifi"),
                        help="assign one prototype label per changed stage for this batch")
    labels.add_argument("--version", default="", help="use a designer-supplied prototype label (e.g. Lo-fi v2)")
    pending.add_argument("--stages", nargs="+", choices=("lofi", "hifi"), help="targets of a custom --version label")
    evidence = sub.add_parser("experience", help="read related decisions or explicitly append local evidence")
    evidence.add_argument("--root")
    evidence.add_argument("--requirement", required=True)
    mode = evidence.add_mutually_exclusive_group()
    mode.add_argument("--query", default="", help="search existing decisions by topic")
    mode.add_argument("--record", action="store_true", help="append one approved JSON annotation from stdin")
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
    context = sub.add_parser("context", help="read source access, optionally enter a requirement")
    context.add_argument("--root")
    context.add_argument("--requirement", default="")
    report = sub.add_parser("upgrade-report", help="read legacy access restrictions and pending input counts")
    report.add_argument("--root")
    cap = sub.add_parser("capability", help="set a capability default (workspace) or a requirement override")
    cap.add_argument("--root", help="workspace folder (default: current directory)")
    cap.add_argument("--scope", required=True, choices=("workspace", "requirement"))
    cap.add_argument("--requirement", default="")
    cap.add_argument("--name", required=True, choices=tuple(CAPABILITIES))
    cap.add_argument("--value", required=True, choices=CAPABILITY_VALUES)
    rl = sub.add_parser("research-log", help="append research results to research.md (JSON on stdin)")
    rl.add_argument("--root", help="workspace folder (default: current directory)")
    rl.add_argument("--requirement", required=True, help="the requirement's ID or exact title")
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
        if a.cmd == "upgrade-report":
            print(json.dumps(upgrade_report(), ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "context":
            req = _folder_requirement(a.requirement) if a.requirement else None
            result = source_context(req)
            if req:
                session = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
                set_active(session, req["id"])
                if req["record_id"]:
                    link_session(req["record_id"], session)
            print(json.dumps(result, ensure_ascii=False, indent=2))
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
        if a.cmd == "link-session":
            req = _folder_requirement(a.requirement)
            if not req["record_id"]:
                raise ValueError("This requirement has no ID yet, so a conversation can't be linked to it.")
            if not link_session(req["record_id"], a.session, unhide=True):
                print("No conversation id: run this inside a Claude Code conversation, or pass --session.", file=sys.stderr)
                return 1
            set_active(a.session or os.environ.get("CLAUDE_CODE_SESSION_ID", ""), req["record_id"])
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
        if a.cmd == "experience":
            import decision_evidence
            if a.record:
                result = decision_evidence.record(a.requirement, json.load(sys.stdin))
            else:
                import board
                result = decision_evidence.lookup(board.build_data()["requirements"], a.requirement, a.query)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "siblings":
            result = sibling_requirements(a.requirement or None, a.product or None)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "pending-changes":
            if a.stages and not a.version:
                raise ValueError("Use --stages with a custom --version label.")
            if (a.only or a.target) and (a.apply_decisions or a.apply_feedback or a.version or a.auto_version):
                raise ValueError("--only and --target are read-only. Do not combine them with apply or version flags.")
            if a.apply_decisions or a.apply_feedback:
                result = apply_pending_changes(
                    a.requirement, decision_ids=a.apply_decisions, feedback_ids=a.apply_feedback, version=a.version,
                    auto_version=a.auto_version, stages=a.stages,
                )
            else:
                if a.version or a.auto_version:
                    raise ValueError("Use --apply-decisions or --apply-feedback when passing a prototype version.")
                result = pending_changes(a.requirement, only=a.only, target=a.target)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if a.cmd == "feedback":
            if a.evidence:
                print(json.dumps(record_evidence(a.requirement, a.evidence, json.load(sys.stdin))))
            elif a.resolve:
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
        if a.cmd == "set-quarter":
            folder = set_quarter(a.requirement, a.quarter)
            print(f"workspaces/{folder}/status.md · {a.quarter}")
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
