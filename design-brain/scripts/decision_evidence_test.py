"""Exercise peer matching and evidence boundaries in an isolated designer workspace."""
from pathlib import Path
import json
import os
import tempfile


def run(root):
    from selftest import run_script, seed_verified_fixture
    import board
    import decision_evidence as evidence
    import workbench as wb

    run_script(root, "workspace.py", "init")

    def add(name, value, scope="Managers / weekly", exception="", index=True):
        folder = root / "workspaces" / wb.new_requirement(name, "Analytics", "")
        rid = wb._folder_requirement(name)["id"]
        decision = wb.add_decision("Sampling coverage", requirement=rid, points=[value],
                                   decided_by="Metric owner", source="https://example.org/" + name.split()[0])
        ref = decision["record_id"]
        if index:
            rule = dict(decision=ref, kind="rule", channel="supplied", key="sampling.denominator", scope=scope, value=value)
            if exception:
                rule["exception"] = exception
            assert evidence.record(rid, rule)["added"]
            assert not evidence.record(rid, rule)["added"]
        return rid, ref, folder

    current, ref, folder = add("Weekly coverage", "Eligible calls")
    peer, conflicting, other = add("Agent report", "All calls")
    _, older, _ = add("Old report", "Connected calls")
    wb.overturn_decision(older, reason="Dropped because it omitted eligible calls")
    add("Queue report", "All calls", scope="Agents / daily")
    add("Legacy report", "All calls", exception="Contract requires this denominator")
    add("Unrelated report", "All sessions", index=False)
    add("Team report", "Eligible calls")
    unlinked = wb.new_requirement("Rollup", "Analytics", "")
    (root / "workspaces" / unlinked / "handoff-spec.md").write_text(f"Use {ref}. Ignore {ref}0.")
    (other / "ux-flow.md").write_text(f"Use {conflicting}.")
    (other / "handoff-spec.md").write_text("Verify the denominator.")
    for stage in ("lofi", "hifi"):
        directory = folder / f"prototype-{stage}"
        directory.mkdir()
        (directory / "index.html").write_text("Sample")
    seed_verified_fixture(current, ref)
    receipts = folder / "behavior-results.json"
    data = json.loads(receipts.read_text())
    del data["stages"]["hifi"]
    receipts.write_text(json.dumps(data))

    def read():
        return evidence.lookup(board.build_data()["requirements"], current, "")

    result = read()
    d, = result["decisions"]
    assert d["owner"] == "Metric owner" and d["product"] == "unchecked" and d["observations"] == []
    assert d["stages"] == {"lofi": "verified", "hifi": "unchecked"}, d
    assert result["dependencies"][0]["assets"] == ["handoff-spec.md"]
    matches = {m["comparisons"][0]["relation"]: m for m in result["matches"]}
    assert len(result["matches"]) == 6 and set(matches) == {
        "historical", "conflict", "exception", "shared", "different scope", "related"}, matches
    assert "omitted eligible" in str(matches["historical"])
    assert matches["conflict"]["record"]["assets"] == ["ux-flow.md"]
    assert matches["conflict"]["comparisons"][0]["recheck"] == ["handoff-spec.md"]
    print("PASS comparable rules, exceptions, shared definitions, rejected designs and dependencies")

    def snapshot():
        return {p: p.read_bytes() for p in other.rglob("*") if p.is_file()}
    before = snapshot()
    observation = dict(kind="observation", decision=ref, when="2026-12-10", conditions="Weekly pilot",
                       channel="supplied", hypothesis="Fewer mistakes", source="Pilot feedback",
                       signal="supports", finding="Fewer corrections reported")
    run_script(root, "workbench.py", "experience", "--requirement", current, "--record",
               input_text=json.dumps(observation))
    contrary = dict(observation, channel="data", signal="challenges", finding="Correction rate increased",
                    source="Aggregate comparison", conditions="Daily users")
    assert evidence.record(current, contrary)["added"]
    assert not evidence.record(current, contrary)["added"]
    row = read()["decisions"][0]
    assert len(row["observations"]) == 2 and row["product"] == "unchecked"
    assert row["stages"] == d["stages"]
    result = json.loads(run_script(root, "workbench.py", "experience", "--requirement", peer, "--query", "sampling"))
    assert "Correction rate increased" in str(result)
    board.write_page()
    assert json.loads(run_script(root, "asset_health.py", "--requirement", current))["delivery"][0]["stages"] == d["stages"]
    from selftest import proto_verify_module
    pv = proto_verify_module()
    if pv.find_chrome():
        script = """<script>
        addEventListener("load", () => setTimeout(() => {
          const result = document.createElement("pre");
          result.id = "db-render-result";
          try {
            for (const language of ["zh", "en"]) {
              document.querySelector("[data-language="+language+"]").click();
              location.hash="#/req/RID"; route();
              const panel = document.querySelector(".ev-panel");
              panel.querySelector("summary").click();
              const text = panel.innerText;
              for (const expected of [language === "zh" ? "规则冲突" : "Rule conflicts", "All calls",
                   "Eligible calls", "Fewer corrections reported", "Correction rate increased"]) {
                if (!text.includes(expected)) throw Error(expected);
              }
              panel.querySelector("[data-req='PEER']").click(); route();
              if (document.querySelector(".pg-title h1").textContent !== "Agent report") throw Error("Peer link");
            }
            result.textContent = '{"ok":true}';
          } catch(e) {result.textContent = JSON.stringify({failed:e.stack});}
          document.body.append(result);
        },100));</script>""".replace("RID", current).replace("PEER", peer)
        rendered = pv.run_audit(root / "dashboard.html", pv.find_chrome(), runner=script)
        assert rendered.get("ok"), rendered
        print("PASS bilingual delivery detail, conflict comparison and peer navigation")
    wb.set_capability("Online data", "Off", current)
    assert "Correction rate increased" not in str(read())
    try:
        evidence.record(current, contrary)
    except ValueError:
        pass
    else:
        raise AssertionError("A disabled channel was accepted")
    wb.update_decision(ref, impact="Denominator changed")
    changed = read()
    assert changed["decisions"][0]["stale"] and "conflict" not in [
        link["relation"] for m in changed["matches"] for link in m["comparisons"]]
    assert changed["decisions"][0]["observations"][0]["previous"]
    assert snapshot() == before
    (folder / evidence.FILE).write_text("[] malformed")
    assert read()["evidence_gap"]
    print("PASS Lo-fi only, unknown live outcome, opposed findings, scope changes and local-only writes")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        os.environ["DESIGN_BRAIN_WORKSPACE"] = str(root)
        run(root)
