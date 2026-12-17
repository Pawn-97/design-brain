"""Round-trip behavior and handoff checks in a small workspace with two real prototypes."""
from pathlib import Path
import json
import os
import sys
import tempfile

def run(root):
    from selftest import run_script
    import history
    import workbench as wb
    import board
    run_script(root, "workspace.py", "init")
    folder = root / "workspaces" / wb.new_requirement("Export", "Analytics", "")
    rid = wb._folder_requirement("Export")["id"]
    lo, hi = [folder / ("prototype-" + k) / "index.html" for k in ("lofi", "hifi")]
    for page in [lo, hi]:
        page.parent.mkdir()
        page.write_text("Export all", encoding="utf-8")

    def health():
        return json.loads(run_script(root, "asset_health.py", "--requirement", rid))

    assert health()["state"] == "unchecked"
    if history.git_available():
        def snap(stage, **kwargs):
            history.snapshot(str(root), rid, stage=stage, trigger="designer", summary="Export change", **kwargs)
        snap("hifi")
        assert health()["state"] == "no_known_gap"
        (folder / "notes.md").write_text("unrelated")
        snap("research")
        assert not health()["reasons"]
        lo.touch()
        assert not health()["reasons"]
        lo.write_text("Export selection")
        assert health()["reasons"][0]["to"] == "hifi"
        snap("lofi", affects=["prototype-lofi/index.html"])
        assert health()["reasons"][0]["affected"] == ["prototype-lofi/index.html"]
        hi.write_text("Export selection")
        snap("hifi")
        assert not health()["reasons"]
        lo.write_text("Export selection (12)")
        snap("lofi")
        assert health()["reasons"]
        snap("hifi", confirmed=["prototype-hifi/index.html"])
        assert not health()["reasons"] and health()["figma"] == "unchecked"
        print("PASS draft vs formal, unrelated file, timestamps, stale Hi-fi, resync, explicit confirmation")
    import studio
    import subprocess
    import importlib.util
    spec = importlib.util.spec_from_file_location("pv", Path(__file__).with_name("proto-verify.py"))
    pv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pv)
    if not pv.find_chrome():
        print("SKIP browser behavior check (no Chrome)")
        return
    dec = wb.add_decision("Export filtered rows", requirement=rid, points=["Only export visible rows"],
                          source="https://example.org/decision")
    meta = {"version": 1, "jobs": [{"id":"J1","priority":"Must","story":"Export rows."}],
            "states":["state:normal","state:error"], "scenarios":[{"id":"export","label":"Export"}]}
    def make(path, count, tag):
        page = f"""<!doctype html><html><head><title>Export</title></head><body>
        <main id="product-canvas"><{tag} data-db-id="submit" onclick="document.querySelector('output').innerText=document.documentElement.dataset.dbState==='error'?'Export failed':'{count} rows'">Export</{tag}>
        <button data-db-id="retry" onclick="document.querySelector('output').innerText='{count} rows'">Retry</button>
        <output data-db-id="result">Waiting</output></main>
        <script type="application/json" id="db-meta">{json.dumps(meta)}</script></body></html>"""
        path.write_text(studio.inject(page, {"kind":"prototype","file":studio.default_source(path)}),encoding="utf-8")
    make(lo, 12, "button")
    make(hi, 800, "button")
    plan = folder / "behavior-checks.json"
    case = {"id":"export-selection", "scenario":"export", "decision":dec["record_id"], "state":"normal",
            "steps":[{"id":"submit","click":True},{"id":"result","expect":"12 rows"}]}
    plan.write_text(json.dumps([case]))
    def verify(*args, target=hi):
        command = [sys.executable, str(Path(__file__).with_name("proto-verify.py")), "--input", str(target), "--json"]
        res = subprocess.run(command+list(args),capture_output=True, text=True, timeout=90)
        assert res.returncode in (0,1), res.stderr
        return json.loads(res.stdout)
    options = ["--behavior", str(plan), "--record-behavior"]
    plain = verify()
    assert plain["behavior"]["status"] == "not run" and plain["ok"], plain
    mismatch = verify(*options)
    assert mismatch["behavior"]["status"] == "failed" and "800 rows" in str(mismatch["findings"]), mismatch
    assert mismatch["behavior"]["evidence"]["stages"]["lofi"]["cases"][0]["ok"]
    make(hi, 12, "button")
    hi.write_text(hi.read_text().replace('<button data-db-id="submit"', '<button style="padding:10px" data-db-id="submit"'))
    retry = {"id":"export-retry", "scenario":"export", "state":"error",
             "steps":[{"id":"submit","click":True},{"id":"result","expect":"Export failed"},
                      {"id":"retry","click":True},{"id":"result","expect":"12 rows"}]}
    plan.write_text(json.dumps([case, retry]))
    matched = verify(*options)
    assert matched["ok"] and matched["behavior"]["status"] == "passed", matched
    observed = matched["behavior"]["evidence"]["stages"]["hifi"]["cases"][1]["observations"]
    assert [o["actual"] for o in observed] == ["Export failed", "12 rows"]
    print("PASS visible failure and retry on both prototypes")
    extra = {"id": "retry-failures", "scenario": "export", "state": "custom-partial-success",
             "steps": [{"id": "retry", "key": "Enter"}, {"id": "result", "expect": "2 retried"}]}
    before = lo.read_text()
    meta["states"].append("state:custom-partial-success")
    meta["stateLabels"] = {"custom-partial-success": "Partial success"}
    make(lo, 12, "button")
    lo.write_text(lo.read_text().replace('<button data-db-id="retry"', """<button data-db-id="retry"
      onkeydown="if(event.key==='Enter') document.querySelector('output').innerText='2 retried'" """))
    plan.write_text(json.dumps([case, retry, extra]))
    sample = verify("--render", "--behavior", str(plan), "--state", extra["state"], "--viewport", "390x844", target=lo)
    assert sample["ok"] and sample["behavior"]["status"] == "partial", sample
    assert [v["viewport"]["width"] for v in sample["audit"]["views"]] == [1280, 390]
    runs = sample["behavior"]["evidence"]["stages"]["lofi"]["cases"]
    assert len(runs) == 1 and runs[0]["views"][1]["observations"][0]["actual"] == "2 retried"
    assert not verify("--render", "--state", "unknown", target=lo)["ok"]
    lo.write_text(before.replace("height: window.innerHeight, contentWidth: vw", "contentWidth: vw"))
    legacy = verify("--render", target=lo)
    assert legacy["ok"] and legacy["audit"]["viewport"]["height"] == 800, legacy
    lo.write_text(before)
    meta["states"].pop()
    meta.pop("stateLabels")
    plan.write_text(json.dumps([case, retry]))
    print("PASS business state, keyboard handler, narrow viewport and scoped preview")
    check_closure(root, wb, make, verify)
    if history.git_available():
        snap("hifi")
        matches = next(row for row in board.build_data()["decisions"] if row["record_id"] == dec["record_id"])
        assert len(matches["checks"]) == 2
        assert all(c["status"] == "verified" and c["version"].startswith("v") and c["control"] == "submit"
                   for c in matches["checks"])
        # A real dashboard must open both directions of the relationship, in each language.
        status = folder / "status.md"
        status.write_text(status.read_text() + "- 2026-12-01 · demo · New input: NI-003 · zoom · Earlier message https://example.org/decision\n")
        data = board.write_page()
        row = next(r for r in data["requirements"] if r["record_id"] == rid)
        assert row["legacy_inputs"][0]["related"]["id"] == dec["id"]
        script = """<script>
        addEventListener('load', () => setTimeout(() => {
          const send = value => {
            const result = document.createElement('pre');
            result.id = 'db-render-result';
            result.textContent = JSON.stringify(value);
            document.body.append(result);
          };
          const click = selector => {
            const target = document.querySelector(selector);
            if (!target) throw Error(selector);
            target.click();
          };
          const verify = text => {
            if (!document.body.innerText.includes(text)) throw Error('Missing ' + text);
          };
          try {
            for (const lang of ['en', 'zh']) {
              click('[data-language='+lang+']');
              location.hash='#/req/RID'; route();
              click('[data-tab=process]');
              verify(lang==='en' ? 'Earlier inputs · read only' : '旧版未处理记录 · 只读');
              verify('Earlier message');
              click('[data-tab=info]');
              verify(lang==='en' ? 'Source access' : '来源访问权限');
              if (document.querySelector('[data-scope],[data-cap],[data-ignore],.ni-dot')) throw Error('obsolete UI');
              click('[data-tab=process]');
              click('[data-stage=lofi]');
              click('#reader-body [data-open-dec]');
              verify('12 rows');
              verify(lang==='en' ? 'Outcome verified' : '操作结果已验证');
              if (!document.querySelector('a[href*="control=submit"]')) throw Error('No control link');
              closeView();
              location.hash='#/settings'; route();
              if (document.querySelectorAll('[data-conn]').length!==2) throw Error('Access settings');
            }
            send({ok:true});
          } catch(e) {send({failed:e.stack});}
        },100));
        </script>""".replace("RID", rid)
        rendered = pv.run_audit(root / "dashboard.html", pv.find_chrome(), runner=script)
        assert rendered.get("ok"), rendered
        print("PASS bilingual dashboard, historical references and decision-to-control navigation")
        hi.write_text(hi.read_text().replace('data-db-id="submit"', 'data-db-id="renamed"'))
        assert [c["status"] for c in health()["checks"] if c["decision"]] == ["verified", "unchecked"]
        wb.overturn_decision(dec["record_id"], reason="New requirements")
        assert [c["status"] for c in health()["checks"] if c["decision"]] == ["recheck", "unchecked"]
        assert any(row["status"].startswith("Overturned") and row["points"] == ["Only export visible rows"]
                   for row in board.build_data()["decisions"])
        print("PASS version and decision links, changed control invalidation, original reason retained")
    print("PASS observable 12 versus 800, changed styling, unrun status and linked controls")
    # A prose-only flow must exercise the same browser runner without a placeholder job.
    import behavior
    meta.pop("jobs")
    rule = {"id": "scope", "label": "Export filtered rows", "expected": "12 rows",
            "source": "ux-flow.md / Export"}
    meta["requirements"] = [rule, {"id": "pending", "label": "Member access", "source": "Open questions"}]
    (folder / "ux-flow.md").write_text("Export only the 12 filtered rows. Member access is undecided.")
    linked = dict(case, requirement="scope")
    linked.pop("decision")  # the previous decision was superseded
    for bad in ("missing", "pending"):
        try:
            behavior.check_links(meta, [dict(linked, requirement=bad)], "lofi")
        except ValueError:
            continue
        raise AssertionError(f"Accepted a case for {bad}")
    plan.write_text(json.dumps([linked]))
    make(lo, 12, "button")
    make(hi, 800, "button")
    failed = verify(*options)
    assert failed["behavior"]["status"] == "failed" and "800 rows" in str(failed["findings"]), failed
    statuses = {(r["stage"], r["id"]): r["status"] for r in failed["requirements"]}
    assert statuses["hifi", "scope"] == "failed" and statuses["lofi", "scope"] == "verified"
    assert statuses["hifi", "pending"] == "missing criterion"
    make(hi, 12, "button")
    assert verify(*options)["behavior"]["status"] == "partial"
    assert [(c["requirement"], c["status"]) for c in health()["checks"]] == [("scope", "verified")] * 2
    plan.write_text(json.dumps([linked]).replace("12 rows", "800 rows"))
    conflict = verify(*options)
    assert not conflict["ok"] and "conflicts" in str(conflict["findings"]), conflict
    assert [c["status"] for c in health()["checks"]] == ["unchecked", "unchecked"]
    print("PASS rule-only outcomes, missing criteria, scenario evidence and changed expectations")

    discovery = folder / "discovery.md"
    scope = "Supervisors can export all 800 rows."
    access = "| Member | Undecided |"
    discovery.write_text(scope + "\n\n" + access)
    flow = folder / "ux-flow.md"
    flow.write_text(scope)
    rule.update(expected="800 rows", label="Export report", source="discovery.md / Supervisor scope")
    make(lo, 800, "button")
    make(hi, 800, "button")
    for name in ("requirement-map.html", "review-lofi.md", "handoff-spec.md"):
        (folder / name).write_text(scope)
    assert verify(*options)["behavior"]["status"] == "partial"
    receipt = folder / "behavior-results.json"
    original = receipt.read_bytes()
    assert scope.encode() not in original
    if history.git_available():
        snap("hifi")
        baseline = health()["versions"]["hifi"]
        assert not health()["source_gaps"]
    assert [r["status"] for r in health()["requirements"]] == ["verified", "missing criterion"] * 2
    legacy = json.loads(original)
    del legacy["sources"]
    receipt.write_text(json.dumps(legacy))
    assert all(c["status"] == "recheck" for c in health()["checks"])
    receipt.write_bytes(original)
    discovery.write_text(access + "\n\n" + scope)
    moved = health()
    assert [(c["requirement"], c["source"]) for c in moved["checks"]] == [("scope", rule["source"])] * 2
    assert all(c["status"] == "recheck" for c in moved["checks"])
    discovery.write_text(access + "\n\nSupervisors can only export the 12 filtered rows.")
    changed = health()
    assert changed["state"] == "review"
    assert [(c["status"], c["changed"], c["actual"]) for c in changed["checks"]] == [
        ("recheck", ["discovery.md"], "")] * 2
    assert [r["status"] for r in changed["requirements"]] == ["recheck", "missing criterion"] * 2
    assert receipt.read_bytes() == original
    assert [c["status"] for c in behavior.evidence(folder, {})] == ["recheck"] * 2
    if history.git_available():
        snap("research")
        assert {g["target"] for g in health()["source_gaps"]} == {
            "requirement-map.html", "ux-flow.md", "prototype-lofi/index.html", "prototype-hifi/index.html",
            "review-lofi.md", "handoff-spec.md"}
        (folder / "handoff-spec.md").write_text("Scope changed. Recheck prototypes.")
        snap("hifi", affects=["handoff-spec.md"])
        after = health()
        gaps = {g["target"]: g["baseline"] for g in after["source_gaps"]}
        assert "handoff-spec.md" not in gaps and gaps["prototype-hifi/index.html"] == baseline
        assert after["versions"]["hifi"] == baseline
        assert history.show(str(root), rid, baseline, "behavior-results.json") == original
        assert history.show(str(root), rid, baseline, "requirement-map.html").decode() == scope
        board.write_page()
        notice = """<script>
        addEventListener('load', () => setTimeout(() => {
          const messages = [];
          for (const lang of ['en', 'zh']) {
            document.querySelector('[data-language='+lang+']').click();
            location.hash='#/req/RID'; route();
            document.querySelector('[data-tab=process]').click();
            messages.push(document.body.innerText);
          }
          const pre = document.createElement('pre');
          pre.id = 'db-render-result';
          pre.textContent = JSON.stringify({ok: messages[0].includes("Recheck against current sources")
            && messages[1].includes("请对照当前依据重新验证")
            && messages.every(m => m.includes("discovery.md") && m.includes("export-selection"))});
          document.body.append(pre);
        }, 100));
        </script>""".replace("RID", rid)
        assert pv.run_audit(root / "dashboard.html", pv.find_chrome(), runner=notice).get("ok")
        snap("hifi", confirmed=["prototype-hifi/index.html"])
        confirmed = health()
        assert not any(g["target"] == "prototype-hifi/index.html" for g in confirmed["source_gaps"])
        assert [c["status"] for c in confirmed["checks"]] == ["recheck"] * 2
    discovery.unlink()
    assert [c["status"] for c in health()["checks"]] == ["recheck"] * 2
    print("PASS source change, reorder, missing and legacy evidence, bilingual warnings and separate handoff history")

    # Review an uninstrumented page with a separate copy and only one stage.
    import zipfile
    from urllib.parse import quote
    review_root = root / "workspaces" / wb.new_requirement("Reviewed", "Analytics", "")
    review_id = wb._folder_requirement("Reviewed")["id"]
    page = review_root / "review/prototype-lofi/index.html"
    page.parent.mkdir(parents=True)
    original = review_root / "prototype-lofi/index.html"
    original.parent.mkdir()
    rule.update(expected="12 rows", label="Filtered rows", source="discovery.md / Filtered export")
    make(page, 800, "button")
    original.write_text(studio.META_RE.sub("", studio.strip_block(page.read_text())))
    before = original.read_bytes()
    live = review_root / "discovery.md"
    live.write_text("Only the 12 selected rows.")
    (review_root / "ux-flow.md").write_text("Keep the filter.")
    review = page.parent.parent
    (review / "behavior-checks.json").write_text(json.dumps([linked]))
    result = verify("--behavior", str(review / "behavior-checks.json"), "--record-behavior", target=page)
    assert result["behavior"]["status"] == "failed", result
    def read_review():
        return json.loads(run_script(root, "asset_health.py", "--requirement", review_id))

    health_row = read_review()
    assert health_row["state"] == "review"
    assert [(c["status"], c["stage"]) for c in health_row["checks"]] == [("failed", "lofi")]
    assert health_row["checks"][0]["review_copy"].endswith("/review")
    assert health_row["requirements"][0]["status"] == "failed"
    assert original.read_bytes() == before
    original.write_bytes(before + b"\n<!-- updated -->")
    assert read_review()["checks"][0]["status"] == "recheck"
    original.write_bytes(before)
    live.write_text("All rows.")
    assert read_review()["checks"][0]["changed"] == ["discovery.md"]
    live.write_text("Only the 12 selected rows.")
    print("PASS Lo-fi review copy, original edits and source changes without Hi-fi")

    # Older workspaces may link an external review. Keep it scoped to explicit citations.
    external = root / "outputs/review example"
    review.rename(external)
    (external / "unrelated.png").write_bytes(b"not shared")
    (external / "report.txt").write_text("not shared")
    (external / "shot.png").write_bytes(b"screenshot")
    prefix = quote(Path(os.path.relpath(external, review_root)).as_posix())
    doc = review_root / "review-lofi.md"
    note = (f"[receipt]({prefix}/behavior-results.json)\n[plan]({prefix}/behavior-checks.json)\n"
            f"[prototype]({prefix}/prototype-lofi/index.html#check)\n![shot]({prefix}/shot.png)\n"
            f"`[ignored]({prefix}/unrelated.png)`\n[ignore]({prefix}/report.txt)\n")
    doc.write_text(note)
    assert read_review()["checks"][0]["status"] == "failed"
    package = Path(wb.export_requirement(review_id)["output"])
    with zipfile.ZipFile(package) as archive:
        names = {p.split("/", 1)[1] for p in archive.namelist()}
        assert {p for p in names if p.startswith("review/")} == {
            "review/behavior-results.json", "review/behavior-checks.json", "review/shot.png",
            "review/prototype-lofi/index.html"}
        text = archive.read(review_root.name + "/review-lofi.md").decode()
        assert "(review/prototype-lofi/index.html#check)" in text and "(review/shot.png)" in text
    assert doc.read_text() == note
    saved = package.read_bytes()
    (external / "shot.png").unlink()
    for linked_file in (False, True):
        if linked_file:
            (external / "shot.png").symlink_to(root / "personal/profile.md")
        try:
            wb.export_requirement(review_id)
        except ValueError:
            pass
        else:
            raise AssertionError("Missing or linked evidence exported.")
        assert package.read_bytes() == saved
    print("PASS scoped offline review links, URL fragments, unchanged originals and blocked symlinks")


def check_closure(root, wb, make, verify):
    folder = root / "workspaces" / wb.new_requirement("Tracked changes", "Analytics", "")
    rid = wb._folder_requirement("Tracked changes")["id"]
    decision = wb.add_decision("Count matching rows", requirement=rid, points=["Only matching rows"])
    ref = decision["record_id"]
    wb.import_feedback(rid, [{"source_type": "AI review", "source": "review-lofi.md#round-1", "summary": text}
                             for text in ("Fix counts", "Change action copy", "Other proposal")])
    lo, hi = [folder / f"prototype-{k}/index.html" for k in ("lofi", "hifi")]
    plan = folder / "behavior-checks.json"
    receipt = folder / "behavior-results.json"
    records = folder / "decisions.md"
    def rejected(fn):
        before = records.read_bytes()
        try:
            fn()
        except ValueError as exc:
            assert "Verify" in str(exc) or "Specify" in str(exc) or "No other target" in str(exc), exc
        else:
            raise AssertionError("Unverified change closed")
        assert records.read_bytes() == before
    def close(*ids):
        return wb.apply_pending_changes(rid, decision_ids=[ref], feedback_ids=list(ids), auto_version=["hifi"])
    manual = lambda: wb.resolve_feedback(rid, "FB-001", "Changed", "Hi-fi v2")
    rejected(manual)
    rejected(lambda: close("FB-001"))
    lo.parent.mkdir()
    hi.parent.mkdir()
    make(lo, 12, "button")
    make(hi, 800, "button")
    rejected(lambda: wb.apply_pending_changes(rid, feedback_ids=["FB-001"], version="Hi-fi v2"))
    rejected(lambda: wb.apply("decision", ref, "done"))
    rejected(lambda: wb.update_decision(ref, status="In design"))
    plan.write_text(json.dumps([
        {"id":"count", "feedback":"FB-001", "decision":ref, "scenario":"export", "state":"normal",
         "steps":[{"id":"submit","click":True}, {"id":"result","expect":"12 rows"}]},
        {"id":"copy", "feedback":"FB-002", "display":True, "scenario":"export", "state":"normal",
         "steps":[{"id":"submit","expect":"Export"}]}]))
    opts = ("--render", "--behavior", str(plan), "--record-behavior", "--target-only")
    assert not verify(*opts, target=hi)["ok"]
    rejected(lambda: close("FB-001", "FB-002"))
    rejected(manual)
    assert len(wb.pending_changes(rid)["feedback"]) == 3
    make(hi, 12, "button")
    assert verify(*opts[1:], target=hi)["ok"]
    rejected(manual)  # behavior without the rendered self-check
    res = verify(*opts, target=hi)
    assert res["ok"], res
    rejected(lambda: close("FB-001", "FB-003"))
    rejected(lambda: wb.apply_pending_changes(rid, feedback_ids=["FB-001"], auto_version=["lofi", "hifi"]))
    for path in (plan, hi, records, folder / "review-feedback.md", receipt):
        original = path.read_bytes()
        path.write_bytes(original + (b"!" if path == receipt else b" "))
        rejected(manual)
        path.write_bytes(original)
    original = receipt.read_bytes()
    data = json.loads(original)
    data["stages"]["hifi"]["cases"][0]["observations"][0]["actual"] = "800 rows"
    receipt.write_text(json.dumps(data))
    rejected(manual)
    receipt.write_bytes(original)
    result = close("FB-001", "FB-002")
    assert result["version"] == "Hi-fi v2" and result["verification"]["FB-001"] == {
        "lofi":"unchecked", "hifi":"verified"}, result
    assert wb.pending_changes(rid, only=["FB-001"])["verification"] == {"FB-001":result["verification"]["FB-001"]}
    assert [r["id"] for r in wb.pending_changes(rid)["feedback"]] == ["FB-003"]
    before = (records.read_bytes(), receipt.read_bytes())
    assert close("FB-001", "FB-002")["version"] == ""
    assert before == (records.read_bytes(), receipt.read_bytes())
    print("PASS tracked changes require current per-item rendered evidence, reject partial batches and replay safely")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        os.environ["DESIGN_BRAIN_WORKSPACE"] = str(root)
        run(root)
