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


def seed_verified_fixture(req_id, *refs):
    """Synthetic receipts for record/numbering tests. Real Chrome coverage lives in design_checks_test."""
    import hashlib
    import behavior
    import workbench
    req = workbench._folder_requirement(req_id)
    folder = Path(workbench.WORKSPACE) / req["folder"]
    plan, rows = [], []
    for i, ref in enumerate(refs):
        link = {"feedback" if ref.startswith("FB-") else "decision": ref}
        case = {"id": f"check-{i}", "scenario": "test", "state": "normal", **link}
        plan.append(dict(case, steps=[{"id": "go", "click": True}, {"id": "result", "expect": "ok"}]))
        rows.append(dict(case, control="go", observations=[{"control": "result", "actual": "ok"}], ok=True))
    path = folder / behavior.CHECK_FILE
    path.write_text(json.dumps(plan), encoding="utf-8")
    if not (folder / "prototype-lofi/index.html").is_file():
        (folder / "prototype-lofi").mkdir(exist_ok=True)
        (folder / "prototype-lofi/index.html").write_text("Fixture", encoding="utf-8")
    stages = {s: dict(rendered=True, signature=behavior.signature(folder, s), cases=rows)
              for s in ("lofi", "hifi") if (folder / f"prototype-{s}/index.html").is_file()}
    result = dict(plan=hashlib.sha256(path.read_bytes()).hexdigest(), sources=behavior.source_ids(folder),
                  inputs=behavior.change_inputs(folder, plan), stages=stages)
    (folder / behavior.RESULT_FILE).write_text(json.dumps(result), encoding="utf-8")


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

    with step("Adding a quarter keeps one card, its folder, delivery month and design files"):
        card = next(row for row in data["requirements"] if row["name"] == "Filter history")
        check(not card["quarter"] and card["month"] == "—", "An undated card was scheduled.")
        check(requirement["quarter"] == "2027-Q1", "Existing quarter folders lost their quarter.")
        card_id = card["record_id"]
        file = root / expected
        flow = file.parent / "ux-flow.md"
        flow.write_text("# Existing flow\n", encoding="utf-8")
        args = ("set-quarter", "--requirement", card_id, "--quarter", "2027-Q2")
        run_script(root, "workbench.py", *args)
        updated = file.read_bytes()
        run_script(root, "workbench.py", *args)
        check(updated == file.read_bytes(), "Repeating a quarter changed the card.")
        for invalid in ("", "2027-Q5", "Q2", "2027-04"):
            try:
                workbench.set_quarter(card_id, invalid)
            except ValueError:
                continue
            raise RuntimeError(f"Accepted invalid quarter {invalid!r}")
        try:
            workbench.new_requirement("Filter history", "Reporting", "2027-Q2")
        except ValueError as exc:
            check("already has a card" in str(exc), str(exc))
        else:
            raise RuntimeError("A later quarter created a duplicate requirement.")
        refreshed = board.build_data()
        match = record(refreshed, "requirements", card_id)
        check(match["folder"] == card["folder"] and match["quarter"] == "2027-Q2"
              and match["month"] == "—" and match["due_days"] is None and match["timeline"][0]["text"].startswith("Quarter:") and match["timeline"][0]["admin"]
              and not refreshed["field_issues"], "Quarter lost, invalid, or changed the delivery date.")
        check(len([r for r in refreshed["requirements"] if r["name"] == card["name"]]) == 1
              and not (file.parent.parent / "2027-Q2").exists() and file.read_bytes() == updated
              and flow.read_text(encoding="utf-8") == "# Existing flow\n", "A quarter edit moved or changed work.")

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

    with step("A failed restore preserves the archive and active file"):
        main = Path(workbench.ITEMS)
        old = Path(workbench.archives("open-items")[0])
        before = [main.read_bytes(), old.read_bytes()]
        replace = os.replace
        for target in (main, old):
            def fail_one(src, dest):
                if Path(dest) == target:
                    raise OSError("simulated disk error")
                replace(src, dest)

            with patch("wb_records.os.replace", side_effect=fail_one):
                try:
                    workbench.apply("item", item_id, "reopen")
                except OSError:
                    pass
                else:
                    raise RuntimeError("Unexpected successful restore.")
            check(before == [main.read_bytes(), old.read_bytes()], "Restore lost or duplicated a record.")
            check(not list(root.rglob(".record-*")), "Failed write leaked a temporary file.")

    with step("Restore archived item"):
        workbench.apply("item", item_id, "reopen")
        data = board.build_data()
        item = record(data, "items", item_id)
        check(item["status"] == "Open" and not item["archived"] and item["note"] == note,
              "The restored item did not return to the active file with its original note.")
        check_links(data, requirement_id, item_id, decision_id)

    with step("Concurrent writers allocate distinct IDs and preserve both items"):
        def add(index):
            return json.loads(run_script(root, "workbench.py", "item", "add", "--kind", "reply",
                                         "--title", f"Concurrent {index}"))["id"]
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as pool:
            pair = list(pool.map(add, range(2)))
        data = board.build_data()
        check(len(set(pair)) == 2 and all(record(data, "items", key) for key in pair),
              "Concurrent additions collided.")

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

        with patch("wb_memory._now", return_value=(base.isoformat(), "")):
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
        with patch("wb_memory._now", return_value=(today, "")):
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
        for name in ("prototype-lofi/index.html", "discovery.md", "requirement-map.html", "walkthrough.html", "handoff-spec.md", "show-me-filters.html", "notes.txt", ".draft.md"):
            (folder / name).write_text("# Draft\n", encoding="utf-8")
        files = record(board.build_data(), "requirements", requirement_id)["files"]
        check([(f["label"] or f["path"].rsplit("/", 1)[1], f["type"]) for f in files]
              == [("Discovery", "md"), ("Requirement map", "html"), ("Lo-fi prototype", "html"), ("Walkthrough", "html"), ("Handoff spec", "md"), ("show-me-filters.html", "html")],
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
        check(saved == {"kind": "Figma", "title": "Queue wait flows", "url": figma, "stage": "input"}, f"Unexpected Figma link: {saved}")
        run_script(root, "workbench.py", "link", "--requirement", requirement_id,
                   "--url", "https://docs.example.com/prd", "--title", "排队时长 PRD", "--kind", "PRD", "--stage", "lofi")
        try:
            workbench.add_link(requirement_id, "https://example.com/x", stage="nowhere")
            raise RuntimeError("A link with an unknown stage was accepted.")
        except ValueError:
            pass
        try:
            workbench.add_link(requirement_id, figma)
            raise RuntimeError("The same link was added twice.")
        except ValueError:
            pass
        status = status_file.read_text(encoding="utf-8")
        check(status.index("## Current situation") < status.index("## Assets") < status.index("## Updates"),
              "## Assets is not between Current situation and Updates.")
        data = board.build_data()
        check([(l["kind"], l["title"], l["stage"]) for l in record(data, "requirements", requirement_id)["links"]]
              == [("Figma", "Queue wait flows", "input"), ("PRD", "排队时长 PRD", "lofi")], "The links did not round-trip.")
        check("排队时长 PRD](https://docs.example.com/prd) · Stage: lofi" in status_file.read_text(encoding="utf-8"),
              "The link stage was not written.")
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
                {"source_type": "Prototype pin", "summary": "[Empty state] Add quick setup CTA.",
                 "source": "prototype-lofi/index.html#pin-1:at.auto-button-add-quick-setup-cta-for-new-admins:x42.5:y18.2:sc.J1.threat:s.no-permission"}]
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
        seed_verified_fixture(requirement_id, "FB-003")
        workbench.resolve_feedback(requirement_id, "FB-003", "Changed", "Lo-fi v2")
        workbench.resolve_feedback(requirement_id, "FB-003", "Changed", "Lo-fi v2")
        sync = workbench.import_feedback(requirement_id, [{**figma, "summary": "Same thread with revised wording."}])
        check(sync == {"added": [], "duplicates": 1}, "A repeated Figma thread was added again.")
        data = dashboard_data(root)
        requirement = record(data, "requirements", requirement_id)
        check(requirement["stages"] == [True, False, False, True, False, False],
              f"Unexpected stages after adding discovery + lofi: {requirement['stages']}")
        check(requirement["pending_feedback"] == 3,
              f"Expected 3 pending feedback items (New x2 + To discuss), got {requirement['pending_feedback']}")
        check([(row["outcome"], row["detail"]) for row in requirement["feedback"]]
              == [("Won't change", reason), ("To discuss", ""), ("Changed", "Lo-fi v2"), ("New", ""), ("New", "")],
              "The outcomes and required details did not round-trip.")
        after = decision_file.read_text(encoding="utf-8")
        check(after.startswith(before.rstrip()) and f"- Source: {source}" in after and after.count("· Changed · Lo-fi v2") == 1,
              "The decision file lost content, the source, or an idempotent outcome.")
        check(not data["field_issues"] and "review-feedback.md" not in [p["path"].split("/")[-1] for p in requirement["files"]],
              "The feedback records appeared as artifacts or had unrecognized fields.")
        check_links(data, requirement_id, item_id, decision_id)

    with step("Inspect only named feedback and decisions without changing the design or outcomes"):
        intake = folder / "review-feedback.md"
        original = {p: p.read_bytes() for p in (intake, decision_file, folder / "prototype-lofi/index.html")}
        args = ("pending-changes", "--requirement", requirement_id, "--only")

        def refused_lookup(message, *options):
            try:
                run_script(root, "workbench.py", *args, *options)
            except RuntimeError as error:
                check(message in str(error), f"Unexpected scope error: {error}")
                return
            raise RuntimeError(f"Expected a scope error for {options}.")

        refused_lookup("prototype-hifi/index.html", "FB-004", "--target", "hifi")
        refused_lookup("FB-999", "FB-004", "FB-999")
        refused_lookup("read-only", "FB-004", "--apply-feedback", "FB-005", "--version", "Lo-fi v4")
        # Temporarily expose a second design without disturbing later legacy tests.
        hifi = folder / "prototype-hifi"
        hifi.mkdir()
        page = hifi / "index.html"
        page.write_text("Hi-fi", encoding="utf-8")
        named = json.loads(run_script(root, "workbench.py", *args, "FB-004", "--target", "hifi"))
        check(named["target"] == str(page.relative_to(root)) and page.read_text(encoding="utf-8") == "Hi-fi",
              "A Hi-fi lookup touched the page or selected another prototype.")
        check(not named["decisions"] and [(r["id"], r["outcome"]) for r in named["feedback"]] == [("FB-004", "New")],
              "Named inspection included unrelated pending items or inferred acceptance.")
        page.unlink()
        hifi.rmdir()
        mixed = json.loads(run_script(root, "workbench.py", *args, decision_id, "FB-001", "FB-002", "FB-003"))
        check([d["id"] for d in mixed["decisions"]] == [decision_id] and
              [r["outcome"] for r in mixed["feedback"]] == ["Won't change", "To discuss", "Changed"],
              "Named lookup lost a decision or confused intake with an existing outcome.")
        check(all(p.read_bytes() == content for p, content in original.items()), "Inspection modified the workspace.")
        for path in (intake, decision_file):
            path.write_bytes(original[path] + "\n## Feedback · FB-004 · Other proposal\n- Feedback key: other\n".encode())
            refused_lookup("Ambiguous feedback FB-004", "FB-004")
            check(len(workbench.pending_changes(requirement_id, only=["FB-003"])["feedback"]) == 1,
                  "An unrelated duplicate blocked a unique lookup.")
            path.write_bytes(original[path])

    with step("Inspect and batch-complete pending changes (Apply changes)"):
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
        seed_verified_fixture(requirement_id, *(d["id"] for d in pending["decisions"]), "FB-002", "FB-004", "FB-005")
        applied = json.loads(run_script(
            root, "workbench.py", "pending-changes", "--requirement", requirement_id,
            "--apply-decisions", decision_id, f"{today} · Preserve queue totals",
            "--apply-feedback", "FB-002", "FB-004", "FB-005", "--version", "Lo-fi v3",
        ))
        check(len(applied["decisions_updated"]) == 2 and applied["feedback_updated"] == ["FB-002", "FB-004", "FB-005"],
              f"Batch Apply changes did not update all confirmed items: {applied}")
        after_pending = json.loads(run_script(root, "workbench.py", "pending-changes", "--requirement", requirement_id))
        check(after_pending["decisions"] == [] and after_pending["feedback"] == [],
              f"Pending changes remained after Apply changes: {after_pending}")
        data = dashboard_data(root)
        check(data["field_issues"] == [], "Apply changes updates caused field warnings.")
        req = record(data, "requirements", requirement_id)
        check(req["open_decisions"] == [], "Requirement still shows open decisions after Apply changes.")
        fb_map = {row["id"]: (row["outcome"], row["detail"]) for row in req["feedback"]}
        check(fb_map["FB-002"] == ("Changed", "Lo-fi v3") and fb_map["FB-004"] == ("Changed", "Lo-fi v3"),
              f"Feedback outcomes did not update after Apply changes: {fb_map}")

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

    with step("Design taste uses resolved choices across requirements, deduplicates events and needs approval"):
        sib_id = re.search(r"^- ID: (req-\d{4}-\d{2,})$", (root / sib_path).read_text(encoding="utf-8"), re.M).group(1)
        taste = root / "personal/design-taste.md"
        prior = taste.read_bytes()
        cases = []
        def evidence(req_id, event, summary, outcome="Changed", kind="personal", choice="Keep confirmation"):
            source = f"https://example.com/{len(cases)}"
            fid = workbench.import_feedback(req_id, [{"source_type": "Meeting", "source": source,
                                                     "summary": summary}])["added"][0]
            if outcome == "Changed":
                seed_verified_fixture(req_id, fid)
            workbench.resolve_feedback(req_id, fid, outcome, "Lo-fi v2" if outcome == "Changed" else "Prevent loss")
            data = {"topic": "Confirmation", "context": "Permanent deletion", "reason": "Prevent loss",
                    "choice": choice, "event": event, "kind": kind}
            cases.append((req_id, fid, data))
            if outcome != "To discuss":
                run_script(root, "workbench.py", "feedback", "--requirement", req_id, "--evidence", fid,
                           input_text=json.dumps(data))
        evidence(sib_id, "meeting-1", "Keep confirmation")
        evidence(sib_id, "meeting-2", "Remove confirmation", "Won't change")
        evidence(sib_id, "meeting-3", "Allow undo", "To discuss")
        evidence(requirement_id, "meeting-1", "Keep the same confirmation")
        evidence(requirement_id, "meeting-4", "Team requires this", kind="team")
        evidence(requirement_id, "meeting-5", "Special case", kind="exception")
        check(not workbench.taste_suggestions(), "A duplicate, team rule, exception or unresolved comment counted.")
        evidence(sib_id, "meeting-6", "Keep warning")
        check(not workbench.taste_suggestions(), "One requirement produced a global preference.")
        evidence(requirement_id, "meeting-7", "Preserve confirmation")
        groups = json.loads(run_script(root, "workbench.py", "design-taste"))
        check(len(groups) == 1 and groups[0]["count"] == 4 and groups[0]["reason"] == "Prevent loss", str(groups))
        ids = [r["id"] for r in groups[0]["records"]]
        evidence(requirement_id, "meeting-8", "Remove confirmation", choice="Remove confirmation")
        check(not workbench.taste_suggestions(), "Conflicting evidence was ignored.")
        req_id, fid, data = cases[-1]
        workbench.record_evidence(req_id, fid, {**data, "kind": "exception"})
        check(taste.read_bytes() == prior, "Suggestions changed preferences without approval.")
        rule = "Keep confirmation for permanent deletion to prevent data loss."
        for _ in range(2):
            run_script(root, "workbench.py", "design-taste", "--accept", *ids, "--rule", rule)
        check(taste.read_text(encoding="utf-8").count(rule) == 1, "Duplicate preference.")
        check(not workbench.taste_suggestions(), "Consumed suggestions reappeared.")
        check(board.build_data()["field_issues"] == [], "Preference evidence failed schema validation.")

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


def check_drafts(root):
    import board
    import history
    import workbench
    with step("Three explorations appear in the gallery and only the chosen reference enters the card"):
        baseline = board.build_data()["requirements"]
        req = next(r for r in baseline if r["folder"] and r["record_id"])
        target = root / "workspaces" / req["folder"]
        before = history._files(str(root), str(target.relative_to(root)))
        for slug in ("entry", "filter", "confirm"):
            run_script(root, "draft.py", "save", "--name", slug, input_text=f"<p>{slug}</p>")
        check(history._files(str(root), str(target.relative_to(root))) == before, "Draft entered history.")
        data = dashboard_data(root)
        check(data["requirements"] == baseline, "Draft changed the board.")
        check({"filter", "confirm", "entry"} <= {d["name"] for d in data["explorations"]}, "Draft absent from gallery.")
        check("function previewExploration(" in (root / "dashboard.html").read_text(), "Missing gallery script.")
        for _ in range(2):
            run_script(root, "draft.py", "keep", "--name", "filter", "--requirement", req["record_id"])
        row = record(board.build_data(), "requirements", req["id"])
        previous = {f["path"] for f in req["files"]}
        chosen = {f["path"] for f in row["files"]} - previous
        check(chosen == {req["folder"].replace(os.sep, "/") + "/exploration-filter.html"}, "Wrong draft adopted.")
        check((target / "exploration-filter.html").read_text() == "<p>filter</p>", "Selected draft changed.")

        check({d["path"] for d in row["explorations"]} == {d["path"] for d in req.get("explorations", [])} | chosen,
              "Incorrect linked references.")
        check(chosen.isdisjoint(row["detail"]["other_files"]), "Reference shown twice.")
        check(row["stages"] == req["stages"], "Reference advanced a formal stage.")
        check(not json.loads(run_script(root, "draft.py", "list", "--query", "missing-draft")), "Bad search.")
        alias = "筛选 & filter"
        run_script(root, "draft.py", "rename", "--name", "filter", "--title", alias)
        entry = next(c for c in json.loads(run_script(root, "draft.py", "list", "--query", "筛选")) if c["name"] == "filter")
        check(entry["links"] == [req["id"]] and entry["title"] == alias, "Rename lost a link.")
        linked = json.loads(run_script(root, "draft.py", "list", "--requirement", req["id"]))
        check(any(c["name"] == c["title"] == "filter" for c in linked), "Draft rename changed the earlier snapshot.")
        run_script(root, "draft.py", "unlink", "--name", "filter", "--requirement", req["id"])
        check(not (target / "exploration-filter.html").exists() and (root / ".design-brain/drafts/filter.html").exists(),
              "Unlink did not preserve the original.")
        check(record(board.build_data(), "requirements", req["id"]).get("explorations") == req.get("explorations"),
              "Unlink disturbed existing references.")
        import draft
        try:
            workbench.new_requirement("Never created", "CX", exploration="missing-draft")
        except ValueError:
            pass
        else:
            raise AssertionError("Missing draft created an empty requirement.")
        check(not (root / "workspaces/CX/never-created").exists(), "Leftover requirement.")
        icon = "<svg><title>Filter icon</title></svg>"
        legacy = draft.change("save", "legacy-icon", text=icon)
        draft.change("rename", "legacy-icon", title="Panel")
        check(legacy.read_text() == "<title>Panel</title>" + icon, "Rename changed an SVG title.")
        from wb_records import _write
        def fail_status(path, text):
            if str(path).endswith("status.md"):
                raise OSError("write failed")
            _write(path, text)
        with patch("wb_requirements._write", side_effect=fail_status):
            try:
                workbench.new_requirement("Failed write", "CX", exploration="filter")
            except OSError:
                pass
            else:
                raise AssertionError("Expected a failed write.")
        check(not (root / "workspaces/CX/failed-write").exists(), "Leftover files on failed write.")
        if os.name != "nt":
            bad = draft.directory() / "outside.html"
            bad.symlink_to(root / "personal/profile.md")
            check(not any(d["name"] == "outside" for d in draft.catalog([])), "Gallery followed symlink.")
            try:
                draft.change("delete", "outside")
            except ValueError:
                pass
            else:
                raise AssertionError("Draft symlink accepted.")
            bad.unlink()


def check_history(root):
    """Version history (Design Git): autosave, formal versions, reading old files, the prompt hook, no migration."""
    import history
    import workbench

    if not history.git_available():
        print("SKIP Version history (git not found)")
        return
    marker = root / ".design-brain/workspace.json"
    format_before = json.loads(marker.read_text(encoding="utf-8")).get("format")
    root_ignore = root / ".gitignore"
    ignore_before = root_ignore.read_text(encoding="utf-8") if root_ignore.is_file() else None

    with step("Version history: autosave, formal versions, reading old files"):
        rel = workbench.new_requirement("History check", "Reporting", "", column="In progress")
        folder = root / "workspaces" / rel
        record_id = re.search(r"^- ID: (req-\d{4}-\d{2,})$", (folder / "status.md").read_text(encoding="utf-8"), re.M).group(1)
        (folder / "discovery.md").write_text("# Discovery\n", encoding="utf-8")
        (folder / "materials").mkdir()
        (folder / "materials/brief.pdf").write_bytes(b"%PDF-1.4")
        check(record_id in history.autosave(str(root)), "Autosave did not commit the changed folder.")
        check(history.autosave(str(root)) == [], "Autosave committed an unchanged folder.")
        check(history.snapshot(str(root), record_id, stage="research", trigger="milestone pause-1",
                               summary="Discovery done")["version"] == "v1", "No v1 after an autosave.")
        (folder / "ux-flow.md").write_text("# Flow\n", encoding="utf-8")
        history.snapshot(str(root), record_id, stage="lofi", trigger="milestone pause-2", summary="Lo-fi", session="sess-1234-abcd")
        (folder / "discovery.md").write_text("# Discovery v2\n", encoding="utf-8")
        history.snapshot(str(root), record_id, stage="flow", trigger="feedback FB-003",
                         summary="Apply changes: FB-003 (Lo-fi v2)", affects=["discovery.md"], session="bad id; rm -rf",
                         reentered="research")
        listed = history.list_versions(str(root), record_id)["versions"]
        check([v["version"] for v in listed] == ["v1", "v2", "v3"], f"Wrong versions: {[v['version'] for v in listed]}")
        check(listed[1]["session"] == "sess-1234-abcd" and listed[2]["session"] == "",
              "The version should keep a valid conversation id and drop an invalid one.")
        check(listed[2]["trigger"] == "feedback FB-003" and "Lo-fi v2" in listed[2]["summary"],
              "An Apply changes version lost its trigger or prototype label.")
        check(listed[2]["reentered"] == "research", "A revision lost the layer it re-entered.")
        check(history.snapshot(str(root), record_id, stage="flow", trigger="designer", summary="Again").get("result")
              == "no changes", "An unchanged folder got a new version.")
        for trigger in ("decision 2026-12-01", "revert v2", "milestone hifi"):
            (folder / "ux-flow.md").write_text(f"# Flow {trigger}\n", encoding="utf-8")
            history.snapshot(str(root), record_id, stage="flow", trigger=trigger, summary=trigger)
        for bad in ("Lo-fi v2", "feedback", "rm -rf /"):
            try:
                history.snapshot(str(root), record_id, stage="flow", trigger=bad, summary="bad")
            except history.HistoryError:
                continue
            raise RuntimeError(f"snapshot accepted trigger {bad!r}.")
        check(history.show(str(root), record_id, "v1", "discovery.md") == b"# Discovery\n", "show returned the wrong file.")
        check("Discovery v2" in history.diff(str(root), record_id, "v1", "current", "discovery.md"), "diff missed the change.")
        for bad in ("../status.md", "/etc/passwd", ".hidden", "materials/brief.pdf"):
            try:
                history.show(str(root), record_id, "v1", bad)
            except history.HistoryError:
                continue
            raise RuntimeError(f"show accepted {bad}.")
        names = history.files(str(root), record_id, "v1")
        check("discovery.md" in names and not any(n.startswith("materials/") for n in names), f"Wrong v1 files: {names}")

    with step("Version history through workbench.py, kept out of the designer's git"):
        out = json.loads(run_script(root, "workbench.py", "history", "list", "--requirement", record_id))
        check(len(out["versions"]) == 6, "workbench.py history list did not reach history.py.")
        ignore = (root / ".design-brain/.gitignore").read_text(encoding="utf-8").splitlines()
        check("history.git/" in ignore and "history.lock" in ignore, f"Wrong .design-brain/.gitignore: {ignore}")
        after = root_ignore.read_text(encoding="utf-8") if root_ignore.is_file() else None
        check(after == ignore_before, "The workspace's own .gitignore was changed.")
        check(json.loads(marker.read_text(encoding="utf-8")).get("format") == format_before,
              "Version history changed the workspace format (no migration is allowed).")

    with step("Prototype labels advance per stage independently from history tags and survive retries"):
        for stage in ("lofi", "hifi"):
            page = folder / f"prototype-{stage}" / "index.html"
            page.parent.mkdir()
            page.write_text(stage, encoding="utf-8")
        workbench.import_feedback(record_id, [
            {"source_type": "AI review", "source": "review-lofi.md#round-1", "summary": f"Change {n}"}
            for n in range(7)])
        workbench.resolve_feedback(record_id, "FB-001", "Won't change", "Do not use Hi-fi v80.")
        args = ("workbench.py", "pending-changes", "--requirement", record_id)
        batch = ("--apply-feedback", "FB-002", "FB-003", "--auto-version", "hifi")
        seed_verified_fixture(record_id, "FB-002", "FB-003", "FB-004")
        first = json.loads(run_script(root, *args, *batch))
        check(first["version"] == "Hi-fi v2" and len(first["feedback_updated"]) == 2,
              f"Batch mixed history tags, other requirements or rejected labels into Hi-fi: {first}")
        output = json.loads(run_script(root, "workbench.py", "history", "snapshot", "--requirement", record_id,
                                      "--stage", "hifi", "--trigger", "feedback FB-002", "--summary", "Two fixes",
                                      "--prototype-label", first["version"]))
        listed = history.list_versions(str(root), record_id)["versions"]
        check(output["version"] == "v7" and listed[-1]["prototype_label"] == "Hi-fi v2"
              and listed[2]["prototype_label"] == "", "Snapshot did not retain both labels independently.")
        path = folder / "decisions.md"
        before = path.read_bytes()
        again = json.loads(run_script(root, *args, *batch))
        check(not again["feedback_updated"] and not again["prototype_labels"] and path.read_bytes() == before,
              "A retry consumed a label or rewrote records.")
        workbench.resolve_feedback(record_id, "FB-004", "Changed", "Hi-fi v8")
        workbench.resolve_feedback(record_id, "FB-004", "To discuss")
        seed_verified_fixture(record_id, "FB-003", "FB-005", "FB-006", "FB-007")
        both = workbench.apply_pending_changes(record_id, feedback_ids=["FB-005"], auto_version=["hifi", "lofi"])
        check(both["version"] == "Lo-fi v3 / Hi-fi v9",
              f"Lost legacy Lo-fi summary or earlier Hi-fi update: {both}")
        extra = workbench.apply_pending_changes(record_id, feedback_ids=["FB-003", "FB-006"], auto_version=["lofi"])
        rows = {r["id"]: r["detail"] for r in workbench.feedback_context(record_id)["feedback"]}
        check(extra["version"] == "Lo-fi v4" and rows["FB-003"] == "Hi-fi v2 / Lo-fi v4"
              and rows["FB-006"] == "Lo-fi v4" and rows["FB-002"] == "Hi-fi v2",
              f"Cross-stage change lost earlier labels or modified another item: {rows}")
        with patch.object(history, "git_available", return_value=False):
            offline = workbench.apply_pending_changes(record_id, feedback_ids=["FB-007"], auto_version=["hifi"])
            check(offline["version"] == "Hi-fi v10", f"Local labels failed without Git: {offline}")

    with step("A requirement without an ID is skipped, not an error"):
        bare = root / "workspaces/Reporting/no-id-check"
        bare.mkdir(parents=True)
        (bare / "status.md").write_text("# No ID\n\n- Column: In progress\n", encoding="utf-8")
        check("no-id-check" not in " ".join(history.requirements(str(root)).values()), "A folder without an ID was versioned.")
        history.autosave(str(root))

    hook = SCRIPTS.parent / "hooks/prompt_submit.py"
    if not hook.is_file():      # the Codex package has no hooks; its skills run history autosave instead
        print("SKIP Prompt hook (not in this package)")
        return
    with step("Prompt hook autosaves quietly and fast"):
        (folder / "ux-flow.md").write_text("# Flow from hook\n", encoding="utf-8")
        payload = {"session_id": "abcd1234-ef56", "cwd": str(root), "hook_event_name": "UserPromptSubmit", "prompt": "继续"}
        started = monotonic()
        result = subprocess.run([sys.executable, str(hook)], input=json.dumps(payload), cwd=root, capture_output=True,
                                encoding="utf-8", timeout=10, env={k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_ROOT"})
        elapsed = monotonic() - started
        check(result.returncode == 0 and result.stdout == "" and result.stderr == "", "The prompt hook printed output or failed.")
        check(history.list_versions(str(root), record_id)["versions"][-1]["autosaves"], "The hook did not autosave.")
        check(elapsed < 2, f"The prompt hook took {elapsed:.2f}s.")
        for bad_input in ("not json", json.dumps({"cwd": str(root / "workspaces")})):
            result = subprocess.run([sys.executable, str(hook)], input=bad_input, cwd=root, capture_output=True,
                                    encoding="utf-8", timeout=10)
            check(result.returncode == 0 and result.stdout == "", "The prompt hook failed on bad input or outside a workspace.")


def check_source_access(root):
    """Source access, research.md, and the Claude capability guard (v2.2 port)."""
    import workbench

    def guard(tool, session, cwd=None, command=None):
        hook = SCRIPTS.parent / "hooks/capability_guard.py"
        payload = {"tool_name": tool, "session_id": session, "cwd": str(cwd or root), "hook_event_name": "PreToolUse"}
        if command is not None:
            payload["tool_input"] = {"command": command}
        result = subprocess.run([sys.executable, str(hook)], input=json.dumps(payload), cwd=root, capture_output=True,
                                encoding="utf-8", timeout=10)
        check(result.returncode == 0 and result.stderr == "", f"The capability guard failed: {result.stderr}")
        return json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] if result.stdout.strip() else "allow"

    with step("Capabilities default to On when profile.md has no Capabilities section"):
        rel = workbench.new_requirement("Scope check", "Reporting", "", column="In progress")
        folder = root / "workspaces" / rel
        record_id = re.search(r"^- ID: (req-\d{4}-\d{2,})$", (folder / "status.md").read_text(encoding="utf-8"), re.M).group(1)
        check("## Capabilities" not in (root / "personal/profile.md").read_text(encoding="utf-8"),
              "A new workspace should not need a Capabilities section.")
        req = workbench._folder_requirement(record_id)
        caps = workbench.effective_capabilities(req)
        check(caps["Zoom assets"]["value"] == "On" and caps["Online data"]["value"] == "On",
              "Zoom assets and Online data should default to On.")

    with step("New requirements have no tracked sources or input queue"):
        status = (folder / "status.md").read_text(encoding="utf-8")
        check("## Scope" not in status and "NI-" not in status and not req["legacy_inputs"], "Tracking state created.")

    with step("research-log writes research.md; bad rows are refused"):
        zoom = [{"line": "B · Zoom assets", "source": source, "status": "No results", "results": 0}
                for source in ("Meeting", "My Notes", "Doc")]
        chat = {"line": "B · Zoom assets", "source": "Chat", "status": "OK", "results": 14, "in_scope": 9, "tokens": 42000}
        workbench.research_log(record_id, {"checked_through": "2026-12-07 10:00", "status": [
            {"line": "A · Technical Library", "source": "Permissions", "status": "OK", "results": 1},
            *zoom, chat]})
        parsed = workbench.parse_research(req)
        check(parsed["checked_through"] == "2026-12-07 10:00" and len(parsed["rows"]) == 5 and parsed["tokens"] == 42000,
              f"Wrong research.md: {parsed}")
        workbench.research_log(record_id, {"status": [
            {"line": "C · Online data", "source": "—", "status": "Not installed", "note": "1 [data] question"}]})
        check(workbench.parse_research(req)["rows"][-1]["status"] == "Not installed", "Line C row not written.")
        for bad in ({"status": [{"line": "D · Other", "status": "OK"}]}, {"status": [{"line": "B · Zoom assets", "status": "Great"}]},
                    {"status": [{"line": "B · Zoom assets", "status": "OK", "results": -1}]},
                    {"status": [dict(chat, status="No results")]}, {"checked_through": "yesterday"},
                    {"checked_through": "2026-11-31 10:00"}):
            try:
                workbench.research_log(record_id, bad)
            except ValueError:
                continue
            raise RuntimeError(f"research-log accepted {bad}.")

    with step("Partial research keeps independent findings and the last complete Zoom window"):
        timeout = {"line": "B · Zoom assets", "source": "Chat", "status": "Failed", "note": "10:00-11:00 timeout"}
        for partial in ([chat], [*zoom, zoom[0]], [*zoom, dict(timeout, status="Incomplete")], [*zoom, timeout]):
            workbench.research_log(record_id, {"checked_through": "2026-12-07 11:00", "status": partial})
            check(workbench.source_context(req)["checked_through"] == "2026-12-07 10:00", "Partial lookup advanced coverage")
        latest = {row["source"]: row for row in workbench.parse_research(req)["latest"]}
        check(latest["Chat"]["status"] == "Failed" and latest["Chat"]["results"] is None
              and latest["Chat"]["note"] == timeout["note"] and latest["Permissions"]["results"] == 1,
              "Timeout became an empty search or erased unrelated evidence")
        workbench.research_log(record_id, {"checked_through": "2026-12-07 11:00", "status": [
            *zoom, chat, {"line": "C · Online data", "status": "Off"}]})
        check(workbench.source_context(req)["checked_through"] == "2026-12-07 11:00",
              "An independent source blocked a complete Zoom retry")

    with step("Capability switches: requirement override and workspace default"):
        run_script(root, "workbench.py", "capability", "--scope", "requirement", "--requirement", record_id,
                   "--name", "Zoom assets", "--value", "Off")
        check("- Zoom assets: Off" in (folder / "status.md").read_text(encoding="utf-8"), "Override not written.")
        check(workbench.effective_capabilities(req)["Zoom assets"]["overridden"], "Override not read.")
        workbench.research_log(record_id, {"checked_through": "2026-12-07 12:00", "status": [*zoom, chat]})
        check(workbench.source_context(req)["checked_through"] == "2026-12-07 11:00", "Off advanced coverage")
        workbench.set_capability("Zoom assets", "Off")
        check(workbench.profile_capabilities()["Zoom assets"] == "Off", "Workspace default not written.")
        workbench.set_capability("Zoom assets", "Off", record_id)      # same as the default: the override goes away
        check("Capability:" not in (folder / "status.md").read_text(encoding="utf-8"), "Access setting was not updated.")
        workbench.set_capability("Zoom assets", "On")
        workbench.set_capability("Zoom assets", "Off", record_id)
        workbench.set_capability("Online data", "Off", record_id)
        caps = workbench.effective_capabilities(req)
        check(caps["Online data"]["value"] == "Off" and caps["Zoom assets"]["value"] == "Off", f"Wrong switches: {caps}")
        workbench.set_capability("Online data", "On", record_id)
        check("- Online data: On" in (folder / "status.md").read_text(encoding="utf-8"), "Access setting was not updated.")
        import lint
        errors = [e for e in lint.lint_workspace(root, check_dashboard=False) if "Scope" in e or "research" in e or "Capabilit" in e]
        check(not errors, f"Workspace lint rejects the new sections: {errors}")

    hook = SCRIPTS.parent / "hooks/capability_guard.py"
    if not hook.is_file():      # the Codex package has no hooks; its skills follow the switches by instruction
        print("SKIP Capability guard (not in this package)")
        return
    with step("Capability guard blocks Zoom tools and data commands only for the conversation's requirement"):
        session = "sess0000-guard"
        zoom = ("mcp__claude_ai_Zoom_for_Claude__search", "mcp__2997213c-58b2-46b7-b9d4-223198079a34__get_meeting_assets",
                "mcp__b488c866-0000__canvas_get_spec")
        check(all(guard(t, session) == "allow" for t in zoom), "Blocked before the conversation picked a requirement.")
        env = {**os.environ, "CLAUDE_CODE_SESSION_ID": session}
        listed = subprocess.run([sys.executable, str(SCRIPTS / "workbench.py"), "context", "--root", str(root),
                                 "--requirement", record_id], cwd=root, env=env, capture_output=True, encoding="utf-8",
                                timeout=20, check=True)
        listed = json.loads(listed.stdout)
        check(listed["capabilities"]["Zoom assets"]["value"] == "Off", "context lost the switch.")
        check(set(listed["data_tools"]) >= {"installed", "ready", "status"}, "context lost the data tools state.")
        check(all(guard(t, session) == "deny" for t in zoom), "A Zoom tool was allowed while Zoom assets is Off.")
        check(guard(zoom[0], session, cwd=folder) == "deny", "The guard missed the workspace from a subfolder.")
        for allowed in ("mcp__zoom-technical-library__askQuestion", "mcp__plugin_design-brain_figma__get_screenshot",
                        "mcp__claude_ai_Zoom_for_Claude__meeting_create_preview", "Bash", "Read"):
            check(guard(allowed, session) == "allow", f"{allowed} was blocked.")
        check(guard(zoom[0], "other000-sess") == "allow", "Another conversation was blocked.")
        check("active-requirements.json" in (root / ".design-brain/.gitignore").read_text(encoding="utf-8"),
              "The conversation record is not kept out of the designer's git.")
        started = monotonic()
        guard(zoom[0], session)
        check(monotonic() - started < 1.5, f"The guard took {monotonic() - started:.2f}s.")
        workbench.set_capability("Zoom assets", "On", record_id)
        check(guard(zoom[0], session) == "allow", "Turning the switch on did not take effect at once.")
        workbench.set_capability("Zoom assets", "Off", record_id)

        sys.path.insert(0, str(hook.parent))
        import capability_guard as cg
        check(tuple(cg.DATA_TOOLS) == tuple(workbench.DATA_TOOLS), "The guard's data tools differ from schema.DATA_TOOLS.")
        data_cmd = "mms-dashboard-cli query --panel 12 | head"
        check(guard("Bash", session, command=data_cmd) == "allow", "A data tool was blocked while Online data is On.")
        workbench.set_capability("Online data", "Off", record_id)
        for cmd in (data_cmd, "cd x && mms-semantic-cli metrics list", "mms-telemetry-cli events"):
            check(guard("Bash", session, command=cmd) == "deny", f"Data tool allowed while Online data is Off: {cmd}")
        for cmd in ("ls -la", "python3 workbench.py context", ""):
            check(guard("Bash", session, command=cmd) == "allow", f"An ordinary command was blocked: {cmd!r}")
        check(guard("Bash", "other000-sess", command=data_cmd) == "allow", "Another conversation's data command was blocked.")
        workbench.set_capability("Online data", "On", record_id)
        subprocess.run([sys.executable, str(SCRIPTS / "workbench.py"), "active", "--root", str(root), "--clear"],
                       cwd=root, env=env, capture_output=True, encoding="utf-8", timeout=20, check=True)
        check(guard(zoom[0], session) == "allow", "active --clear did not release the conversation.")
        data = {session: {"requirement": record_id, "at": "2020-01-01T00:00:00Z"}}
        (root / ".design-brain/active-requirements.json").write_text(json.dumps(data), encoding="utf-8")
        check(guard(zoom[0], session) == "allow", "An expired record still blocked.")
        (root / ".design-brain/active-requirements.json").write_text("not json", encoding="utf-8")
        check(guard(zoom[0], session) == "allow", "A broken record file stopped the guard.")
        workbench.set_capability("Zoom assets", "On", record_id)


def check_requirement_boards(root):
    """Several requirement boards, the quarter-grouped snapshot, and board changes."""
    import json as _json
    import workbench
    import board
    snap = root / "records/roadmap-snapshot.md"
    sources = root / "personal/sources.md"
    saved_snap = snap.read_text(encoding="utf-8") if snap.exists() else None
    saved_sources = sources.read_text(encoding="utf-8")
    try:
        with step("The one-roadmap snapshot still reads as before"):
            snap.write_text("# Roadmap snapshot\n\n- Source: [Old](https://docs.zoom.us/doc/old)\n- Quarter: 2027-Q1\n"
                            "- Read at: 2026-12-01\n\n| Name | Section | Month of Delivery | Owner | Designer | Design needed |"
                            " Design Status |\n|---|---|---|---|---|---|---|\n| Legacy row | Reporting | Jan | Pat | Test User | Yes"
                            " | |\n", encoding="utf-8")
            rows, quarter, link = workbench.parse_snapshot()
            check((quarter, link) == ("2027-Q1", "[Old](https://docs.zoom.us/doc/old)"), f"Legacy header lost: {quarter} {link}")
            check(rows[0]["section"] == "Reporting" and rows[0]["month"] == "Jan", f"Legacy row wrong: {rows[0]}")
            check(workbench._roadmap_row("Legacy row")[1:] == ("2027-Q1", "[Old](https://docs.zoom.us/doc/old)"),
                  "Legacy quarter or link not used for a new card.")
            check(workbench.item_sources() == [], "A workspace without Item sources should list no boards.")

        with step("snapshot-write groups board rows by quarter, keeps every column and PRD, and the backlog reads it"):
            data = {"rows": [
                {"product_line": "Reporting", "board": "[Rep FY27](https://docs.zoom.us/doc/rep)", "prd": "https://docs.zoom.us/doc/prd",
                 "columns": {"Name": "Board row", "Month of Delivery": "Feb", "Owner": "Pat", "Designer": "Test User",
                             "Design needed": "Yes", "Quarter": "2027-Q1", "Priority": "P1 | high"}},
                *[{"product_line": "Phone", "board": "[Ph](https://docs.zoom.us/doc/ph)",
                   "columns": {"Name": f"Old {i}", "Designer": "Test User", "Quarter": f"202{i}-Q1"}} for i in range(1, 6)],
                {"product_line": "Phone", "board": "—", "columns": {"Name": "No date", "Designer": "Test User"}},
                {"product_line": "Phone", "columns": {"Owner": "no name"}}]}
            out = _json.loads(run_script(root, "workbench.py", "snapshot-write", "--json", "-", input_text=_json.dumps(data)))
            check(out["quarters"] == ["2027-Q1", "2025-Q1", "2024-Q1", "2023-Q1", "Unscheduled"], f"Quarters wrong: {out}")
            rows, quarter, link = workbench.parse_snapshot()
            row = next(r for r in rows if r["name"] == "Board row")
            check(row["quarter"] == "2027-Q1" and row["section"] == "Reporting" and row["prd"] == "https://docs.zoom.us/doc/prd"
                  and row["columns"]["Priority"] == "P1 / high" and row["link"] == "[Rep FY27](https://docs.zoom.us/doc/rep)",
                  f"Board row wrong: {row}")
            check(not any(r["name"] == "Old 1" for r in rows), "More than four quarters were kept.")
            check(next(r for r in rows if r["name"] == "No date")["quarter"] == "", "An undated row got a quarter.")
            check(workbench.snapshot_read_at(), "Read at is missing.")
            backlog = board.build_backlog(workbench.parse_requirements(), ["Test User"])
            check(any(b["name"] == "Board row" and b["quarter"] == "2027-Q1" for b in backlog), f"Backlog lost the row: {backlog}")
            for bad in ({"rows": [{"columns": {"Name": "x"}, "quarter": "Q5"}]}, {"rows": [{"name": "x"}]}, []):
                try:
                    workbench.write_snapshot(bad)
                except ValueError:
                    continue
                raise RuntimeError(f"snapshot-write accepted {bad}.")

        with step("Quarter inference requires a year and a unique roadmap row"):
            from wb_roadmap import _row_quarter
            for month in ("Feb", "2", "", "2027-13"):
                check(_row_quarter({"Month of Delivery": month}) == "Unscheduled"
                      and board.due_days(month, date(2026, 12, 1)) is None, "Guessed a missing date.")
            check(_row_quarter({"Month of Delivery": "2027-05"}) == "2027-Q2", "Lost dated month.")
            check(board.due_days("Feb", date(2026, 12, 1), "2027-Q1") == 62
                  and board.due_days("2028-01", date(2027, 1, 1)) == 365, "Lost known delivery year.")
            ambiguous = [{"name": "Same title", "quarter": q, "link": ""} for q in ("2027-Q1", "2027-Q2")]
            with patch("wb_roadmap.parse_snapshot", return_value=(ambiguous, "", "")):
                check(workbench._roadmap_row("Same title")[0] is None, "Arbitrary roadmap match.")

        with step("A card started from a board row keeps its product line, quarter and board link; board_row finds it"):
            rel = workbench.new_requirement("Board row", "Reporting")
            check(rel.startswith(os.path.join("Reporting", "2027-Q1")), f"Quarter not used: {rel}")
            req = workbench._folder_requirement("Board row")
            check(req["roadmap"] == "[Rep FY27](https://docs.zoom.us/doc/rep) · Reporting · Row: Board row", f"Roadmap: {req['roadmap']}")
            check(workbench.board_row(req)["columns"]["Priority"] == "P1 / high", "board_row did not find the row.")

        with step("Item sources: add, set, remove; only Zoom Doc boards"):
            run_script(root, "workbench.py", "sources", "add", "--product", "Reporting", "--board", "https://docs.zoom.us/doc/rep",
                       "--slug", "reporting")
            run_script(root, "workbench.py", "sources", "set", "--product", "Reporting", "--file-id", "rep123")
            workbench.change_item_source("add", "Phone")
            rows = _json.loads(run_script(root, "workbench.py", "sources", "list"))
            check(rows[0] == {"Product line": "Reporting", "Slug": "reporting", "Board": "[Reporting board](https://docs.zoom.us/doc/rep)",
                              "fileId": "rep123", "Folder": "Reporting", "Filter": "default"}, f"Row wrong: {rows[0]}")
            check(rows[1]["Slug"] == "pending" and rows[1]["Board"] == "—", f"Added row wrong: {rows[1]}")
            for args in (("add", "Reporting"), ("add", "X", "https://example.com/a"), ("set", "Nope"), ("add", "bad/name")):
                try:
                    workbench.change_item_source(*args)
                except ValueError:
                    continue
                raise RuntimeError(f"sources accepted {args}.")
            workbench.change_item_source("remove", "Phone")
            check([r["Product line"] for r in workbench.item_sources()] == ["Reporting"], "Remove failed.")
            check("## Roadmap" in sources.read_text(encoding="utf-8"), "The old Roadmap section was removed.")

    finally:
        if saved_snap is None:
            snap.unlink(missing_ok=True)
        else:
            snap.write_text(saved_snap, encoding="utf-8")
        sources.write_text(saved_sources, encoding="utf-8")


def _free_port_pair():
    import socket
    for _ in range(50):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        try:
            with socket.socket() as s:
                s.bind(("127.0.0.1", port + 1))
            return port
        except OSError:
            continue
    raise RuntimeError("No free port pair.")


def _http(port, path, body=None, headers=None, method=None):
    import urllib.error
    import urllib.request
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read().decode("utf-8", "replace"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), dict(e.headers)


def check_dashboard_backend(root):
    """Detail and settings data, the read-only preview port, the new write routes, and linked conversations (v2.2)."""
    import time
    import workbench
    import workspace
    import board
    profile = root / "personal/profile.md"
    sessions_file = root / workbench.SESSIONS_FILE
    saved_profile = profile.read_text(encoding="utf-8")
    req = next(r for r in workbench.parse_requirements() if r["record_id"] and r["folder"])
    rid = req["record_id"]
    server = None
    try:
        with step("Dashboard data carries the detail and settings pages without changing existing fields"):
            data = board.build_data()
            r = next(x for x in data["requirements"] if x["record_id"] == rid)
            check(set(r["detail"]) == {"capabilities", "research", "sessions", "materials",
                                       "row", "versions", "stages", "other_files", "health",
                                       "delivery", "related", "dependencies"}, f"Detail keys: {sorted(r['detail'])}")
            check([n["stage"] for n in r["detail"]["stages"]][:2] == ["input", "research"], "Flow chart stages wrong.")

        with step("Flow stages carry their links, language copies, and leave unsorted files as Other files"):
            top = Path(workbench.WORKSPACE) / req["folder"]
            extras = [top / "discovery.en.md", top / "explainer.html"]
            for f in extras:
                f.write_text("# x\n", encoding="utf-8")
            figma = "https://www.figma.com/design/Stage123/Lofi-board"
            workbench.add_link(rid, figma, stage="lofi")
            try:
                r = next(x for x in board.build_data()["requirements"] if x["record_id"] == rid)
                nodes = {n["stage"]: n for n in r["detail"]["stages"]}
                web = req["folder"].replace(os.sep, "/")
                check(f"{web}/discovery.en.md" in nodes["research"]["extra"], f"Language copy not in Research: {nodes['research']}")
                check(r["detail"]["other_files"] == [f"{web}/explainer.html"], f"Other files: {r['detail']['other_files']}")
                check([l["url"] for l in nodes["lofi"]["links"]] == [figma] and not any(l["url"] == figma for l in nodes["input"]["links"]),
                      "The lo-fi link was not filed under Lo-fi.")
            finally:
                workbench.remove_link(rid, figma)
                for f in extras:
                    f.unlink()
            check(all(x["detail"] is None for x in data["requirements"] if not x["folder"]), "Detail on a folderless card.")
            s = data["settings"]
            check(s["profile"]["Name"] not in ("", "—") and set(s["capabilities"]) == {"Zoom assets", "Online data"}
                  and "capabilities" in s["doctor"], f"Settings data: {s}")
            check(data["columns"] == workbench.COLUMNS and "history" in data, "Columns or history state changed.")

        with step("doctor keeps its checks and text, and adds what each capability can do now"):
            report = workspace.doctor(str(root))
            check([c["name"] for c in report["checks"]][:3] == ["python", "workspace", "records"], "doctor checks changed.")
            check(report["capabilities"]["Online data"]["reason"] in ("not installed", "not checked yet", "needs sign-in", ""),
                  f"Online data state: {report['capabilities']['Online data']}")
            check("Fix:" in workspace.format_doctor(report) or all(c["status"] == "ok" for c in report["checks"]),
                  "doctor text lost its fixes.")

        with step("Settings fields and materials are written through workbench with validation"):
            workbench.set_profile("Role", "Product designer")
            workbench.set_profile("Document language", "中文")
            workbench.set_profile("Aliases", "RK")
            p = workbench.profile_settings()
            check((p["Role"], p["Document language"], p["Aliases"]) == ("Product designer", "中文", "RK"), f"Profile: {p}")
            check("## Languages" in profile.read_text(encoding="utf-8"), "Languages section lost.")
            for field, value in (("Habits", "x"), ("Role", "# heading"), ("Platform", "## Injected")):
                try:
                    workbench.set_profile(field, value)
                except ValueError:
                    continue
                raise RuntimeError(f"set_profile accepted {field}={value!r}.")
            check(workbench.save_material(rid, "Notes File.md", "hello".encode()) == "notes-file.md", "Material name.")
            check(workbench.save_material(rid, "notes file.md", b"again") == "notes-file-2.md", "Material overwrote a file.")
            for name, blob in (("fake.png", b"not a png"), ("a.exe", b"MZ"), ("bad.txt", b"\xff\xfe\x00"), ("e.md", b"")):
                try:
                    workbench.save_material(rid, name, blob)
                except ValueError:
                    continue
                raise RuntimeError(f"save_material accepted {name}.")
            check([m["name"] for m in workbench.materials(req)] == ["notes-file-2.md", "notes-file.md"], "Materials list.")

        with step("Conversations link by mention, context, and /req, and store no prompt text"):
            if (SCRIPTS.parent / "hooks/prompt_submit.py").is_file():   # the Codex package has no hooks
                sys.path.insert(0, str(SCRIPTS.parent / "hooks"))
                import prompt_submit
                secret = "please look at " + rid + " with Jane Customer"
                check(prompt_submit.link_mentions(str(root), "sess-aaaa-1111", secret) == [rid], "Mention not linked.")
                check(prompt_submit.link_mentions(str(root), "sess-aaaa-1111", "req-9999-99 x") == [], "Unknown ID linked.")
                text = sessions_file.read_text(encoding="utf-8")
                check("Jane" not in text and "please" not in text, "Prompt text was stored in sessions.json.")
            else:
                workbench.link_session(rid, "sess-aaaa-1111")
            env = {**os.environ, "CLAUDE_CODE_SESSION_ID": "sess-bbbb-2222"}
            subprocess.run([sys.executable, str(SCRIPTS / "workbench.py"), "context", "--requirement", rid,
                            "--root", str(root)], cwd=root, env=env, capture_output=True, check=True, timeout=10)
            check({e["session"] for e in workbench.sessions(rid)} == {"sess-aaaa-1111", "sess-bbbb-2222"}, "context didn't link.")
            out = run_script(root, "workbench.py", "link-session", "--requirement", rid, "--session", "sess-cccc-3333")
            check(out.startswith("Linked") and len(workbench.sessions(rid)) == 3, "/req didn't link.")
            listing = run_script(root, "workbench.py", "requirements")
            check(listing.startswith("1. req-") and rid in listing, f"requirements list: {listing}")
            check("sessions.json" in (root / ".design-brain/.gitignore").read_text(encoding="utf-8"),
                  "sessions.json not kept out of the designer's git.")

        with step("Server: writes only from the main port, preview port read only, new routes validate input"):
            port = _free_port_pair()
            server = subprocess.Popen([sys.executable, str(SCRIPTS / "dashboard-server.py"), "--root", str(root),
                                       "--port", str(port)], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            for _ in range(200):
                try:
                    if _http(port, "/data")[0] == 200 and _http(port + 1, "/files/x")[0] == 404:
                        break
                except OSError:
                    pass
                time.sleep(0.05)
            folder = req["folder"].replace(os.sep, "/")
            code, _, head = _http(port, "/files/" + folder + "/status.md")
            check(code == 200 and "sandbox" in head.get("Content-Security-Policy", ""), "Main /files lost its sandbox.")
            check(_http(port + 1, "/files/" + folder + "/status.md")[0] == 200, "Preview port can't read files.")
            check(_http(port + 1, "/profile", {"field": "Role", "value": "x"})[0] == 405, "Preview port accepted a POST.")
            check(_http(port + 1, "/files/" + folder + "/status.md", headers={"Host": "evil.test"})[0] == 403,
                  "Preview port accepted a foreign Host.")
            check(_http(port + 1, "/files/../../etc/passwd")[0] == 404, "Path traversal on the preview port.")
            check(_http(port, "/profile", {"field": "Role", "value": "x"},
                        {"Origin": f"http://127.0.0.1:{port + 1}"})[0] == 403, "A preview page could write.")
            code, body, _ = _http(port, "/profile", {"field": "Role", "value": "Lead designer"},
                                  {"Content-Type": "application/json"})
            check(code == 200 and json.loads(body)["data"]["settings"]["profile"]["Role"] == "Lead designer", f"/profile: {body[:200]}")
            check(_http(port, "/sources", {"action": "add", "product": "Phone", "board": "https://evil.example/x"})[0] == 400,
                  "/sources accepted a non-Zoom board.")
            check(_http(port, "/sources", {"action": "add", "product": "Phone", "board": "https://docs.zoom.us/doc/p"})[0] == 200,
                  "/sources add failed.")
            for retired in ("/scope", "/ignore-input", "/capability"):
                check(_http(port, retired, {"requirement": rid, "action": "add"})[0] == 404, retired + " still enabled")
            check(_http(port, "/access", {"name": "Online data", "value": "Off"})[0] == 200
                  and workbench.profile_capabilities()["Online data"] == "Off", "Access update failed.")
            check(_http(port, "/upload?requirement=" + rid + "&name=fake.png", b"nope")[0] == 400, "/upload accepted a fake PNG.")
            code, body, _ = _http(port, "/upload?requirement=" + rid + "&name=brief.md", "# Brief".encode())
            check(code == 200 and json.loads(body)["name"] == "brief.md", f"/upload: {body[:200]}")
            check(_http(port, "/history-files?requirement=nope&version=v1")[0] == 400, "history route accepted a bad ID.")
        with step("Gallery endpoints isolate HTML and preserve linked copies across rename and deletion"):
            from urllib.parse import urlencode
            name = "panel-test"
            markup = "<!doctype html><title>Drawer preview</title><h1>Filters</h1>"
            run_script(root, "draft.py", "save", "--name", name, input_text=markup)
            path = "/exploration?name=" + name
            code, body, headers = _http(port, path)
            check(code == 200 and body == markup and "sandbox" in headers["Content-Security-Policy"],
                  "Missing draft or sandbox.")
            check(_http(port, "/exploration?name=..%2Fprofile")[0] == 404, "Draft traversal allowed.")
            check(_http(port, "/exploration", {"action":"delete", "name": name}, {"Origin":"null"})[0] == 403,
                  "Sandboxed page could write.")
            check(_http(port, "/exploration", {"action":"keep", "name":name, "requirement":rid})[0] == 200,
                  "Link failed.")
            check(_http(port, "/exploration", {"action":"rename", "name":name, "title":"New name"})[0] == 200,
                  "Rename failed.")
            check(_http(port, "/exploration", {"action":"keep", "name":name, "requirement":rid})[0] == 400,
                  "Conflicting copy replaced.")
            code, result, _ = _http(port, "/new-requirement", {"name":"New drawer design", "product":"CX", "exploration":name})
            check(code == 200, result[:120])
            new = json.loads(result)
            gallery = next(d for d in new["data"]["explorations"] if d["name"] == name)
            check(len(gallery["links"]) == 2, "Multiple requirement links lost.")
            check(_http(port, "/exploration", {"action":"delete", "name":name})[0] == 200, "Delete failed.")
            check(_http(port, path)[0] == 404 and _http(port, path + "&" + urlencode({"folder":folder}))[1] == markup,
                  "Deleting a draft changed a linked copy.")
            check("New name" in _http(port, path + "&" + urlencode({"folder":new["folder"]}))[1],
                  "New requirement did not keep the selected revision.")
            check(_http(port, "/exploration", {"action":"unlink", "name":name, "requirement":rid})[0] == 200,
                  "Unlink after deletion failed.")
    finally:
        if server:
            server.terminate()
            server.wait(timeout=5)
        profile.write_text(saved_profile, encoding="utf-8")
        workbench.set_capability("Online data", "On", rid)
        for r in workbench.item_sources():
            workbench.change_item_source("remove", r["Product line"])


def check_legacy_access(root):
    import board
    import history
    import workbench

    with step("Upgrade keeps restrictions, exclusions, old versions and unhandled entries read-only"):
        profile = Path(workbench.PROFILE)
        before = profile.read_text(encoding="utf-8")
        rel = workbench.new_requirement("Legacy access", "Reporting", "")
        folder = root / "workspaces" / rel
        status = folder / "status.md"
        research = folder / "research.md"
        original = status.read_text(encoding="utf-8")
        rid = workbench._folder_requirement("Legacy access")["record_id"]
        try:
            profile.write_text(before.split("## Source access")[0] +
                               "\n## Capabilities\n- Zoom assets: Off\n- Online data: On\n", encoding="utf-8")
            check(workbench.source_context()["capabilities"]["Zoom assets"]["value"] == "Off", "Lost workspace Off")
            md = original.replace("## Updates", "## Scope\n- Capability: Zoom assets · On\n"
                "- Capability: Online data · Off\n- Capability: Continuous tracking · On\n"
                "- Channel: confirmed-channel · confirmed\n- Channel: proposed-channel · proposed\n"
                "- Doc: private-doc · confirmed\n\n## Updates")
            md += ("- 2026-11-01 · board · New input: NI-001 · board · Owner changed\n"
                   "- 2026-11-02 · chat · New input: NI-002 · zoom · Export selection\n"
                   "- 2026-11-03 · dashboard · Handled: NI-001 → v3\n")
            status.write_text(md, encoding="utf-8")
            research.write_text("# Research\n- Checked through: 2026-11-01\n\n## Excluded\n"
                                "- Doc: private-doc · removed · 2026-10-31\n", encoding="utf-8")
            files = [profile, status, research]
            initial = [x.read_bytes() for x in files]
            ctx = json.loads(run_script(root, "workbench.py", "context", "--requirement", rid))
            check(ctx["capabilities"]["Zoom assets"]["value"] == "On" and
                  ctx["capabilities"]["Online data"]["value"] == "Off", "Legacy overrides lost")
            check([e["name"] for e in ctx["references"]] == ["confirmed-channel"] and
                  ctx["excluded"][0]["name"] == "private-doc", "Proposed/denied sources leaked")
            audit = json.loads(run_script(root, "workbench.py", "upgrade-report"))
            row = record(audit, "requirements", rid)
            check(row["pending"] == 1 and row["tracking_retired"] and row["restricted"] == ["Online data"],
                  "Migration report omitted affected requirement")
            req = record(board.build_data(), "requirements", rid)
            check(req["legacy_inputs"][0]["handled"] == "v3" and req["legacy_inputs"][1]["text"] == "Export selection"
                  and not req["legacy_inputs"][1]["handled"], "Old inputs lost or implicitly closed")
            check(initial == [x.read_bytes() for x in files], "Inspecting old records modified them")
            check(not history.TRIGGER.fullmatch("new-input NI-001"), "Retired trigger still writable")
            if history.git_available():
                with patch.object(history, "TRIGGER", re.compile(r"new-input NI-001")):
                    history.snapshot(str(root), rid, stage="research", trigger="new-input NI-001", summary="Old version")
                check(history.list_versions(str(root), rid)["versions"][0]["trigger"] == "new-input NI-001", "Lost legacy trigger")
            status.write_text(md.replace("Zoom assets · On", "Zoom assets · ?"), encoding="utf-8")
            state = workbench.effective_capabilities(req)["Zoom assets"]
            check(state["value"] == "Off" and state.get("warning"), "Ambiguous access was silently granted")
            workbench.research_log(rid, {"checked_through": "2026-11-03", "status": [
                {"line": "B · Zoom assets", "source": "Chat", "status": "Failed"}]})
            check(workbench.parse_research(req)["checked_through"] == "2026-11-01", "Failure advanced coverage")
        finally:
            profile.write_text(before, encoding="utf-8")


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
        check(not studio.validate_meta({"version": 1, "options": [{"id": "A", "label": "Only one"}]}, "wireframes"),
              "A single preview should not require comparison options.")
    node = shutil.which("node")
    if node:
        with step("Studio runtime JavaScript parses"):
            res = subprocess.run([node, "--check", str(SCRIPTS / "runtime" / "studio.js")], capture_output=True, encoding="utf-8")
            check(res.returncode == 0, f"node --check failed: {res.stderr}")
            js = (SCRIPTS / "runtime" / "studio.js").read_text(encoding="utf-8")
            check("audit: audit" in js and "same-as-default" in js, "Runtime lost DesignBrainStudio.audit().")
        with step("Comment address round-trips through the runtime and the dashboard link"):
            # The same pinRef/parsePinRef pair writes the exported source and reads the #pin-… address on open.
            helpers = js[js.index("// pin-ref:start"):js.index("// pin-ref:end")]
            probe = helpers + """
const p = {n: 3, anchor: "save-rules", x: 42.5, y: 18.2, scenario: "J1.threat", state: "no-permission"};
const back = parsePinRef("#" + pinRef(p));
const old = parsePinRef("#pin-2:at.canvas:x10:y20:s.empty");
console.log(JSON.stringify({same: JSON.stringify(back) === JSON.stringify(p), old, bad: parsePinRef("#pin-x")}));"""
            res = subprocess.run([node, "-e", probe], capture_output=True, encoding="utf-8")
            check(res.returncode == 0, f"comment address probe failed: {res.stderr}")
            out = json.loads(res.stdout)
            check(out["same"], "A comment address did not round-trip.")
            check(out["old"] == {"n": 2, "anchor": "canvas", "x": 10, "y": 20, "scenario": "", "state": "empty"},
                  f"An address exported before scenarios were recorded no longer opens: {out['old']}")
            check(out["bad"] is None, "A malformed comment address was accepted.")
            check("Export feedback JSON" not in js and "Send to AI" in js and "Clear sent" in js,
                  "The comments list should offer Send to AI and Clear sent only.")
    pv = proto_verify_module()
    with step("proto-verify --render says so when Chrome is missing"):
        report = pv.Report()
        with patch.object(pv, "find_chrome", lambda: None):
            check(pv.check_render(root / "missing.html", "prototype", report) is None
                  and not report.errors and "Chrome was not found" in report.findings[0]["message"],
                  f"A missing Chrome should be a warning: {report.findings}")
    if pv.find_chrome():
        with step("proto-verify --render reports broken Lo-fi quality rules in headless Chrome"):
            check_lofi_quality(root / "studio-check", run_studio)
    shutil.rmtree(root / "studio-check")


BASE_AUDIT = {"page-overflow", "offscreen", "clipped", "spill", "empty", "script-error", "same-as-default"}


def proto_verify_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("proto_verify", SCRIPTS / "proto-verify.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_lofi_quality(folder, run_studio):
    """Each fixture case is its own scenario; the Self-check must report exactly the types it expects there."""
    page = folder / "lofi-quality.html"
    page.write_text((SCRIPTS / "selftest-fixtures" / "lofi-quality.html").read_text(encoding="utf-8"), encoding="utf-8")
    res = run_studio("inject", str(page))
    check(res.returncode == 0, f"fixture inject failed: {res.stderr}")
    before, names = page.read_text(encoding="utf-8"), sorted(x.name for x in folder.iterdir())
    res = subprocess.run([sys.executable, str(SCRIPTS / "proto-verify.py"), "--input", str(page), "--render", "--json"],
                         capture_output=True, encoding="utf-8", timeout=200)
    check(res.returncode == 1, f"proto-verify --render should fail the fixture: {res.returncode} {res.stderr[-300:]}")
    check(page.read_text(encoding="utf-8") == before and sorted(x.name for x in folder.iterdir()) == names,
          "proto-verify --render changed the page or left files beside it.")
    out = json.loads(res.stdout)
    check("render" in out["checks"] and "audit" in out and not out["audit"].get("failed"), f"The rendered check did not run: {out.get('audit')}")
    check(any(f["check"] == "render" and f["level"] == "warning" and "[nested-box]" in f["message"] for f in out["findings"]),
          "Rendered findings are missing from the proto-verify report.")
    audit = out["audit"]
    got = {}
    for f in audit["findings"]:
        check(f["type"] not in BASE_AUDIT, f"The fixture itself has a layout problem: {f['type']} {f['target']}")
        for where in f["where"]:
            got.setdefault(where.split(" · ")[0], set()).add(f["type"])
    source = page.read_text(encoding="utf-8")
    cases = re.findall(r'<section class="case[^"]*" data-case="([^"]+)" data-expect="([^"]*)"', source)
    check(len(cases) >= 28, f"Only {len(cases)} fixture cases were found.")
    wrong = []
    for case, expect in cases:
        want, have = set(expect.split()), got.get(case, set())
        if want != have:
            wrong.append(f"{case}: expected {sorted(want) or 'nothing'}, got {sorted(have) or 'nothing'}")
    check(not wrong, "Self-check misjudged Lo-fi quality cases:\n  " + "\n  ".join(wrong))
    levels = {f["type"]: f["level"] for f in audit["findings"]}
    check(all(levels.get(key) == "warning" for key in ("nested-box", "divider-edge", "divider-double",
              "subtitle", "secondary-visible")) and all(levels.get(key) == "error" for key in
              ("covered", "secondary-unreachable", "secondary-no-focus")),
          f"Lo-fi quality findings have the wrong level: {levels}")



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
    with step("Hi-fi checks use the declared system and fail closed on missing ZoomKit"):
        page(dict(meta, designSystem="custom"), hifi)
        check(verify(hifi)[0] == 0, "Custom system was forced to use ZoomKit.")
        page(dict(meta, designSystem="zoomkit"), hifi)
        code, found = verify(hifi)
        check(code == 1 and any("zoomkit/zoomkit.js" in f for f in found), "Missing ZoomKit silently passed.")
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
    with step("Studio supports rules, unranked jobs and legacy jobs together without inventing priorities"):
        pv = proto_verify_module()
        rule = {"id": "export", "label": "Export selection", "source": "Flow / Export", "expected": "12 rows"}
        missing = {"id": "retry", "label": "Retry handling", "source": "Flow / Open questions"}
        rules = {"version": 1, "requirements": [rule, missing], "scenarios": [{"id": "main", "label": "Main"}]}
        for items in ([], [rule, rule], [dict(rule, source="")], [dict(rule, priority="Urgent")]):
            check(studio.validate_meta(dict(rules, requirements=items), "prototype"), f"Accepted {items}")
        page(rules, lofi)
        flow.write_text("Export only the filtered rows. `state:normal`", encoding="utf-8")
        report = pv.verify(lofi)
        check(not report.errors and any("manually" in f["message"] for f in report.findings),
              "A state ID cannot establish full coverage of prose.")
        check([item["status"] for item in report.requirements] == ["unchecked", "missing criterion"],
              "Unrun or undefined outcomes must never pass.")
        for items, message in (([rule], "lost the requirement retry"),
                               ([dict(rule, expected="800 rows"), missing], "changed expected"),
                               ([dict(rule, priority="Must"), missing], "changed priority")):
            page(dict(rules, requirements=items), hifi)
            code, found = verify(hifi)
            check(code == 1 and any(message in f for f in found), f"Missed parity change: {found}")
        mixed = dict(rules, jobs=[meta["jobs"][0], {"id": "J2", "story": "Check count"}])
        flow.write_text("J1 (Must) · J1.threat\nAlso check the count.", encoding="utf-8")
        page(mixed, lofi)
        check(not pv.verify(lofi).errors and pv.meta_sets(mixed)["jobs"]["J2"] is None,
              "A mixed flow must preserve the original job and leave unranked work unranked.")
    shutil.rmtree(req)


def check_map_engine(root):
    import shutil

    directory = SCRIPTS / "vendor" / "archify"
    for name in ("engine.mjs", "NOTICE", "LICENSE", "LICENSE-MIT", "THIRD_PARTY_NOTICES.md"):
        check((directory / name).is_file(), f"Missing Archify dependency: {name}")

    node = shutil.which("node")
    if not node or int(subprocess.check_output(
            [node, "-p", "process.versions.node.split('.')[0]"], text=True, timeout=5)) < 18:
        print("SKIP Requirement map SVG checks (Node.js 18+ unavailable)")
        return
    for filename, description in (
        ("map-engine.test.mjs", "six offline renderers, localized SVG and input validation"),
        ("requirement-map.test.mjs", "template, language, job previews and references"),
    ):
        with step("Requirement map: " + description):
            result = subprocess.run(
                [node, str(SCRIPTS / filename)], cwd=root,
                capture_output=True, encoding="utf-8", timeout=30,
            )
            # Node can echo an entire minified source line before the useful error.
            check(result.returncode == 0, result.stderr[-3000:] or f"{filename} failed")

    with step("Requirement map: Discovery preview, publication, refresh, dashboard and history"):
        check_map_workflow(root, node)


def check_map_workflow(root, node):
    import history
    import workbench

    folder = root / "workspaces" / workbench.new_requirement("Map check", "Report tools", "2027-Q1")
    status = (folder / "status.md").read_text(encoding="utf-8")
    req_id = re.search(r"^- ID: (req-\d{4}-\d{2,})$", status, re.M)[1]
    source = folder / "discovery.md"
    page = folder / "requirement-map.html"
    drawing, preview = root / "map.json", root / "preview.html"
    guide = (SCRIPTS / "runtime/requirement-map.md").read_text(encoding="utf-8")
    spec = json.loads(re.search(r"```json\n(.*?)\n```", guide, re.S)[1])
    spec.pop("jobs")
    drawing.write_text(json.dumps(spec), encoding="utf-8")
    source.write_text("### J10 · Must · Retry an export\r\n- *Threat:* Lost filters.\r\n", encoding="utf-8")
    workbench.set_profile("Document language", "English")
    command = [node, str(SCRIPTS / "requirement-map.mjs"), "--root", str(root), "--discovery", str(source)]

    def run(*args, error=""):
        result = subprocess.run([*command, *args], cwd=root, capture_output=True, encoding="utf-8", timeout=15)
        if error:
            check(result.returncode and error in result.stderr, f"Expected failure: {error}. {result.stderr[-300:]}")
            return
        check(result.returncode == 0, result.stderr[-500:])
        return json.loads(result.stdout)

    def assert_state(expected):
        check(run("--check")["status"] == expected, f"Wrong CLI map status, expected {expected}")
        req = record(dashboard_data(root), "requirements", req_id)
        asset = next(f for f in req["files"] if f["label"] == "Requirement map")
        check(asset["map_source"] == expected, f"Wrong dashboard map status: {asset}")
        research = next(n for n in req["detail"]["stages"] if n["stage"] == "research")
        check(page.name in research["files"], "Map missing from Discovery stage")
        return research

    render = ["--input", str(drawing), "--output", str(preview)]
    publish = ["--input", str(drawing), "--publish", str(preview)]
    check(run("--check")["status"] == "missing", "Expected no map yet")
    page.write_text("Old map", encoding="utf-8")
    assert_state("legacy")
    run(*render)
    check(page.read_text(encoding="utf-8") == "Old map", "Preview overwrote the original")
    run(*publish)
    first = page.read_bytes()
    check(first == preview.read_bytes() and b"Lost filters." in first, "Published map missed the reviewed content")
    if history.git_available():
        history.snapshot(str(root), req_id, stage="research", trigger="milestone pause-1", summary="First discovery")
    workbench.set_profile("Prototype language", "Chinese")
    assert_state("current")
    workbench.set_profile("Document language", "Chinese")
    assert_state("changed")
    run(*publish, error="no longer matches")
    workbench.set_profile("Document language", "English")
    source.write_text(source.read_text(encoding="utf-8").replace("Lost filters.", "Lost selection."), encoding="utf-8")
    assert_state("changed")
    run(*publish, error="no longer matches")
    check(page.read_bytes() == first, "Old map was lost after rejected updates")
    run(*render)
    run(*publish)
    check(b"Lost selection." in page.read_bytes(), "Updated task did not reach the map")
    if history.git_available():
        history.snapshot(str(root), req_id, stage="research", trigger="designer", summary="Refresh map",
                         affects=[page.name])
        check(history.show(str(root), req_id, "v1", page.name) == first, "Earlier map was lost from history")
    research = assert_state("current")
    if history.git_available():
        check(len(research["history"][page.name]) == 2, "Dashboard lost the map revision")
    with step("Scoped map refresh checks the complete source, reviewed bytes and dashboard state"):
        old = page.read_bytes()
        before = source.read_text(encoding="utf-8")
        source.write_text(before + "\nEditorial workkspace.\n", encoding="utf-8")
        spec["summary"] = "Retry an export without losing the selection."
        drawing.write_text(json.dumps(spec), encoding="utf-8")
        run(*render)
        run(*publish)
        baseline = page.read_bytes()
        source.write_text(before + "\nEditorial workspace.\n", encoding="utf-8")
        assert_state("changed")
        run(*render)
        run(*publish, error="Unchanged drawing")
        update = root / "wording.json"
        update.write_text(json.dumps({"review": "wording-only", "edits": [
            {"before": "workkspace", "after": "workspace"}]}), encoding="utf-8")
        change = ["--update", str(update)]
        check(run(*change, "--check")["mode"] == "reuse", "Could not verify isolated spelling change")
        run(*change, "--output", str(preview))
        reviewed = preview.read_bytes()
        check(reviewed != baseline and page.read_bytes() == baseline, "Premature map publication")
        preview.write_bytes(reviewed + b" ")
        run(*change, "--publish", str(preview), error="no longer matches")
        preview.write_bytes(reviewed)
        workbench.set_profile("Document language", "Chinese")
        check(run(*change, "--check")["mode"] == "full", "Language change accepted for reuse")
        workbench.set_profile("Document language", "English")
        source.write_text(before + "\nEditorial workspace.\nOnly admins may export.\n", encoding="utf-8")
        run(*change, "--publish", str(preview), error="Full map review")
        check(page.read_bytes() == baseline, "Failed refresh lost the previous map")
        assert_state("changed")
        source.write_text(before + "\nEditorial workspace.\n", encoding="utf-8")
        run(*change, "--publish", str(preview))
        check(page.read_bytes() == reviewed, "Published bytes differ from reviewed update")
        assert_state("current")
        page.write_bytes(reviewed.replace(b"Lost selection.", b"Tampered selection.", 1))
        assert_state("unavailable")
        page.write_bytes(old)
        source.write_text(before, encoding="utf-8")
        assert_state("current")
    check((folder / "status.md").read_text(encoding="utf-8") == status, "Drawing changed status")
    check(set(folder.iterdir()) == {source, page, folder / "status.md"}, "Unexpected map artifacts")


def check_memory_cli(root):
    """Phase 1 structured memory CLI: item, decision, note resolve, today-write, and ownership guardrails."""
    import board
    import lint
    import workbench
    import workspace

    req = next(r for r in workbench.parse_requirements() if r.get("folder") and r.get("record_id"))
    req_id = req["record_id"]

    with step("item CLI adds, updates, checks items and enforces dashboard-closure and To confirm guardrails"):
        added_r = json.loads(run_script(
            root, "workbench.py", "item", "add", "--kind", "reply", "--type", "To reply",
            "--title", "PM · confirm export column order", "--status", "To confirm",
            "--requirement", req_id, "--source", "https://zoom.us/chat/1", "--via", "morning brief",
            "--note", "Ask says unanswered (unsure)",
        ))
        rid = added_r["id"]
        check(rid.startswith("R-") and added_r["status"] == "To confirm", f"Bad item add result: {added_r}")
        # Cannot auto-confirm a To confirm item via AI CLI
        try:
            workbench.update_item(rid, status="Open", via="morning brief")
            raise RuntimeError("update_item auto-confirmed a To confirm item.")
        except ValueError:
            pass
        # Updating Note on To confirm is allowed
        upd = json.loads(run_script(
            root, "workbench.py", "item", "update", "--id", rid,
            "--note", "Saw follow-up in chat; still waiting on designer confirm (unsure)",
            "--via", "morning brief",
        ))
        check(upd["status"] == "To confirm", f"Unexpected status change: {upd}")
        # Check batch Last checked
        chk = json.loads(run_script(root, "workbench.py", "item", "check", "--ids", rid, "--via", "morning brief"))
        check(chk["checked"] == [rid] and "(morning brief)" in chk["last_checked"], f"Bad check result: {chk}")
        # Confirm & close via dashboard -> AI cannot revert status
        workbench.apply("item", rid, "confirm")
        workbench.apply("item", rid, "done")
        try:
            workbench.update_item(rid, status="Open", via="morning brief")
            raise RuntimeError("update_item reverted a dashboard-closed item.")
        except ValueError:
            pass

    with step("decision CLI routes cross-req vs per-req newest-first, updates, and overturns without deleting"):
        mem_dec = json.loads(run_script(
            root, "workbench.py", "decision", "add",
            "--title", "Use sentence case across analytics badges",
            "--date", "2026-12-10", "--decided-by", "Design lead",
            "--source", "https://zoom.us/doc/style", "--point", "All badge labels use sentence case",
            "--impact", "Applies to all analytics surfaces", "--via", "meeting follow-up",
        ))
        check(mem_dec["file"] == "memory/decisions.md", f"Cross-req decision routed wrongly: {mem_dec}")
        req_dec = json.loads(run_script(
            root, "workbench.py", "decision", "add",
            "--requirement", req_id, "--title", "Keep seconds in CSV export",
            "--date", "2026-12-11", "--decided-by", "PM & Eng",
            "--source", "https://zoom.us/rec/123",
            "--point", "CSV export keeps raw seconds", "--point", "UI table stays formatted mm:ss",
            "--impact", "Export modal copy and column spec", "--via", "design-brain discovery",
        ))
        check(req_dec["file"].startswith("workspaces/") and req_dec["file"].endswith("/decisions.md"),
              f"Req decision routed wrongly: {req_dec}")
        # Duplicate date+title in same file is refused
        try:
            workbench.add_decision("Keep seconds in CSV export", points=["dup"], requirement=req_id, date_str="2026-12-11")
            raise RuntimeError("Duplicate decision was accepted.")
        except ValueError:
            pass
        # Overturn preserves entry and sets Overturned status
        ov = json.loads(run_script(
            root, "workbench.py", "decision", "overturn",
            "--id", mem_dec["id"], "--by", "the 2026-12-14 decision", "--via", "meeting follow-up",
            "--reason", "Superseded by ZoomKit v3 label rules",
        ))
        check("Overturned" in ov["status"], f"Overturn status wrong: {ov}")
        all_decs = workbench.parse_decisions()
        found_mem = next(d for d in all_decs if d["id"] == mem_dec["id"])
        check("overturned by the 2026-12-14 decision" in found_mem["status"], f"Overturn not persisted: {found_mem}")
        # Check --checked on requirement decision
        chk_d = json.loads(run_script(
            root, "workbench.py", "decision", "update", "--id", req_dec["id"], "--checked", "--via", "morning brief",
        ))
        check(chk_d["status"] == "Not in design yet", f"Decision check changed status: {chk_d}")

    with step("Decision stable D-NNN IDs survive title edits while legacy decisions without IDs stay valid"):
        check(mem_dec["record_id"] == "D-001" and req_dec["record_id"] == "D-002",
              f"Sequential D-NNN IDs wrong: {mem_dec}, {req_dec}")
        # Rename the heading title of req_dec on disk — lookup via D-002 still works across update, apply, and pending-changes
        req_dec_path = root / req_dec["file"]
        req_dec_path.write_text(
            req_dec_path.read_text(encoding="utf-8").replace(
                "## 2026-12-11 · Keep seconds in CSV export",
                "## 2026-12-11 · Retain raw seconds in CSV export",
            ),
            encoding="utf-8",
        )
        by_did = json.loads(run_script(
            root, "workbench.py", "decision", "update", "--id", "D-002",
            "--impact", "Export modal copy, spec, and tooltips", "--via", "morning brief",
        ))
        check(by_did["record_id"] == "D-002" and "Retain raw seconds" in by_did["id"], f"D-002 update failed: {by_did}")
        pc = json.loads(run_script(root, "workbench.py", "pending-changes", "--requirement", req_id))
        check(any(d.get("record_id") == "D-002" for d in pc["decisions"]), f"pending-changes missing record_id: {pc}")
        named = workbench.pending_changes(req_id, only=["D-002"])
        check(named["feedback"] == [] and [d["record_id"] for d in named["decisions"]] == ["D-002"],
              "A named decision did not resolve after its title changed.")
        seed_verified_fixture(req_id, "D-002")
        applied = json.loads(run_script(
            root, "workbench.py", "pending-changes", "--requirement", req_id,
            "--apply-decisions", "D-002", "--version", "Lo-fi v3",
        ))
        check(len(applied["decisions_updated"]) == 1, f"pending-changes did not apply by D-002: {applied}")
        # apply() also accepts D-NNN directly (e.g. reopen)
        workbench.apply("decision", "D-002", "reopen")
        reopened = next(d for d in workbench.parse_decisions() if d["record_id"] == "D-002")
        check(reopened["status"] == "Not in design yet", f"apply by D-002 failed: {reopened}")
        # Legacy decision without - ID: remains valid in parse + lint
        mem_dec_path = root / "memory/decisions.md"
        legacy_block = (
            "\n## 2026-11-01 · Legacy decision without stable ID\n"
            "- Requirement: —\n- Decided by: Team\n- Source: legacy notes\n"
            "- Points: Legacy entries have no ID field\n- Impact: None\n"
            "- Status: In design\n- Update: 2026-11-01 · meeting follow-up · Recorded\n"
        )
        mem_dec_path.write_text(mem_dec_path.read_text(encoding="utf-8").rstrip("\n") + "\n" + legacy_block, encoding="utf-8")
        check(any(d["title"] == "Legacy decision without stable ID" and d["record_id"] == ""
                  for d in workbench.parse_decisions()), "Legacy decision without ID was dropped.")
        check(not lint.lint_workspace(root, check_dashboard=False),
              f"Legacy decision failed lint: {lint.lint_workspace(root, check_dashboard=False)}")
        # Duplicate D-NNN is caught by lint_workspace
        orig_mem = mem_dec_path.read_text(encoding="utf-8")
        try:
            mem_dec_path.write_text(orig_mem.replace("- Decided by: Team", "- ID: D-001\n- Decided by: Team", 1), encoding="utf-8")
            dup_errs = lint.lint_workspace(root, check_dashboard=False)
            check(any("duplicate decision ID 'D-001'" in e for e in dup_errs), f"Duplicate D-001 not caught: {dup_errs}")
        finally:
            mem_dec_path.write_text(orig_mem, encoding="utf-8")

    with step("note resolve atomically marks (pending AI) as (processed) and appends a dashboard note Update"):
        note_item = workbench.add_item("wait", "Eng · confirm API latency limit", requirement=req_id, via="meeting follow-up")
        workbench.apply("item", note_item["id"], "note", note="He confirmed 200ms p95 in chat")
        pending = workspace.pending_notes(str(root))
        target_note = next(p for p in pending if "200ms p95" in p["text"])
        res = json.loads(run_script(
            root, "workbench.py", "note", "resolve",
            "--path", target_note["path"], "--line", str(target_note["line"]),
            "--summary", "Recorded 200ms p95 API limit",
        ))
        check(res["resolved"] is True, f"note resolve failed: {res}")
        check(not any("200ms p95" in p["text"] for p in workspace.pending_notes(str(root))),
              "Resolved note still reported as pending AI.")
        # Re-resolving the same line is refused
        try:
            workbench.resolve_pending_note(target_note["path"], target_note["line"], "Second pass")
            raise RuntimeError("note resolve succeeded on an already-processed line.")
        except ValueError:
            pass

    with step("today-write validates timestamp, closed items, and dismissal suggestions"):
        # Reject citing a closed item (rid was closed on dashboard above) without a resolved hint
        try:
            workbench.write_today({
                "title": "Today · Mon, Dec 14",
                "generated": "2026-12-14 09:00",
                "top_items": [f"Still waiting on PM for {rid}."],
                "meetings": [],
                "coverage": {"checked": "Calendar, workspace", "not_covered": "—"},
            })
            raise RuntimeError("today-write allowed citing a closed item as still open.")
        except ValueError:
            pass
        # Reject bogus dismissal suggestion IDs
        try:
            workbench.write_today({
                "title": "Today · Mon, Dec 14",
                "generated": "2026-12-14 09:00",
                "top_items": [],
                "meetings": [],
                "preference_suggestions": [{"ids": ["R-999/1", "R-998/1", "R-997/1"], "text": "Ignore FYIs"}],
                "coverage": {"checked": "Calendar, workspace", "not_covered": "—"},
            })
            raise RuntimeError("today-write accepted nonexistent dismissal IDs.")
        except ValueError:
            pass
        # Valid write succeeds and passes board.parse_today() + workspace lint
        tw_payload = {
            "title": "Today · Mon, Dec 14",
            "generated": "2026-12-14 09:00",
            "window": "looking back Dec 13 09:00 – Dec 14 09:00",
            "top_items": [f"**Check API limit ({note_item['id']}).** Eng confirmed 200ms p95."],
            "meetings": [{"time": "10:00", "meeting": "Analytics sync", "prep": "Bring export spec"}],
            "coverage": {"checked": "Calendar, 1 meeting, workspace", "not_covered": "—"},
        }
        tw_res = json.loads(run_script(root, "workbench.py", "today-write", "--json", "-", input_text=json.dumps(tw_payload)))
        check(tw_res["generated"] == "2026-12-14 09:00" and tw_res["top_items"] == 1, f"Bad today-write result: {tw_res}")
        parsed_today = board.parse_today()
        check(parsed_today and parsed_today["generated"] == "2026-12-14 09:00", f"parse_today mismatch: {parsed_today}")
        check(parsed_today["coverage"]["Checked"] == "Calendar, 1 meeting, workspace", f"Coverage lost: {parsed_today}")
        board.write_page()
        ws_errors = lint.lint_workspace(root)
        check(not ws_errors, f"Workspace lint failed after memory CLI writes: {ws_errors}")

    with step("preference CLI manages sectioned memory/preferences.md without duplicating schedules"):
        # Earlier dismissal rule should have landed under ## Morning brief
        listed = json.loads(run_script(root, "workbench.py", "preference", "list"))
        check(any("roadmap FYIs" in entry["text"] for entry in listed["brief"]),
              f"Dismissal preference did not land under Morning brief: {listed}")
        add_v = json.loads(run_script(
            root, "workbench.py", "preference", "add", "--section", "voice",
            "--text", "Keep chat drafts under 3 lines with direct bullets",
        ))
        check(add_v["saved"] is True and add_v["section"] == "voice", f"preference add failed: {add_v}")
        dup_v = json.loads(run_script(
            root, "workbench.py", "preference", "add", "--section", "voice",
            "--text", "Keep chat drafts under 3 lines with direct bullets",
        ))
        check(dup_v["saved"] is False and dup_v["duplicate"] is True, f"Duplicate preference was saved: {dup_v}")
        sch1 = json.loads(run_script(
            root, "workbench.py", "preference", "set-schedule", "--value", "workdays 09:00",
        ))
        sch2 = json.loads(run_script(
            root, "workbench.py", "preference", "set-schedule", "--value", "workdays 09:30",
        ))
        check(sch1["updated"] is False and sch2["updated"] is True, f"Schedule update flags wrong: {sch1}, {sch2}")
        pref_txt = (root / "memory/preferences.md").read_text(encoding="utf-8")
        check(pref_txt.count("Morning brief schedule:") == 1 and "workdays 09:30" in pref_txt,
              f"Schedule duplicated or not updated in-place:\n{pref_txt}")
        rm = json.loads(run_script(
            root, "workbench.py", "preference", "remove", "--match", "under 3 lines",
        ))
        check("under 3 lines" in rm["removed"], f"preference remove failed: {rm}")
        check(not workbench.parse_preferences()["voice"], "Removed voice preference still listed.")


def check_legacy_memory_compat():
    """Phase 4 regression: pure pre-refactor workspace works seamlessly with new CLI, dashboard server, and lint."""
    import lint
    import time

    with tempfile.TemporaryDirectory(prefix="design-brain-legacy-") as legacy_dir:
        lroot = Path(legacy_dir).resolve()
        run_script(lroot, "workspace.py", "init")
        (lroot / "personal/profile.md").write_text(
            "# Profile\n\n- Name: Legacy Designer\n- Aliases: —\n- Role: Product Designer\n"
            "- Timezone: Asia/Shanghai\n- Location: —\n",
            encoding="utf-8",
        )
        # Write pure legacy unsectioned memory/preferences.md
        (lroot / "memory/preferences.md").write_text(
            "# Preferences\n\n"
            "How the designer likes to work, and feedback on the morning brief. Newest first.\n\n"
            "- **2026-10-12**: Morning brief schedule: workdays 09:00\n"
            "- **2026-10-10**: Skip all-hands FYI pings <!-- dismissals: R-010/1 R-011/1 W-005/1 -->\n",
            encoding="utf-8",
        )
        # Write legacy open-items + monthly archive
        (lroot / "memory/open-items.md").write_text(
            "# Open items\n\n---\n\n"
            "## R-009 · PM · review legacy copy\n"
            "- Type: To do\n- Status: Open\n- Requirement: Legacy flow\n- Source: legacy chat\n"
            "- First seen: 2026-10-20 (morning brief)\n- Note: Legacy open item.\n"
            "- Update: 2026-10-20 · morning brief · Created\n",
            encoding="utf-8",
        )
        (lroot / "memory/archive/2026-10-open-items.md").write_text(
            "# 2026-10 archive: items\n\n---\n\n"
            "## R-010 · Eng · archived legacy item\n"
            "- Type: To do\n- Status: Done\n- Requirement: Legacy flow\n- Source: legacy chat\n"
            "- First seen: 2026-10-01 (morning brief)\n- Note: Archived note.\n"
            "- Update: 2026-10-02 · dashboard · status set to \"Done\"\n",
            encoding="utf-8",
        )
        # Write legacy ID-less decisions (memory + archive + per-requirement)
        (lroot / "memory/decisions.md").write_text(
            "# Decisions: cross-requirement and team-wide\n\n---\n\n"
            "## 2026-10-15 · Legacy convention without ID\n"
            "- Requirement: —\n- Decided by: Design team\n- Source: legacy doc\n"
            "- Points: Keep 24-hour timestamps\n- Impact: All reports\n"
            "- Status: Not in design yet\n- Update: 2026-10-15 · meeting follow-up · Recorded\n",
            encoding="utf-8",
        )
        (lroot / "memory/archive/2026-10-decisions.md").write_text(
            "# 2026-10 archive: decisions\n\n---\n\n"
            "## 2026-10-01 · Archived legacy decision\n"
            "- Requirement: —\n- Decided by: Lead\n- Source: legacy doc\n"
            "- Points: Old rule\n- Impact: Old surface\n"
            "- Status: Overturned (overturned by the 2026-10-15 decision)\n"
            "- Update: 2026-10-15 · meeting follow-up · Overturned\n",
            encoding="utf-8",
        )
        req_dir = lroot / "workspaces/Analytics/2026-Q4/legacy-flow"
        req_dir.mkdir(parents=True, exist_ok=True)
        (req_dir / "status.md").write_text(
            "# Legacy flow\n\n- Column: In progress\n- Delivery month: Dec\n- Owner: Pat\n- Roadmap: —\n\n"
            "## Current situation\n\nLegacy requirement without ID.\n\n## Updates\n\n- 2026-10-15 · conversation · Started\n",
            encoding="utf-8",
        )
        (req_dir / "decisions.md").write_text(
            "# Decisions: Legacy flow\n\n---\n\n"
            "## 2026-10-18 · Legacy req decision without ID\n"
            "- Requirement: Legacy flow\n- Decided by: PM\n- Source: legacy meeting\n"
            "- Points: Show empty state CTA\n- Impact: Main table\n"
            "- Status: Not in design yet\n- Update: 2026-10-18 · meeting follow-up · Recorded\n",
            encoding="utf-8",
        )
        (lroot / "memory/today.md").write_text(
            "# Today · Oct 20\n> Generated 2026-10-20 09:00\n\n## Top items\n\n1. Check R-009.\n",
            encoding="utf-8",
        )

        with step("Legacy workspace (no decision IDs, unsectioned preferences, archived items) builds, lints, and upgrades safely"):
            run_script(lroot, "build-dashboard.py")
            legacy_errs = lint.lint_workspace(lroot)
            check(not legacy_errs, f"Legacy workspace failed lint: {legacy_errs}")
            # item add skips archived R-010 and allocates R-011
            added_it = json.loads(run_script(
                lroot, "workbench.py", "item", "add", "--kind", "reply",
                "--title", "PM · follow-up question", "--via", "morning brief",
            ))
            check(added_it["id"] == "R-011", f"item add reused or misnumbered archived ID: {added_it}")
            # decision add assigns D-001 alongside legacy ID-less decisions
            added_dec = json.loads(run_script(
                lroot, "workbench.py", "decision", "add",
                "--title", "New decision alongside legacy ones", "--point", "Keep UTC in export",
                "--via", "meeting follow-up",
            ))
            check(added_dec["record_id"] == "D-001", f"decision add ID wrong in legacy workspace: {added_dec}")
            # legacy unsectioned preferences read into general, schedule updates in-place, new section appends cleanly
            prefs = json.loads(run_script(lroot, "workbench.py", "preference", "list"))
            check(len(prefs["general"]) == 2, f"Legacy unsectioned preferences not mapped to general: {prefs}")
            run_script(lroot, "workbench.py", "preference", "set-schedule", "--value", "workdays 09:30")
            run_script(lroot, "workbench.py", "preference", "add", "--section", "voice", "--text", "Keep replies short")
            pref_body = (lroot / "memory/preferences.md").read_text(encoding="utf-8")
            check(pref_body.count("Morning brief schedule:") == 1 and "workdays 09:30" in pref_body
                  and "Skip all-hands FYI pings" in pref_body and "## Writing voice" in pref_body,
                  f"Legacy preferences corrupted:\n{pref_body}")
            # Dashboard HTTP server reads and mutates legacy ID-less decision & restores archived legacy R-010
            port = _free_port_pair()
            server = subprocess.Popen(
                [sys.executable, str(SCRIPTS / "dashboard-server.py"), "--root", str(lroot), "--port", str(port)],
                cwd=lroot, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            )
            try:
                for _ in range(200):
                    try:
                        if _http(port, "/data")[0] == 200:
                            break
                    except OSError:
                        pass
                    time.sleep(0.05)
                code, raw_data, _ = _http(port, "/data")
                check(code == 200, f"Legacy dashboard /data returned {code}")
                d_json = json.loads(raw_data)
                check(any(d["title"] == "Legacy convention without ID" and d["record_id"] == "" for d in d_json["decisions"]),
                      "Legacy decision missing from /data")
                # Mark legacy ID-less decision In design via legacy src::date · title key
                code, upd_body, _ = _http(
                    port, "/update",
                    {"kind": "decision", "id": "memory::2026-10-15 · Legacy convention without ID", "action": "done"},
                )
                check(code == 200, f"Legacy decision /update failed: {code} {upd_body[:200]}")
                # Reopen archived legacy R-010 via dashboard server (restores from memory/archive/)
                code, reopen_body, _ = _http(port, "/update", {"kind": "item", "id": "R-010", "action": "reopen"})
                check(code == 200, f"Legacy archived item restore failed: {code} {reopen_body[:200]}")
                reopened_data = json.loads(reopen_body)["data"]
                r10 = next(it for it in reopened_data["items"] if it["id"] == "R-010")
                check(r10["status"] == "Open" and not r10["archived"], f"R-010 not restored: {r10}")
            finally:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
            post_errs = lint.lint_workspace(lroot)
            check(not post_errs, f"Legacy workspace failed lint after updates: {post_errs}")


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
            check_history(root)
            check_source_access(root)
            check_legacy_access(root)
            check_requirement_boards(root)
            check_dashboard_backend(root)
            check_studio(root)
            check_proto_verify(root)
            check_map_engine(root)
            check_memory_cli(root)
            check_legacy_memory_compat()
            check_drafts(root)
            with step("Prototype behavior, asset freshness and decision traceability"):
                subprocess.run([sys.executable, str(SCRIPTS / "design_checks_test.py")], cwd=root,
                               check=True, timeout=180)
            with step("Related decisions, rule impact and post-launch evidence"):
                subprocess.run([sys.executable, str(SCRIPTS / "decision_evidence_test.py")], cwd=root,
                               check=True, timeout=90)
            with step("Morning brief scan, record replay, board failure and source recovery"):
                subprocess.run([sys.executable, str(SCRIPTS / "brief_test.py")], cwd=root,
                               check=True, timeout=90)
    except Exception as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    print(f"All self-checks passed in {monotonic() - started:.2f}s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
