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
    def verify(*args):
        command = [sys.executable, str(Path(__file__).with_name("proto-verify.py")), "--input", str(hi), "--json"]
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
        assert any(row["status"].startswith("Overturned") and row["points"] == ["Only export visible rows"]
                   for row in board.build_data()["decisions"])
        print("PASS version and decision links, changed control invalidation, original reason retained")
    print("PASS observable 12 versus 800, changed styling, unrun status and linked controls")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        os.environ["DESIGN_BRAIN_WORKSPACE"] = str(root)
        run(root)
