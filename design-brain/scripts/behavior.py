"""Observable prototype outcomes, keyed to the tested files and optional stable decision IDs."""
import hashlib
import json
import re

import studio
from asset_health import fingerprint

CONTROL = re.compile(r"[a-zA-Z0-9_-]{1,100}")
RESULT_FILE = "behavior-results.json"
CHECK_FILE = "behavior-checks.json"


def signature(folder, stage):
    return hashlib.sha256(json.dumps(fingerprint(folder, stage), sort_keys=True).encode()).hexdigest()


def cases(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("Provide at least one behavior case.")
    seen = set()
    for case in data:
        if not isinstance(case, dict) or not CONTROL.fullmatch(case.get("id", "")) or case["id"] in seen:
            raise ValueError("Each case needs a unique ID.")
        seen.add(case["id"])
        if "decision" in case and not re.fullmatch(r"D-\d{3,}", case["decision"]):
            raise ValueError("Use a stable decision ID or omit it.")
        if (not studio.SCENARIO_ID_RE.fullmatch(case["scenario"]) or case["state"] not in studio.STATES
                or not isinstance(case["steps"], list) or not case["steps"]):
            raise ValueError("Provide a scenario, state and explicit steps.")
        for step in case["steps"]:
            if not isinstance(step, dict) or not CONTROL.fullmatch(step["id"]):
                raise ValueError("Each action needs a stable data-db-id.")
            if set(step) == {"id", "click"} and step["click"] is True:
                continue
            if not (set(step) in ({"id", "expect"}, {"id", "fill"}) and
                    isinstance(step.get("expect", step.get("fill")), str)):
                raise ValueError("Use click, fill or expect per step.")
        if "expect" not in case["steps"][-1] or all("expect" in step for step in case["steps"]):
            raise ValueError("End the interaction with an observable outcome.")
    return data


def execute(page, spec, chrome, render, report, *, record=False):
    folder = page.parent.parent
    hi = page.parent.name == "prototype-hifi"
    pages = {"lofi": folder / "prototype-lofi/index.html", "hifi": page} if hi else {"lofi": page}
    if record and (spec.resolve() != folder / CHECK_FILE or page != folder / page.parent.name / "index.html"
                   or page.parent.name not in ("prototype-lofi", "prototype-hifi")):
        raise ValueError("Record only the requirement's behavior-checks.json and standard prototype files.")
    tests = cases(spec)
    plan = hashlib.sha256(spec.read_bytes()).hexdigest()
    results = {"plan": plan, "stages": {}}
    runner = (studio.RUNTIME / "behavior.js").read_text(encoding="utf-8")
    for stage, path in pages.items():
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing {stage} prototype.")
        meta = studio.find_meta(path.read_text(encoding="utf-8"))
        issues = studio.validate_meta(meta, "prototype")
        if issues:
            raise ValueError("; ".join(issues))
        entry = {"signature": signature(folder, stage), "cases": []}
        results["stages"][stage] = entry
        for case in tests:
            js = runner.replace("/*__CASE__*/null", json.dumps(case).replace("<", "\\u003c"))
            result = render(path, chrome, runner="<script>" + js + "</script>")
            error = result.get("failed") or result.get("error")
            observations = result.get("observations", [])
            expected = [(s["id"], s["expect"]) for s in case["steps"] if "expect" in s]
            if not error and [(row["control"], row["actual"]) for row in observations] != expected:
                error = "Missing or inconsistent observations"
            if error:
                report.error("behavior", f"{case['id']} ({stage}): {error}")
            control = next(step["id"] for step in case["steps"] if "click" in step or "fill" in step)
            entry["cases"].append({"id": case["id"], "scenario": case["scenario"], "control": control,
                                   "decision": case.get("decision", ""), "state": case["state"],
                                   "observations": observations, "ok": not error, "error": error or ""})
        if signature(folder, stage) != entry["signature"]:
            raise ValueError(f"{stage} changed during verification. Run again.")
    report.ran.append("behavior")
    if record:
        from wb_records import _write, workspace_lock
        if hashlib.sha256(spec.read_bytes()).hexdigest() != plan:
            raise ValueError("Behavior checks changed while running.")
        root = next((p.parent for p in folder.parents if p.name == "workspaces"), folder)
        with workspace_lock(str(root)):
            _write(str(folder / RESULT_FILE), json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    return results


def evidence(folder, versions):
    """Join only the active check plan to its receipts. Changed content invalidates an earlier pass."""
    path = folder / CHECK_FILE
    saved = folder / RESULT_FILE
    if not path.is_file() or path.is_symlink() or saved.is_symlink():
        return []
    try:
        plan = cases(path)
        receipts = json.loads(saved.read_text(encoding="utf-8")) if saved.is_file() else {}
        current = receipts.get("plan") == hashlib.sha256(path.read_bytes()).hexdigest()
        rows = []
        for stage in ("lofi", "hifi"):
            entry = receipts.get("stages", {}).get(stage, {})
            valid = current and entry.get("signature") == signature(folder, stage)
            by_id = {c["id"]: c for c in entry.get("cases", [])}
            for case in plan:
                old = by_id.get(case["id"], {})
                status = "unchecked"
                actual = ""
                if valid and old:
                    expected = [(s["id"], s["expect"]) for s in case["steps"] if "expect" in s]
                    observed = [(r["control"], r["actual"]) for r in old["observations"]]
                    status = "verified" if old.get("ok") is True and expected == observed else "failed"
                    actual = observed[-1][1] if observed else ""
                control = next(s["id"] for s in case["steps"] if "click" in s or "fill" in s)
                rows.append({"decision": case.get("decision", ""), "case": case["id"], "control": control,
                             "scenario": case["scenario"], "state": case["state"], "stage": stage,
                             "version": versions.get(stage, ""), "status": status, "actual": actual})
        return rows
    except (ValueError, AttributeError, KeyError, TypeError, OSError):
        return []
