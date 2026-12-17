"""Synthetic local regression cases. All writes live in an isolated workspace."""
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch


def run(root):
    import brief
    import brief_boards
    import board
    import workbench as wb
    from selftest import run_script
    run_script(root, "workspace.py", "init")
    wb.set_profile("Name", "Test Designer")
    folder = root / "workspaces" / wb.new_requirement("Sales", "Analytics", "")
    rid = wb._folder_requirement("Sales")["id"]
    path = folder / "discovery.md"
    status = folder / "status.md"
    now = datetime.now().replace(second=0, microsecond=0)
    path.write_text("one")
    def scan():
        return brief.prepare(now=now)
    def accept(result, note="Discover"):
        return brief.progress({"scan": result["scan"], "reviewed": {rid: note}})["written"]
    first = scan()
    assert first["changes"][0]["added"] and first["repair"] is not None
    assert accept(first) == [rid] and accept(first) == []
    assert status.read_text().count("Design progress:") == 1
    assert scan()["repair"] is None and not scan()["changes"]
    path.write_text("two")
    second = scan()
    path.write_text("new")
    assert second["changes"][0]["modified"] and accept(second, "Second") == [rid]
    assert scan()["changes"][0]["modified"]
    with patch("brief._stamp", side_effect=lambda p: (_ for _ in ()).throw(PermissionError(13, "Denied", str(p)))
               if Path(p) == path else actual_stamp(p)):
        denied = scan()
        assert denied["gaps"] and not accept(denied)
    assert accept(scan(), {"summary": "Third", "situation": "Awaiting review."}) == [rid]
    assert wb._folder_requirement(rid)["situation"] == "Awaiting review."
    path.unlink()
    deleted = scan()
    assert deleted["changes"][0]["deleted"] and accept(deleted, "Deleted") == [rid]
    status.write_text(status.read_text() + "- 2026-01-01 · other · bookkeeping\n")
    assert not scan()["changes"]
    print("PASS added, same-day edits, in-flight edit, inaccessible, deleted and record-only changes")
    source = "https://example.org/meeting/1"
    item = wb.add_item("reply", "Share report", source=source, requirement=rid, via="meeting follow-up")
    duplicate = wb.add_item("reply", "Share report", source=source, requirement=rid, via="morning brief")
    assert item["id"] == duplicate["id"] and duplicate["existing"]
    dec = wb.add_decision("Export selection", points=["Keep filters"], source=source, requirement=rid)
    assert wb.add_decision("Export selection", points=["Keep filters"], source=source, requirement=rid)["existing"]
    try:
        wb.add_decision("Export selection", points=["Drop filters"], source=source, requirement=rid)
    except ValueError:
        pass
    else:
        raise AssertionError("Conflict silently accepted")
    lookup = brief.prepare("items", query=source)
    assert len(lookup["evidence"]) == 2 and lookup["matches"][0]["id"] == rid
    assert lookup["evidence"][1]["points"] == ["Keep filters"]
    assert len(brief.prepare("items", query="Sales")["evidence"]) == 2
    work = {"source":"meeting", "target":source, "start":"2026-01-01T00:00Z","end":"2026-01-02T00:00Z"}
    reply = {**work, "end":"2026-01-03T00:00Z"}
    request = {**work, "source":"chat"}
    plan = brief.requests({"checked":[{**work, "status":"ok"}, {**request, "status":"failed"}],
                          "requests":[work, work, reply, request, request]})
    assert plan == [reply, request], plan
    meeting = root / "records/meetings.md"
    meeting.write_text(meeting.read_text() + f"| Sprint review | Reports | Designer | {rid} | Check filters |\n")
    assert rid in brief.prepare("items", query="Sprint review")["meetings"][0]
    print("PASS five proposed source reads reduced to two, retaining new replies and failed sources")
    wb.check_items([item["id"]])
    wb.update_decision(dec["record_id"], checked=True)
    assert not scan()["recheck"]
    assert len(brief.prepare("items", now=now+timedelta(days=4))["recheck"]) == 2
    assert len(brief.prepare("items", now=now, activity=[rid])["recheck"]) == 2
    print("PASS replayed meeting, conflicting decision, fresh activity and three-day recheck")
    quiet = scan()
    today = {"coverage":{"checked":"Calendar, meetings, docs","not_covered":"Chat"},
             "not_retrieved":["Chat failed"], "meetings":[{"time":"09:00","meeting":"Review","prep":"Check scope"}]}
    brief.publish({"scan":quiet["scan"], "complete":["meetings","docs","other"], "today":today})
    saved = Path(wb.ROOT, "memory/today.md").read_bytes()
    state = brief.STATE.read_bytes()
    rendered = board.parse_today()["body"]
    assert "Review" in rendered and "Check scope" in rendered and "Chat failed" in rendered
    assert "Nothing needs special attention" in rendered
    for mode in ["items", "boards"]:
        run_script(root, "brief.py", "prepare", "--mode", mode)
    assert state == brief.STATE.read_bytes() and saved == Path(wb.ROOT, "memory/today.md").read_bytes()
    retry = brief.prepare(now=now+timedelta(hours=1))
    assert retry["windows"]["chat"] == quiet["windows"]["chat"]
    assert retry["windows"]["docs"] == quiet["through"]
    brief.publish({"scan":retry["scan"], "complete":list(brief.SOURCES),
                   "today":{"coverage":{"checked":"All"},"top_items":["Reply re export", "Reply re export"]}})
    assert board.parse_today()["body"].count("Reply re export") == 1
    assert scan()["windows"]["chat"] == retry["through"]
    assert source not in brief.STATE.read_text()
    pending = scan()
    four = {"coverage": {"checked": "All"}, "generated": "2026-12-01 09:00",
            "top_items": ["Review", "Review", "Handoff", "Test", "Resolve access"]}
    def send(today):
        brief.publish({"scan":pending["scan"], "complete":list(brief.SOURCES), "today":today})
    urgent = dict(four, fourth_due="2026-12-01", fourth_reason="Review access expires at noon")
    for invalid in (four, dict(urgent, fourth_due="2026-12-02"),
                    dict(urgent, top_items=four["top_items"] + ["Another"])):
        try:
            send(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid fourth priority was accepted")
    send(urgent)
    body = board.parse_today()["body"]
    assert "4. Resolve access" in body and "## Why today" in body and "expires at noon" in body
    assert wb.write_today({"coverage":{"checked":"All"}})["top_items"] == 0
    print("PASS same-day exceptions, deduplication, quiet and overloaded briefs")
    print("PASS standalone modes, partial failure and independent recovery windows")
    def source_row(product, owner="A", designer="Test Designer", version=""):
        return {"product":product, "board":"https://example.org/"+product, "version":version, "status":"ok",
                "rows":[{"columns":{"Name":"Sales" if product=="Analytics" else "Calls", "Owner":owner,
                                    "Month of Delivery":"2027-03","Designer":designer,"Design needed":"Yes"}}]}
    def boards(*sources):
        return brief_boards.sync({"boards":list(sources)})
    a, b = source_row("Analytics", version="r1"), source_row("Voice")
    assert len(boards(a,b)["changes"]) == 2
    failed = {"product":"Voice","status":"failed"}
    reuse = {**a, "status":"unchanged"}
    assert boards(reuse,failed)["reused"] == ["Analytics"]
    assert boards({**reuse,"version":""},failed)["gaps"] == ["Analytics","Voice"]
    snapshot = root / "records/roadmap-snapshot.md"
    original = snapshot.read_text()
    snapshot.write_text(original.replace("Sales", "Manual change"))
    assert "Analytics" in boards(reuse, failed)["gaps"]
    snapshot.write_text(original)
    updated = source_row("Analytics","B")
    result = boards(updated,failed)
    assert result["gaps"] == ["Voice"] and len(wb.parse_snapshot()[0]) == 2
    assert "Owner: B" in status.read_text() and "Owner: A → B" in status.read_text()
    assert not boards(updated,b)["changes"] and status.read_text().count("Owner: A → B") == 1
    assert boards(source_row("Analytics","B","Someone else"),b)["changes"][0]["event"].startswith("reassigned")
    assert "Column: In progress" in status.read_text() and "NI-" not in status.read_text()
    assert not scan()["changes"]
    print("PASS board failure preservation, trusted revisions, transfer and no duplicate updates")
    wb.overturn_decision(dec["record_id"], by="PM", reason="Now export all rows")
    previous = brief.prepare("items", query=source)["evidence"][1]
    assert "Overturned" in previous["status"] and "Now export all rows" in previous["latest"][0]
    assert previous["points"] == ["Keep filters"]
    print("PASS superseding reply and original decision remain available together")
    imported = root / "workspaces/Reporting/Legacy"
    imported.mkdir(parents=True)
    (imported / "status.md").write_text("# Imported\n- Column: Waiting\n")
    assert scan()["repair"][0] == 1
    assert scan()["repair"] is None
    print("PASS imported legacy records and quiet-day repair skipping")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        os.environ["DESIGN_BRAIN_WORKSPACE"] = str(base)
        import brief
        actual_stamp = brief._stamp
        run(base)
