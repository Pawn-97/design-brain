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
        for name in ("prototype-lofi/index.html", "discovery.md", "show-me-filters.html", "notes.txt", ".draft.md"):
            (folder / name).write_text("# Draft\n", encoding="utf-8")
        files = record(board.build_data(), "requirements", requirement_id)["files"]
        check([(f["label"] or f["path"].rsplit("/", 1)[1], f["type"]) for f in files]
              == [("Discovery", "md"), ("Lo-fi prototype", "html"), ("show-me-filters.html", "html")],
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
                {"source_type": "AI review", "source": "review-lofi.md#round-2", "summary": "Check the confirmation message."}]
        decision_file = folder / "decisions.md"
        decision_file.write_text(f"# Decisions: {renamed_title}\n\n## {today} · Preserve queue totals\n"
                                 "- Status: Not in design yet\n", encoding="utf-8")
        before = decision_file.read_text(encoding="utf-8")
        imported = json.loads(run_script(root, "workbench.py", "feedback", "--requirement", requirement_id,
                                         "--import", input_text=json.dumps(rows)))
        check(imported == {"added": ["FB-001", "FB-002", "FB-003", "FB-004"], "duplicates": 0}, "Feedback was not imported.")
        check(decision_file.read_text(encoding="utf-8") == before, "Unconfirmed feedback was added to decisions.md.")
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
        check([(row["outcome"], row["detail"]) for row in requirement["feedback"]]
              == [("Won't change", reason), ("To discuss", ""), ("Changed", "Lo-fi v2"), ("To confirm", "")],
              "The outcomes and required details did not round-trip.")
        after = decision_file.read_text(encoding="utf-8")
        check(after.startswith(before.rstrip()) and f"- Source: {source}" in after and after.count("· Changed · Lo-fi v2") == 1,
              "The decision file lost content, the source, or an idempotent outcome.")
        check(not data["field_issues"] and "review-feedback.md" not in [p["path"].split("/")[-1] for p in requirement["files"]],
              "The feedback records appeared as artifacts or had unrecognized fields.")
        check_links(data, requirement_id, item_id, decision_id)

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
    except Exception as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    print(f"All self-checks passed in {monotonic() - started:.2f}s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
