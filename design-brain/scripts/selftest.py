#!/usr/bin/env python3
"""Check the workspace and dashboard workflow in an isolated temporary folder."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager, redirect_stdout
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
from time import monotonic
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parent


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


@contextmanager
def step(name):
    try:
        yield
    except Exception as error:
        raise RuntimeError(f"{name}: {error}") from error
    print(f"PASS {name}", flush=True)


def run_script(root, script, *args, input_text=None):
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args, "--root", str(root)],
        cwd=root, capture_output=True, encoding="utf-8", input=input_text, timeout=10,
    )
    detail = result.stderr.strip() or result.stdout.strip()
    check(result.returncode == 0, f"{script} exited with status {result.returncode}. {detail}")
    return result.stdout.strip()


def record(data, collection, record_id):
    matches = [row for row in data[collection] if row["id"] == record_id]
    check(len(matches) == 1, f"Expected one entry for {record_id!r} in {collection}, found {len(matches)}.")
    return matches[0]


def check_links(data, requirement_id, item_id, decision_id):
    requirement = record(data, "requirements", requirement_id)
    check(item_id in requirement["open_items"], "The open item is missing from its requirement card.")
    check(decision_id in requirement["decisions"], "The decision is missing from its requirement card.")
    return requirement


def dashboard_data(root):
    run_script(root, "build-dashboard.py")
    page = (root / "dashboard.html").read_text(encoding="utf-8")
    assignment = re.search(r"^[ \t]*(?:let|const|var)\s+DATA\s*=\s*", page, re.M)
    check(assignment is not None, "No DATA assignment found in dashboard.html.")
    data, _ = json.JSONDecoder().raw_decode(page[assignment.end():])
    check(isinstance(data, dict), "No workspace data was embedded in dashboard.html.")
    return data


def run_checks(root):
    # These modules read the workspace path when imported.
    import archive
    import board
    import workbench
    import workspace

    title = "排队时间报告"
    renamed_title = "排队时长分析"
    task_title = "核对筛选条件"
    note = "默认显示过去七天的数据。"
    decision_title = "保留队列筛选"
    today = date.today().isoformat()

    with step("Check before setup"):
        check("is not set up as a Design Brain workspace" in run_script(root, "workspace.py", "check"),
              "workspace.py check did not report an empty folder as not set up.")

    with step("Initialize workspace"):
        run_script(root, "workspace.py", "init")
        state = json.loads(run_script(root, "workspace.py", "status"))
        check(state["state"] == "workspace" and state["has_profile"], "Workspace marker or profile is missing.")
        check(Path(workbench.ROOT) == root, "Workbench is outside the temporary workspace.")

    with step("Check initialized workspace"):
        check_text = run_script(root, "workspace.py", "check")
        check(check_text.startswith(f"Design Brain workspace: {root}"), "workspace.py check did not find the workspace.")
        if workspace.IS_CODEX:
            manifest = json.loads(Path(workspace.CODEX_MANIFEST).read_text(encoding="utf-8"))
            marker = json.loads((root / workspace.MARKER).read_text(encoding="utf-8"))
            check(marker["plugin_version"] == manifest["version"], "Workspace version does not match the Codex manifest.")
            check((root / "AGENTS.md").is_file(), "Codex workspace guidance is missing.")
            check("dashboard-server.py" in check_text and ".claude/launch.json" not in check_text,
                  "Codex check did not point to the system browser dashboard.")
            run_script(root, "workspace.py", "launch")
            check(not (root / ".claude").exists(), "Codex wrote Claude preview settings.")
        else:
            hook = subprocess.run(
                [sys.executable, str(SCRIPTS.parent / "hooks/session_start.py")],
                input=json.dumps({"cwd": str(root)}), cwd=root, capture_output=True, encoding="utf-8", timeout=10,
                env={k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"},
            )
            check(hook.returncode == 0, f"The session-start hook exited with status {hook.returncode}. {hook.stderr.strip()}")
            hook_text = json.loads(hook.stdout)["hookSpecificOutput"]["additionalContext"]
            check(hook_text == check_text, "workspace.py check and the session-start hook print different notes.")

    with step("Create requirement"):
        relative_path = run_script(
            root, "workbench.py", "new", "--name", title, "--product", "Analytics",
            "--quarter", "2027-Q1", "--slug", "queue-time-report", "--column", "Not started",
        )
        status_file = (root / relative_path).resolve()
        check(status_file.is_relative_to(root), "Requirement file is outside the temporary workspace.")
        status = status_file.read_text(encoding="utf-8")
        id_match = re.search(r"^- ID: (req-\d{4}-\d{2,})$", status, re.M)
        check(id_match is not None, "The requirement has no permanent ID in status.md.")
        requirement_id = id_match.group(1)
        requirement = record(board.build_data(), "requirements", requirement_id)
        check(requirement["name"] == title, "The original Chinese requirement title did not round-trip.")
        check(requirement["column"] == "Not started", "The requirement did not start in Not started.")

    with step("Move requirement to another column"):
        workbench.move(requirement_id, "Waiting")
        requirement = record(board.build_data(), "requirements", requirement_id)
        check(requirement["column"] == "Waiting", "The card did not move to Waiting.")
        check(any("Column: Not started → Waiting" in line for line in requirement["updates"]),
              "The move was not recorded in Updates.")

    with step("Create requirement without a roadmap or quarter"):
        (root / "records/roadmap-snapshot.md").unlink(missing_ok=True)
        relative_path = run_script(
            root, "workbench.py", "new", "--name", "Filter history", "--product", "Reporting",
        )
        expected = Path("workspaces/Reporting/filter-history/status.md")
        check(Path(relative_path) == expected and (root / expected).is_file(),
              "The new requirement was not saved directly under its product line.")
        data = board.build_data()
        check(any(row["name"] == "Filter history" and row["record_id"] for row in data["requirements"]),
              "The requirement without a quarter did not appear on the board with an ID.")
        check(not data["backlog"], "The board has a backlog without a roadmap.")

    with step("Link item and decision"):
        item_id = workbench.create("reply", task_title, requirement_id, note)
        # Decisions are written as Markdown; the dashboard has no decision creation action.
        decision_id = f"memory::{today} · {decision_title}"
        with (root / "memory/decisions.md").open("a", encoding="utf-8") as decisions:
            decisions.write(f"\n## {today} · {decision_title}\n"
                            f"- Requirement: {requirement_id}\n"
                            "- Status: Not in design yet\n")
        check_links(board.build_data(), requirement_id, item_id, decision_id)

    with step("Generate dashboard and read Chinese content"):
        data = dashboard_data(root)
        check(data["language"] == "en", "An unset workspace language did not default to English.")
        requirement = check_links(data, requirement_id, item_id, decision_id)
        item = record(data, "items", item_id)
        check(requirement["name"] == title and item["title"] == task_title and item["note"] == note,
              "The generated dashboard did not preserve the Chinese titles and note.")
        check(requirement["stages"] == [False, False, False, False, False, False],
              f"Unexpected initial stages: {requirement['stages']}")
        check(requirement["pending_feedback"] == 0 and requirement["overdue_waits"] == 0,
              "Unexpected initial feedback or overdue wait counts.")
        check(data["field_issues"] == [], "Valid records triggered a field-name warning.")
        profile = root / "personal/profile.md"
        text = profile.read_text(encoding="utf-8")
        profile.write_text(text.replace("meeting prep): —", "meeting prep): 简体中文"), encoding="utf-8")
        check(dashboard_data(root)["language"] == "zh", "The dashboard did not use the profile's Chinese language.")
        page = (root / "dashboard.html").read_text(encoding="utf-8")
        check("const facts = [" in page and "/*__COPY__*/" not in page,
              "The dashboard did not embed the bilingual copy.")

    with step("Record connector checks"):
        check(board.build_data()["connectors"] == {}, "A fresh workspace had connector check results.")
        saved = json.loads(run_script(root, "workspace.py", "connectors", "--set", "zoom=unavailable",
                                      "--set", "technical-library=ok"))["connectors"]
        check(saved["zoom"]["status"] == "unavailable" and saved["technical-library"]["status"] == "ok",
              "The connector command did not record both checks.")
        check(saved["zoom"]["checked_at"].endswith("Z") and saved["zoom"]["checked_at"] == saved["technical-library"]["checked_at"],
              "Checks did not share a UTC timestamp.")
        run_script(root, "workspace.py", "connectors", "--set", "zoom=ok")
        checks = dashboard_data(root)["connectors"]
        check(checks["zoom"]["status"] == "ok" and checks["technical-library"] == saved["technical-library"]
              and "figma" not in checks, "A partial check overwrote another connector or marked an unchecked connector.")
        path = root / workbench.CONNECTOR_FILE
        path.write_text("{", encoding="utf-8")
        check(board.build_data()["connectors"] == {}, "A damaged connector file prevented reading the dashboard.")

    with step("Read the brief generation date and coverage"):
        path = root / "memory/today.md"
        check(board.parse_today() is None, "A fresh workspace already has a morning brief.")
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        path.write_text(f"# Today · Earlier brief\n> Generated {yesterday} 09:00 · looking back\n\n"
                        "## Top items\n\nKeep these notes.\n\n## Coverage\n\n"
                        "- Checked: 日程、3 场会\n- Not covered: 1 场会没有纪要\n", encoding="utf-8")
        brief = dashboard_data(root)["today"]
        check(brief["generated"] == f"{yesterday} 09:00" and brief["mtime"][:10] != yesterday,
              "The brief used the file's modification time instead of its generation date.")
        check(brief["coverage"] == {"Checked": "日程、3 场会", "Not covered": "1 场会没有纪要"}
              and brief["body"] == "## Top items\n\nKeep these notes.", "Coverage was lost or repeated in the brief body.")
        path.write_text("# Today\n\n## Top items\n\n> A note with no generation date.\n", encoding="utf-8")
        legacy = board.parse_today()
        check(not legacy["generated"] and not legacy["coverage"] and "> A note" in legacy["body"],
              "An older brief with no metadata or coverage lost its content.")

    with step("Archive closed item"):
        workbench.apply("item", item_id, "done")
        item = record(board.build_data(), "items", item_id)
        check(item["status"] == "Done" and item["closed_on"], "The item did not close with an end date.")
        # Run the real archive logic with a later date instead of waiting for the aging period.
        later = date.fromisoformat(item["closed_on"]) + timedelta(days=7)
        with redirect_stdout(StringIO()):
            moved = archive.run(today=later)
        check(moved == 1, f"Expected one closed item to be moved to the archive, found {moved}.")
        data = board.build_data()
        item = record(data, "items", item_id)
        requirement = record(data, "requirements", requirement_id)
        check(item["archived"] and item_id in requirement["closed_items"],
              "The archived item is missing from the requirement's history.")

    with step("Restore archived item"):
        workbench.apply("item", item_id, "reopen")
        data = board.build_data()
        item = record(data, "items", item_id)
        check(item["status"] == "Open" and not item["archived"] and item["note"] == note,
              "The restored item did not return to the active file with its original note.")
        check_links(data, requirement_id, item_id, decision_id)

    with step("Dismissal evidence survives archiving and is consumed on approval"):
        ledger = root / "memory/dismissals.md"
        preferences = root / "memory/preferences.md"
        brief = root / "memory/today.md"
        reason = "Just casual chat"
        base = date.today() - timedelta(days=6)
        findings = [f"R-{number}" for number in range(901, 906)]
        with open(workbench.ITEMS, "a", encoding="utf-8") as stream:
            for item in findings:
                stream.write(f"\n## {item} · FYI about the roadmap\n- Status: To confirm\n"
                             "- Source: [Channel discussion](https://example.com/chat/example)\n"
                             "- Note: Internal context stays on the item.\n")

        with patch.object(workbench, "_now", return_value=(base.isoformat(), "")):
            for item in findings[:2]:
                workbench.apply("item", item, "discard", reason=reason)
            workbench.apply("item", findings[3], "discard")
        with redirect_stdout(StringIO()):
            check(archive.run(today=base + timedelta(days=4)) == 3, "The initial dismissals did not archive.")
        check(not workbench.dismissal_suggestions(), "Two explicit reasons and an unstated reason met the threshold.")
        try:
            workbench.apply("item", findings[2], "discard", reason="Unsupported")
            raise RuntimeError("An invalid reason was accepted.")
        except ValueError:
            check(record(board.build_data(), "items", findings[2])["proposed"], "The invalid discard changed the item.")
        with patch.object(workbench, "_now", return_value=(today, "")):
            workbench.apply("item", findings[2], "discard", reason=reason)
        groups = json.loads(run_script(root, "workbench.py", "dismissals"))
        ids = [f"{item}/1" for item in findings[:3]]
        check(len(groups) == 1 and groups[0]["reason"] == reason, "The matching archived reason was lost.")
        check([row["id"] for row in groups[0]["records"]] == ids, "Evidence IDs did not match the discarded items.")
        log = ledger.read_text(encoding="utf-8")
        check("No reason given · Chat" in log and "https://" not in log and "Internal context" not in log,
              "The optional reason, source type, or summary was stored incorrectly.")

        proposal = "Leave similar roadmap FYIs out of future briefs?"
        brief.write_text(f"# Today\n> Generated {today} 09:00\n\n## Top items\n\nToday text.\n\n"
                         f"## Preference suggestions\n\n- {' '.join(ids)} · {proposal}\n", encoding="utf-8")
        built = dashboard_data(root)["today"]
        check(built["preference_suggestions"] == [proposal] and proposal not in built["body"],
              "The morning brief proposal did not render as a separate section.")
        workbench.apply("item", findings[4], "discard", reason=reason)
        rule = "Leave out roadmap FYIs without an action for me."
        for _ in range(2):
            run_script(root, "workbench.py", "dismissals", "--accept", *ids, "--preference", rule)
        check(preferences.read_text(encoding="utf-8").count(rule) == 1, "A retry saved a duplicate preference.")
        states = {row["id"]: row["state"] for row in workbench.DISMISSAL_ROW.finditer(ledger.read_text(encoding="utf-8"))}
        check(states == {f"{item}/1": "Processed" if item in findings[:3] else "Pending" for item in findings},
              "Approval did not process exactly the selected dismissals.")
        check(not board.parse_today()["preference_suggestions"] and not workbench.dismissal_suggestions(),
              "An approved suggestion remained visible or was eligible for another brief.")

    with step("Rename requirement and keep links"):
        heading, _, rest = status_file.read_text(encoding="utf-8").partition("\n")
        check(heading == f"# {title}", "The original heading is missing from status.md.")
        status_file.write_text(f"# {renamed_title}\n{rest}", encoding="utf-8")
        data = dashboard_data(root)
        requirement = check_links(data, requirement_id, item_id, decision_id)
        check(requirement["name"] == renamed_title, "The card did not pick up the new title with the same ID.")

    with step("List design files"):
        folder = status_file.parent
        (folder / "prototype-lofi").mkdir()
        for name in ("prototype-lofi/index.html", "discovery.md", "walkthrough.html", "handoff-spec.md", "show-me-filters.html", "notes.txt", ".draft.md"):
            (folder / name).write_text("# Draft\n", encoding="utf-8")
        files = record(board.build_data(), "requirements", requirement_id)["files"]
        check([(f["label"] or f["path"].rsplit("/", 1)[1], f["type"]) for f in files]
              == [("Discovery", "md"), ("Lo-fi prototype", "html"), ("Walkthrough", "html"), ("Handoff spec", "md"), ("show-me-filters.html", "html")],
              f"Unexpected design files: {files}")
        rel = files[0]["path"]
        check(Path(workbench.workspace_file_path(rel)) == (folder / "discovery.md").resolve(),
              "A design file inside workspaces/ could not be read.")
        for bad in ("../personal/profile.md", f"{rel}/../../../../personal/profile.md", str(root / "personal/profile.md"),
                    rel.rsplit("/", 1)[0] + "/.draft.md", rel.rsplit("/", 1)[0], ""):
            try:
                workbench.workspace_file_path(bad)
            except ValueError:
                continue
            raise RuntimeError(f"A path outside the readable design files was accepted: {bad!r}")

    with step("Add and remove design links"):
        figma = "https://www.figma.com/design/AbC123/Queue-wait-flows?node-id=1-2"
        saved = workbench.add_link(requirement_id, figma)
        check(saved == {"kind": "Figma", "title": "Queue wait flows", "url": figma}, f"Unexpected Figma link: {saved}")
        run_script(root, "workbench.py", "link", "--requirement", requirement_id,
                   "--url", "https://docs.example.com/prd", "--title", "排队时长 PRD", "--kind", "PRD")
        try:
            workbench.add_link(requirement_id, figma)
            raise RuntimeError("The same link was added twice.")
        except ValueError:
            pass
        status = status_file.read_text(encoding="utf-8")
        check(status.index("## Current situation") < status.index("## Assets") < status.index("## Updates"),
              "## Assets is not between Current situation and Updates.")
        data = board.build_data()
        check([(l["kind"], l["title"]) for l in record(data, "requirements", requirement_id)["links"]]
              == [("Figma", "Queue wait flows"), ("PRD", "排队时长 PRD")], "The links did not round-trip.")
        check(data["field_issues"] == [], "The Assets section triggered a field-name warning.")
        workbench.remove_link(requirement_id, figma)
        run_script(root, "workbench.py", "link", "--requirement", requirement_id,
                   "--url", "https://docs.example.com/prd", "--remove")
        check("## Assets" not in status_file.read_text(encoding="utf-8"), "The empty Assets section was left behind.")

    with step("Sync review feedback and record its outcome on the requirement"):
        asset = "https://www.figma.com/design/Design123/branch/Branch456/Queue-wait-flows?node-id=1-2"
        source = "https://www.figma.com/file/Branch456#4567"
        workbench.add_link(requirement_id, asset)
        context = json.loads(run_script(root, "workbench.py", "feedback", "--requirement", requirement_id))
        check(context["figma_assets"][0]["file_key"] == "Branch456", "The attached branch key was not selected.")
        figma = {"source_type": "Figma comment", "source": source, "thread_id": "4567", "summary": "Clarify queue filtering."}
        rows = [figma,
                {"source_type": "Meeting", "source": "https://example.com/summary", "summary": "Default to the queue view?"},
                {"source_type": "Chat", "source": "https://example.com/message", "summary": "Make filters more visible."},
                {"source_type": "AI review", "source": "review-lofi.md#round-2", "summary": "Check the confirmation message."},
                {"source_type": "Prototype pin", "source": "prototype-lofi/index.html#pin-1", "summary": "[Empty state] Add quick setup CTA."}]
        decision_file = folder / "decisions.md"
        decision_file.write_text(f"# Decisions: {renamed_title}\n\n## {today} · Preserve queue totals\n"
                                 "- Status: Not in design yet\n", encoding="utf-8")
        before = decision_file.read_text(encoding="utf-8")
        imported = json.loads(run_script(root, "workbench.py", "feedback", "--requirement", requirement_id,
                                         "--import", input_text=json.dumps(rows)))
        check(imported == {"added": ["FB-001", "FB-002", "FB-003", "FB-004", "FB-005"], "duplicates": 0}, "Feedback was not imported.")
        check(decision_file.read_text(encoding="utf-8") == before, "Unconfirmed feedback was added to decisions.md.")
        try:
            workbench.import_feedback(requirement_id, [{"source_type": "Prototype pin", "source": "../secret.md#1", "summary": "Bad pin"}])
            raise RuntimeError("Invalid prototype pin source was accepted.")
        except ValueError:
            pass
        try:
            workbench.import_feedback(requirement_id, [{**figma, "source": "https://www.figma.com/file/Unlinked#1"}])
            raise RuntimeError("Feedback from an unattached Figma file was accepted.")
        except ValueError:
            pass
        for outcome in ("Changed", "Won't change"):
            try:
                workbench.resolve_feedback(requirement_id, "FB-001", outcome)
                raise RuntimeError(f"{outcome} allowed an empty detail.")
            except ValueError:
                pass
        reason = "The queue filter already describes the scope."
        run_script(root, "workbench.py", "feedback", "--requirement", requirement_id, "--resolve", "FB-001",
                   "--outcome", "Won't change", "--detail", reason)
        workbench.resolve_feedback(requirement_id, "FB-002", "To discuss")
        workbench.resolve_feedback(requirement_id, "FB-003", "Changed", "Lo-fi v2")
        workbench.resolve_feedback(requirement_id, "FB-003", "Changed", "Lo-fi v2")
        sync = workbench.import_feedback(requirement_id, [{**figma, "summary": "Same thread with revised wording."}])
        check(sync == {"added": [], "duplicates": 1}, "A repeated Figma thread was added again.")
        data = dashboard_data(root)
        requirement = record(data, "requirements", requirement_id)
        check(requirement["stages"] == [True, False, False, True, False, False],
              f"Unexpected stages after adding discovery + lofi: {requirement['stages']}")
        check(requirement["pending_feedback"] == 3,
              f"Expected 3 pending feedback items (To confirm x2 + To discuss), got {requirement['pending_feedback']}")
        check([(row["outcome"], row["detail"]) for row in requirement["feedback"]]
              == [("Won't change", reason), ("To discuss", ""), ("Changed", "Lo-fi v2"), ("To confirm", ""), ("To confirm", "")],
              "The outcomes and required details did not round-trip.")
        after = decision_file.read_text(encoding="utf-8")
        check(after.startswith(before.rstrip()) and f"- Source: {source}" in after and after.count("· Changed · Lo-fi v2") == 1,
              "The decision file lost content, the source, or an idempotent outcome.")
        check(not data["field_issues"] and "review-feedback.md" not in [p["path"].split("/")[-1] for p in requirement["files"]],
              "The feedback records appeared as artifacts or had unrecognized fields.")
        check_links(data, requirement_id, item_id, decision_id)

    with step("Inspect and batch-complete pending changes (Apply Delta)"):
        pending = json.loads(run_script(root, "workbench.py", "pending-changes", "--requirement", requirement_id))
        check({d["title"] for d in pending["decisions"]} == {decision_title, "Preserve queue totals"},
              f"Unexpected pending decisions: {pending['decisions']}")
        check([fb["id"] for fb in pending["feedback"]] == ["FB-002", "FB-004", "FB-005"],
              f"Unexpected pending feedback: {pending['feedback']}")
        try:
            workbench.apply_pending_changes(requirement_id, feedback_ids=["FB-004"])
            raise RuntimeError("apply_pending_changes allowed feedback without a version.")
        except ValueError:
            pass
        applied = json.loads(run_script(
            root, "workbench.py", "pending-changes", "--requirement", requirement_id,
            "--apply-decisions", decision_id, f"{today} · Preserve queue totals",
            "--apply-feedback", "FB-002", "FB-004", "FB-005", "--version", "Lo-fi v3",
        ))
        check(len(applied["decisions_updated"]) == 2 and applied["feedback_updated"] == ["FB-002", "FB-004", "FB-005"],
              f"Batch Apply Delta did not update all confirmed items: {applied}")
        after_pending = json.loads(run_script(root, "workbench.py", "pending-changes", "--requirement", requirement_id))
        check(after_pending["decisions"] == [] and after_pending["feedback"] == [],
              f"Pending changes remained after Apply Delta: {after_pending}")
        data = dashboard_data(root)
        check(data["field_issues"] == [], "Apply Delta updates caused field warnings.")
        req = record(data, "requirements", requirement_id)
        check(req["open_decisions"] == [], "Requirement still shows open decisions after Apply Delta.")
        fb_map = {row["id"]: (row["outcome"], row["detail"]) for row in req["feedback"]}
        check(fb_map["FB-002"] == ("Changed", "Lo-fi v3") and fb_map["FB-004"] == ("Changed", "Lo-fi v3"),
              f"Feedback outcomes did not update after Apply Delta: {fb_map}")

    with step("Renamed roadmap card stays off the not-started list"):
        row_name = "Agent idle reasons"
        owner = board.build_data()["owner"] or "Designer"
        (root / "records/roadmap-snapshot.md").write_text(
            "# Roadmap snapshot\n\n- Source: [Roadmap](https://example.com/roadmap)\n- Quarter: 2027-Q1\n\n"
            "| Name | Section | Month of Delivery | Owner | Designer | Design needed | Design Status |\n"
            "|---|---|---|---|---|---|---|\n"
            f"| {row_name} | Analytics | Feb | PM | {owner} | Yes | |\n", encoding="utf-8")
        check([b["name"] for b in board.build_data()["backlog"]] == [row_name],
              "The roadmap row is not on the not-started list.")
        started = root / "workspaces" / workbench.start(row_name, "Analytics", "2027-Q1", "agent-idle") / "status.md"
        heading, _, rest = started.read_text(encoding="utf-8").partition("\n")
        started.write_text(f"# 空闲原因看板\n{rest}", encoding="utf-8")
        check(not board.build_data()["backlog"], "After renaming its card, the roadmap row is offered for Start again.")

    with step("Bundle multi-file prototype into a single self-contained HTML"):
        proto_dir = folder / "prototype-hifi"
        (proto_dir / "zoomkit").mkdir(parents=True, exist_ok=True)
        (proto_dir / "assets").mkdir(parents=True, exist_ok=True)
        (proto_dir / "zoomkit/tokens.css").write_text(":root { --z: #0b5cff; }\n", encoding="utf-8")
        (proto_dir / "zoomkit/theme.css").write_text(
            '@import "./tokens.css";\n'
            '@font-face { font-family: "DemoFont"; src: url("../assets/demo.woff2") format("woff2"); }\n'
            '.icon { background: url("../assets/dot.svg"); color: var(--z); }\n',
            encoding="utf-8",
        )
        (proto_dir / "assets/demo.woff2").write_bytes(b"wOF2MOCKFONT")
        (proto_dir / "assets/dot.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><circle cx="4" cy="4" r="4"/></svg>', encoding="utf-8")
        (proto_dir / "assets/logo.png").write_bytes(b"\x89PNG\r\n\x1a\nMOCKPNG")
        (proto_dir / "zoomkit/helper.js").write_text('export const label = "ZoomKit ready";\n', encoding="utf-8")
        (proto_dir / "zoomkit/app.js").write_text('import { label } from "./helper.js";\ndocument.body.dataset.ready = label;\n', encoding="utf-8")
        (proto_dir / "classic.js").write_text('window.__classic = "</script>ok";\n', encoding="utf-8")
        (proto_dir / "index.html").write_text(
            '<!doctype html><html><head>'
            '<link rel="stylesheet" href="./zoomkit/theme.css">'
            '<link rel="icon" href="./assets/dot.svg">'
            '</head><body>'
            '<div data-proto-controls>Studio bar</div>'
            '<img src="./assets/logo.png"><img src="../../status.md">'
            '<script src="./classic.js"></script>'
            '<script type="module" src="./zoomkit/app.js"></script>'
            '</body></html>',
            encoding="utf-8",
        )
        summary = json.loads(run_script(
            root, "bundle-html.py", "--input", str(proto_dir / "index.html"), "--strip-controls",
        ))
        out_html = Path(summary["output"])
        check(out_html == folder / "prototype-hifi-share.html" and out_html.is_file(),
              f"Unexpected bundle output path: {summary}")
        bundled = out_html.read_text(encoding="utf-8")
        check("--z: #0b5cff" in bundled and "data:font/woff2;base64," in bundled and "data:image/svg+xml;base64," in bundled,
              "Bundler missed CSS @import, font, or SVG data URI.")
        check("data:image/png;base64," in bundled and "data:text/javascript;base64," in bundled,
              "Bundler missed PNG image or ES module import data URI.")
        check("<\\/script>ok" in bundled and "[data-proto-controls]{display:none!important;}" in bundled,
              "Bundler did not escape </script> or inject strip-controls CSS.")
        check(any("Blocked path outside prototype folder" in m for m in summary["missing"]),
              f"Bundler did not block path traversal: {summary['missing']}")
        check(any(f["label"] == "Shareable HTML" for f in record(board.build_data(), "requirements", requirement_id)["files"]),
              "Dashboard did not recognize prototype-hifi-share.html as Shareable HTML.")

    with step("Detect sibling active requirements and product UX patterns cleanly"):
        sib_path = run_script(
            root, "workbench.py", "new", "--name", "Queue filter preset bar", "--product", "Analytics",
            "--quarter", "2027-Q1", "--slug", "queue-filter-preset", "--column", "In progress",
        )
        closed_path = run_script(
            root, "workbench.py", "new", "--name", "Old analytics cleanup", "--product", "Analytics",
            "--quarter", "2027-Q1", "--slug", "old-analytics-cleanup", "--column", "Not started",
        )
        closed_id = re.search(r"^- ID: (req-\d{4}-\d{2,})$", (root / closed_path).read_text(encoding="utf-8"), re.M).group(1)
        workbench.move(closed_id, "Closed")
        ux_patterns = root / "product-packs/analytics/ux-patterns.md"
        ux_patterns.parent.mkdir(parents=True, exist_ok=True)
        ux_patterns.write_text("# UX patterns: Analytics\n\n## Filtering, tables & forms\n- **2026-12-07 · Filter bar:** Sticky top filter row.\n", encoding="utf-8")
        sibs = json.loads(run_script(root, "workbench.py", "siblings", "--requirement", requirement_id))
        sib_names = {s["name"] for s in sibs["siblings"]}
        check("Queue filter preset bar" in sib_names and "空闲原因看板" in sib_names,
              f"Missing active sibling requirements in Analytics: {sibs}")
        check("Old analytics cleanup" not in sib_names and renamed_title not in sib_names,
              f"Closed or self requirement leaked into siblings: {sibs}")
        check(board.build_data()["field_issues"] == [], "ux-patterns.md or sibling cards caused field warnings.")

    with step("Aggregate recurring review feedback into personal/design-taste.md (threshold 3)"):
        sib_id = re.search(r"^- ID: (req-\d{4}-\d{2,})$", (root / sib_path).read_text(encoding="utf-8"), re.M).group(1)
        # Existing requirement already has 1 empty-state pin ("Empty state"); add 1 more (still < 3)
        workbench.import_feedback(sib_id, [
            {"source_type": "Meeting", "source": "https://example.com/m-empty-2", "summary": "Add loading and empty state copy."},
        ])
        groups_before = json.loads(run_script(root, "workbench.py", "design-taste"))
        check(not any(g["theme"] == "Empty & edge states" for g in groups_before),
              f"Theme triggered before 3 signals: {groups_before}")
        # Add 3rd empty/edge-state signal
        workbench.import_feedback(sib_id, [
            {"source_type": "Chat", "source": "https://example.com/c-empty-3", "summary": "Handle no permission error state clearly."},
        ])
        groups = json.loads(run_script(root, "workbench.py", "design-taste"))
        empty_group = next((g for g in groups if g["theme"] == "Empty & edge states"), None)
        check(empty_group is not None and empty_group["count"] == 3,
              f"Expected Empty & edge states theme with 3 signals: {groups}")
        eids = [row["id"] for row in empty_group["records"]]
        taste_rule = "Always include concrete empty, loading, and no-permission states on draft 1."
        for _ in range(2):
            run_script(root, "workbench.py", "design-taste", "--accept", *eids, "--rule", taste_rule)
        taste_text = (root / "personal/design-taste.md").read_text(encoding="utf-8")
        check(taste_text.count(taste_rule) == 1, "Retrying design-taste --accept saved a duplicate rule.")
        groups_after = json.loads(run_script(root, "workbench.py", "design-taste"))
        check(not any(g["theme"] == "Empty & edge states" for g in groups_after),
              f"Consumed theme still appeared in suggestions: {groups_after}")
        check(board.build_data()["field_issues"] == [], "personal/design-taste.md caused field warnings.")

    with step("Run workspace doctor and export clean offline handover zip"):
        doc = json.loads(run_script(root, "workspace.py", "doctor", "--json"))
        check(doc["ok"] and {c["name"] for c in doc["checks"]} >= {"python", "workspace", "records", "connectors", "zoomkit", "dashboard_port"},
              f"Unexpected doctor report: {doc}")
        doc_text = run_script(root, "workspace.py", "doctor")
        check("Design Brain doctor" in doc_text and "[OK  ] python:" in doc_text, f"Unexpected human doctor output: {doc_text}")
        exported = json.loads(run_script(root, "workbench.py", "export", "--requirement", requirement_id))
        zip_path = Path(exported["output"])
        check(zip_path.is_file() and zip_path.suffix == ".zip", f"Export zip missing: {exported}")
        import zipfile
        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
        slug = folder.name
        check(f"{slug}/HANDOVER-README.md" in names and f"{slug}/status.md" in names
              and f"{slug}/discovery.md" in names and f"{slug}/walkthrough.html" in names
              and f"{slug}/handoff-spec.md" in names and f"{slug}/prototype-hifi-share.html" in names,
              f"Missing expected files in handover zip: {sorted(names)}")
        check(not any(n.endswith("/.draft.md") or "personal/" in n or "memory/" in n or "records/" in n for n in names),
              f"Sensitive or hidden file leaked into handover zip: {sorted(names)}")
        check(board.build_data()["field_issues"] == [], "Export step caused field warnings.")

    with step("Verify schema CLI and workspace lint enforcement"):
        import lint as ws_lint
        schema_json = json.loads(subprocess.run(
            [sys.executable, str(SCRIPTS / "schema.py"), "--json"],
            capture_output=True, encoding="utf-8", check=True, timeout=10,
        ).stdout)
        check(schema_json["columns"] == workbench.COLUMNS, "schema.py columns drifted from workbench.py.")
        # Valid workspace passes lint cleanly
        dashboard_data(root)
        check(ws_lint.lint_workspace(root) == [], f"Valid workspace failed lint: {ws_lint.lint_workspace(root)}")
        # Negative checks: invalid R- status, bad output filename, leaked PII & API key
        bad_item_file = root / "memory/open-items.md"
        orig_items = bad_item_file.read_text(encoding="utf-8")
        try:
            bad_item_file.write_text(
                orig_items + f"\n## R-999 · Bad status test\n- Type: To do\n- Status: Replied\n- Note: leak customer@corp.com {'sk_' + 'live_1234567890ab'}\n",
                encoding="utf-8",
            )
            bad_out = root / "outputs/Bad Name.md"
            bad_out.write_text("No H1 title\n", encoding="utf-8")
            errs = ws_lint.lint_workspace(root, check_dashboard=False)
            check(any("invalid status 'Replied' for R-999" in e for e in errs), f"Missed invalid R- status: {errs}")
            check(any("customer PII" in e for e in errs), f"Missed PII leak: {errs}")
            check(any("live secret key" in e for e in errs), f"Missed secret leak: {errs}")
            check(any("invalid outputs/ filename" in e for e in errs), f"Missed bad output filename: {errs}")
        finally:
            bad_item_file.write_text(orig_items, encoding="utf-8")
            (root / "outputs/Bad Name.md").unlink(missing_ok=True)
        check(ws_lint.lint_workspace(root) == [], "Workspace did not return to clean lint state.")

    with step("Enforce recurring-failure lints and archived/read-only invariants"):
        import lint as ws_lint
        # 1. Verify read-only CLI commands do not modify status.md mtime
        before_mtime = status_file.stat().st_mtime_ns
        run_script(root, "workbench.py", "siblings", "--requirement", requirement_id)
        run_script(root, "workbench.py", "pending-changes", "--requirement", requirement_id)
        check(status_file.stat().st_mtime_ns == before_mtime, "Read-only workbench CLI modified status.md.")
        # 2. Verify folderless archived requirement in records/archive/ parses cleanly without breaking board
        arch_req = root / "records/archive/2026-01-requirements.md"
        arch_req.write_text("## Legacy Archived Req\n- Column: Closed\n- Update: 2026-01-10 · archive · Ended\n", encoding="utf-8")
        try:
            bdata = board.build_data()
            check(any(r["name"] == "Legacy Archived Req" and not r["folder"] for r in bdata["requirements"]),
                  "Archived folderless requirement did not parse.")
            check(ws_lint.lint_workspace(root) == [], f"Archived requirement broke workspace lint: {ws_lint.lint_workspace(root)}")
        finally:
            arch_req.unlink(missing_ok=True)
        # 3. Verify L6i (>80w Current situation), L6j (owner in team.md Others), L6k (processed supplement missing dashboard note), L6l (stale closed item in today.md)
        orig_status = status_file.read_text(encoding="utf-8")
        orig_team = (root / "personal/team.md").read_text(encoding="utf-8")
        orig_items = (root / "memory/open-items.md").read_text(encoding="utf-8")
        orig_today = (root / "memory/today.md").read_text(encoding="utf-8") if (root / "memory/today.md").is_file() else None
        try:
            long_sit = " ".join(["word"] * 85)
            status_file.write_text(re.sub(r"(## Current situation\n\n).*?(\n\n## )", rf"\1{long_sit}\2", orig_status, flags=re.S), encoding="utf-8")
            owner_nm = board.owner()
            (root / "personal/team.md").write_text(orig_team + f"\n## Others who come up\n- {owner_nm} · Designer\n", encoding="utf-8")
            (root / "memory/open-items.md").write_text(
                orig_items + "\n## W-888 · Test processed supplement\n- Type: Waiting\n- Status: Replied\n"
                "- Supplement: 2026-12-06 · dashboard · Confirmed (processed)\n- Update: 2026-12-07 · meeting · Updated\n",
                encoding="utf-8",
            )
            (root / "memory/today.md").write_text(
                f"# Today\n> Generated {today} 09:00\n\n## Top items\n\n1. Still waiting on W-888.\n",
                encoding="utf-8",
            )
            errs = ws_lint.lint_workspace(root, check_dashboard=False)
            check(any("L6i" in e for e in errs), f"Missed L6i (>80w Current situation): {errs}")
            check(any("L6j" in e for e in errs), f"Missed L6j (owner in team.md Others): {errs}")
            check(any("L6k" in e for e in errs), f"Missed L6k (missing dashboard note Update): {errs}")
            check(any("L6l" in e for e in errs), f"Missed L6l (stale closed item in today.md): {errs}")
        finally:
            status_file.write_text(orig_status, encoding="utf-8")
            (root / "personal/team.md").write_text(orig_team, encoding="utf-8")
            (root / "memory/open-items.md").write_text(orig_items, encoding="utf-8")
            if orig_today is None:
                (root / "memory/today.md").unlink(missing_ok=True)
            else:
                (root / "memory/today.md").write_text(orig_today, encoding="utf-8")
        check(ws_lint.lint_workspace(root) == [], "Workspace did not return clean after L6i-L6l checks.")
        # 4. L6m: ux-flow.md IDs. A flow without IDs stays clean; misspelled IDs are reported.
        flow = status_file.parent / "ux-flow.md"
        flow.write_text("# Flow\n\nJobs are described in prose only.\n", encoding="utf-8")
        check(ws_lint.lint_workspace(root, check_dashboard=False) == [], "A ux-flow.md without IDs failed lint.")
        flow.write_text("## Jobs\n- J1 (Must) Admin sets auto replies. Threat `J1.threat`: fires internally.\n"
                        "## States\n`state:empty` `state:emty` and J1-threat, J2.threat\n", encoding="utf-8")
        errs = [e for e in ws_lint.lint_workspace(root, check_dashboard=False) if "L6m" in e]
        for needle in ("state:emty", "'J1-threat'", "J2.threat refers"):
            check(any(needle in e for e in errs), f"L6m missed {needle}: {errs}")
        check(len(errs) == 3, f"L6m reported unexpected problems: {errs}")
        flow.unlink()


def check_studio(root):
    """Prototype Review Studio: db-meta validation, idempotent inject, clean strip, runtime syntax."""
    import shutil
    import studio

    def run_studio(*args):
        return subprocess.run([sys.executable, str(SCRIPTS / "studio.py"), *args],
                              cwd=root, capture_output=True, encoding="utf-8", timeout=10)

    meta = {
        "version": 1,
        "jobs": [{"id": "J1", "priority": "Must", "story": "As an admin, I want auto replies.",
                  "criteria": ["Creates a rule in 2 clicks"], "threat": "Rule fires for colleagues"}],
        "states": ["state:normal", "state:empty"],
        "scenarios": [{"id": "main", "label": "Normal flow"},
                      {"id": "J1.threat", "label": "Threat", "state": "state:empty"}],
    }
    folder = root / "studio-check" / "prototype-lofi"
    folder.mkdir(parents=True)
    page = folder / "index.html"
    original = ("<!doctype html><html><body><main id=\"product-canvas\">x</main>\n"
                f'<script type="application/json" id="db-meta">{json.dumps(meta)}</script>\n</body></html>\n')
    with step("Studio inject is idempotent and strip restores the page"):
        page.write_text(original, encoding="utf-8")
        for _ in range(2):
            res = run_studio("inject", str(page))
            check(res.returncode == 0, f"inject failed: {res.stderr}")
        html = page.read_text(encoding="utf-8")
        check(html.count(studio.START) == 1 and html.count(studio.END) == 1, "Re-running inject stacked a second runtime block.")
        check('"file": "prototype-lofi/index.html"' in html, "Pin source path was not derived from the prototype folder.")
        check(studio.default_source(Path("index.html")) == "index.html"
              and studio.default_source(folder / "index.html") == "prototype-lofi/index.html",
              "Pin source path derivation changed.")
        check(html.index(studio.END) < html.lower().rindex("</body>"), "Runtime block was not placed before </body>.")
        # Same rule as ZoomKit check.mjs: a line with a hard-coded colour fails unless it says zk-allow-color.
        block = html[html.index(studio.START):html.index(studio.END)]
        colour = re.compile(r"#[0-9a-fA-F]{3,8}\b(?![\w-])|\brgba?\(|\bhsla?\(")
        flagged = [ln[:80] for ln in block.split("\n")
                   if colour.search(ln) and not re.match(r"\s*<!--", ln) and not re.search(r'href="#|url\(#', ln)
                   and "zk-allow-color" not in ln]
        check(not flagged, f"Injected runtime would fail ZoomKit's colour check: {flagged[:3]}")
        check(run_studio("strip", str(page)).returncode == 0, "strip failed.")
        check(page.read_text(encoding="utf-8") == original, "strip did not restore the original page byte-for-byte.")
    with step("Bundle --strip-controls removes the injected runtime"):
        check(run_studio("inject", str(page)).returncode == 0, "re-inject before bundling failed.")
        for flag, name in (("--strip-controls", "stripped.html"), (None, "full.html")):
            args = [sys.executable, str(SCRIPTS / "bundle-html.py"), "--input", str(page), "--output", str(folder / name)]
            res = subprocess.run(args + ([flag] if flag else []), cwd=root, capture_output=True, encoding="utf-8", timeout=10)
            check(res.returncode == 0, f"bundle-html.py failed: {res.stderr}")
        stripped = (folder / "stripped.html").read_text(encoding="utf-8")
        full = (folder / "full.html").read_text(encoding="utf-8")
        check(studio.START not in stripped and "db-studio-runtime" not in stripped, "Stripped bundle still carries the runtime.")
        check("data-bundle-strip>(function" in stripped and 'id="db-meta"' in stripped, "Stripped bundle lost the stub or db-meta.")
        check("db-studio-runtime" in full and "data-bundle-strip" not in full, "Unstripped bundle changed the runtime.")
        page.write_text(original, encoding="utf-8")
    with step("Studio rejects malformed db-meta"):
        bad = json.loads(json.dumps(meta))
        bad["jobs"][0]["id"] = "j1"
        bad["states"].append("state:emty")
        bad["scenarios"].append({"id": "J9.threat", "label": "Ghost"})
        page.write_text(original.replace(json.dumps(meta), json.dumps(bad)), encoding="utf-8")
        res = run_studio("inject", str(page))
        check(res.returncode == 2, f"Malformed db-meta was accepted: {res.stdout}")
        for needle in ("'j1'", "state:emty", "J9.threat"):
            check(needle in res.stderr, f"Validation did not report {needle}: {res.stderr}")
        check(studio.START not in page.read_text(encoding="utf-8"), "A failed inject still wrote the runtime.")
        page.write_text("<html><body>no meta</body></html>", encoding="utf-8")
        check(run_studio("inject", str(page)).returncode == 2, "A page without db-meta was accepted.")
    with step("Studio wireframes decision bar injects"):
        wf = root / "studio-check" / "wireframes.html"
        wf_meta = {"version": 1, "options": [{"id": "A", "label": "Option A", "parts": ["Entry point"]},
                                             {"id": "B", "label": "Option B"}]}
        wf.write_text(f'<html><body><script type="application/json" id="db-meta">{json.dumps(wf_meta)}</script></body></html>',
                      encoding="utf-8")
        res = run_studio("inject", str(wf))
        check(res.returncode == 0, f"wireframes inject failed: {res.stderr}")
        check('"kind": "wireframes"' in wf.read_text(encoding="utf-8"), "wireframes.html was not injected as wireframes.")
        check(studio.validate_meta({"version": 1, "options": [{"id": "A", "label": "Only one"}]}, "wireframes"),
              "A single wireframe option was accepted.")
    node = shutil.which("node")
    if node:
        with step("Studio runtime JavaScript parses"):
            res = subprocess.run([node, "--check", str(SCRIPTS / "runtime" / "studio.js")], capture_output=True, encoding="utf-8")
            check(res.returncode == 0, f"node --check failed: {res.stderr}")
            js = (SCRIPTS / "runtime" / "studio.js").read_text(encoding="utf-8")
            check("audit: audit" in js and "same-as-default" in js, "Runtime lost DesignBrainStudio.audit().")
    shutil.rmtree(root / "studio-check")



def check_proto_verify(root):
    """proto-verify.py static layer: runtime freshness, ux-flow coverage, Lo-fi -> Hi-fi parity."""
    import shutil
    import studio

    req = root / "verify-check"
    (req / "prototype-lofi").mkdir(parents=True)
    (req / "prototype-hifi").mkdir()
    lofi, hifi, flow = req / "prototype-lofi/index.html", req / "prototype-hifi/index.html", req / "ux-flow.md"
    meta = {
        "version": 1,
        "jobs": [{"id": "J1", "priority": "Must", "story": "Admin sets auto replies.", "threat": "Fires for colleagues"},
                 {"id": "J2", "priority": "Should", "story": "Admin edits rules in bulk."}],
        "states": ["state:normal", "state:empty", "state:error"],
        "scenarios": [{"id": "main", "label": "Main"}, {"id": "J1.threat", "label": "Threat"}],
    }

    def page(m, path):
        html = f'<html><body><main id="product-canvas">x</main><script type="application/json" id="db-meta">{json.dumps(m)}</script></body></html>\n'
        path.write_text(studio.inject(html, {"kind": "prototype", "file": studio.default_source(path)}), encoding="utf-8")

    def verify(path, *extra):
        res = subprocess.run([sys.executable, str(SCRIPTS / "proto-verify.py"), "--input", str(path), "--json", *extra],
                             capture_output=True, encoding="utf-8", timeout=20)
        check(res.returncode in (0, 1), f"proto-verify crashed: {res.stderr}")
        out = json.loads(res.stdout)
        return res.returncode, [f"{f['level']}:{f['check']}:{f['message']}" for f in out["findings"]]

    flow.write_text("## Jobs\n- **J1 (Must)** auto replies. Threat `J1.threat`.\n- **J2（Should）** bulk edit.\n"
                    "## States\n`state:empty`, `state:error`\n", encoding="utf-8")
    with step("proto-verify passes a prototype that covers ux-flow.md"):
        page(meta, lofi)
        code, found = verify(lofi)
        check(code == 0 and not found, f"Clean prototype did not pass: {found}")
    with step("proto-verify reports missing jobs, threats, and states"):
        gap = json.loads(json.dumps(meta))
        gap["jobs"] = [{"id": "J1", "priority": "Must", "story": "Admin sets auto replies."}]
        gap["states"] = ["state:normal", "state:empty"]
        gap["scenarios"] = [{"id": "main", "label": "Main"}]
        page(gap, lofi)
        code, found = verify(lofi)
        check(code == 1, f"Coverage gaps did not fail: {found}")
        for needle in ("J2 (Should) is in ux-flow.md", "J1.threat is in ux-flow.md", "state:error is in ux-flow.md"):
            check(any(needle in f for f in found), f"Coverage missed {needle!r}: {found}")
        page(meta, lofi)
    with step("proto-verify flags stale or missing review controls"):
        html = lofi.read_text(encoding="utf-8")
        lofi.write_text(html.replace("db-studio-bar", "db-studio-bar-old", 1), encoding="utf-8")
        code, found = verify(lofi)
        check(code == 0 and any(f.startswith("warning:runtime:") for f in found), f"Stale runtime not warned: {found}")
        lofi.write_text(studio.strip_block(html), encoding="utf-8")
        code, found = verify(lofi)
        check(code == 1 and any(f.startswith("error:runtime:") for f in found), f"Missing runtime not reported: {found}")
        page(meta, lofi)
    with step("proto-verify catches what Hi-fi lost from Lo-fi"):
        page(meta, hifi)
        code, found = verify(hifi)
        check(code == 0 and not found, f"Matching Hi-fi did not pass: {found}")
        lost = json.loads(json.dumps(meta))
        lost["states"].remove("state:error")
        lost["scenarios"] = [{"id": "main", "label": "Main"}]
        page(lost, hifi)
        code, found = verify(hifi)
        for needle in ("lost the scenario J1.threat", "lost the state state:error"):
            check(any(needle in f for f in found), f"Parity missed {needle!r}: {found}")
        check(code == 1, "Hi-fi parity loss did not fail.")
    with step("proto-verify treats a flow without IDs as a warning"):
        flow.write_text("# Flow\nProse only.\n", encoding="utf-8")
        code, found = verify(lofi)
        check(code == 0 and any("has no IDs" in f for f in found), f"ID-less flow handled wrongly: {found}")
    shutil.rmtree(req)


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    started = monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix="design-brain-selftest-") as directory:
            root = Path(directory).resolve()
            # Keep child processes, workspace locks, and generated files inside the temporary directory.
            os.environ.update({
                "DESIGN_BRAIN_WORKSPACE": str(root),
                "TMPDIR": str(root), "TEMP": str(root), "TMP": str(root),
                "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1",
            })
            tempfile.tempdir = str(root)
            sys.dont_write_bytecode = True
            run_checks(root)
            check_studio(root)
            check_proto_verify(root)
    except Exception as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    print(f"All self-checks passed in {monotonic() - started:.2f}s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
