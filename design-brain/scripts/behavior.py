"""Observable prototype outcomes, keyed to the tested files and optional stable decision IDs."""
import hashlib
import json
import re

import studio
from asset_health import SOURCES, file_id, fingerprint, source_ids

CONTROL = re.compile(r"[a-zA-Z0-9_-]{1,100}")
RESULT_FILE = "behavior-results.json"
CHECK_FILE = "behavior-checks.json"


def signature(folder, stage):
    return hashlib.sha256(json.dumps(fingerprint(folder, stage), sort_keys=True).encode()).hexdigest()


def source_folder(folder):
    if folder.name == "review" and (folder.parent / "status.md").is_file():
        return folder.parent
    return folder


def cases(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("Provide at least one behavior case.")
    seen = set()
    for case in data:
        if not isinstance(case, dict) or not CONTROL.fullmatch(case.get("id", "")) or case["id"] in seen:
            raise ValueError("Each case needs a unique ID.")
        seen.add(case["id"])
        if "requirement" in case and (not isinstance(case["requirement"], str)
                                      or not studio.REQUIREMENT_ID_RE.fullmatch(case["requirement"])):
            raise ValueError("Use a local requirement ID or omit it.")
        if "feedback" in case and not re.fullmatch(r"FB-\d+", case["feedback"]):
            raise ValueError("Use the requirement's feedback ID or omit it.")
        if "decision" in case and not re.fullmatch(r"D-\d+|[^\n]+::\d{4}-\d\d-\d\d · [^\n]+", case["decision"]):
            raise ValueError("Use the decision ID or the full legacy decision reference.")
        if (not studio.SCENARIO_ID_RE.fullmatch(case["scenario"]) or not studio.valid_state(case["state"])
                or not isinstance(case["steps"], list) or not case["steps"]):
            raise ValueError("Provide a scenario, state and explicit steps.")
        for step in case["steps"]:
            if not isinstance(step, dict) or not CONTROL.fullmatch(step["id"]):
                raise ValueError("Each action needs a stable data-db-id.")
            if set(step) == {"id", "key"} and step["key"] in ("Enter", "Escape", "ArrowDown", "ArrowUp", "ArrowRight", "ArrowLeft", " "):
                continue
            if set(step) == {"id", "click"} and step["click"] is True:
                continue
            if not (set(step) in ({"id", "expect"}, {"id", "fill"}) and
                    isinstance(step.get("expect", step.get("fill")), str)):
                raise ValueError("Use click, key, fill or expect per step.")
        if case.get("display") is True:
            if not (case.get("feedback") or case.get("decision")) or "requirement" in case or not all(
                    "expect" in step and step["expect"].strip() for step in case["steps"]):
                raise ValueError("Display checks need a tracked change and visible text only.")
        elif "expect" not in case["steps"][-1] or all("expect" in step for step in case["steps"]):
            raise ValueError("End the interaction with an observable outcome.")
    return data


def check_links(meta, tests, stage):
    """A linked test must exercise a declared scenario and assert the agreed result."""
    items = {item["id"]: item for item in meta.get("requirements", [])}
    scenarios = {s["id"] for s in meta["scenarios"]}
    for case in tests:
        if case["scenario"] not in scenarios or "state:" + case["state"] not in meta.get("states", ["state:normal"]):
            raise ValueError(f"{stage}: undeclared scenario or state in {case['id']}.")
        if "requirement" not in case:
            continue
        key = case["requirement"]
        if key not in items:
            raise ValueError(f"{stage}: unknown requirement {key} in {case['id']}.")
        if not items[key].get("expected"):
            raise ValueError(f"{stage}: {key} has no acceptance criterion.")
        if case["steps"][-1]["expect"] != items[key]["expected"]:
            raise ValueError(f"{stage}: {case['id']} conflicts with the expected result for {key}.")
    return items


def change_inputs(folder, tests):
    """Bind tracked checks to the requirement and to records outside the design sources."""
    inputs = {}
    if not any(t.get("decision") or t.get("feedback") for t in tests):
        return inputs
    status = folder / "status.md"
    if status.is_file() and not status.is_symlink():
        found = re.search(r"^- ID: (req-\d+-\d+)\s*$", status.read_text(encoding="utf-8"), re.M)
        if found:
            inputs["requirement"] = found[1]
    if any(t.get("feedback") for t in tests):
        path = folder / "review-feedback.md"
        inputs["feedback"] = file_id(path) if path.is_file() else ""
    if any(t.get("decision") for t in tests):
        root = next((p.parent for p in folder.parents if p.name == "workspaces"), None)
        if root:
            path = root / "memory" / "decisions.md"
            inputs["shared"] = file_id(path) if path.is_file() else ""
    return inputs


def _control(case):
    return next((s["id"] for s in case["steps"] if "click" in s or "fill" in s or "key" in s), case["steps"][0]["id"])


def begin_recording(folder, pages, spec):
    """A stopped or failed recorded run must not leave an older pass eligible for closure."""
    from wb_records import _write, workspace_lock
    if spec.resolve() != folder / CHECK_FILE or any(p != folder / f"prototype-{s}/index.html" for s, p in pages.items()):
        raise ValueError("Record only the requirement's behavior-checks.json and standard prototype files.")
    path = folder / RESULT_FILE
    root = next((p.parent for p in folder.parents if p.name == "workspaces"), folder)
    with workspace_lock(str(root)):
        if path.is_symlink():
            raise ValueError("Do not use linked behavior results.")
        if path.is_file():
            try:
                old = json.loads(path.read_text(encoding="utf-8"))
                entries = [old["stages"][s] for s in pages if s in old["stages"]]
                if any(e.get("rendered") for e in entries):
                    for entry in entries:
                        entry["rendered"] = False
                    _write(str(path), json.dumps(old, ensure_ascii=False, indent=2) + "\n")
            except (ValueError, AttributeError, KeyError, TypeError):
                pass  # Corrupt receipts cannot authorize a change.
    return {stage: signature(folder, stage) for stage in pages}


def execute(page, spec, chrome, render, report, *, record=False, rendered=(), target_only=False, viewports=(), scope=None):
    folder = page.parent.parent
    hi = page.parent.name == "prototype-hifi"
    pages = {"hifi" if hi else "lofi": page}
    if hi and not target_only:
        pages = {"lofi": folder / "prototype-lofi/index.html", **pages}
    if record and (spec.resolve() != folder / CHECK_FILE or page != folder / page.parent.name / "index.html"
                   or page.parent.name not in ("prototype-lofi", "prototype-hifi")):
        raise ValueError("Record only the requirement's behavior-checks.json and standard prototype files.")
    plan = hashlib.sha256(spec.read_bytes()).hexdigest()
    tests = cases(spec)
    if scope:
        if record:
            raise ValueError("Partial checks cannot replace full evidence.")
        tests = [case for case in tests if all(case[k] in scope[k + "s"] for k in ("scenario", "state") if k + "s" in scope)]
        if not tests:
            raise ValueError("No behavior checks match the selected preview.")
    origin = source_folder(folder)
    results = {"plan": plan, "sources": source_ids(origin), "inputs": change_inputs(origin, tests), "stages": {}}
    runner = (studio.RUNTIME / "behavior.js").read_text(encoding="utf-8")
    for stage, path in pages.items():
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Missing {stage} prototype.")
        entry = {"signature": signature(folder, stage), "cases": [], "rendered": stage in rendered}
        if origin != folder:
            entry["original"] = signature(origin, stage)
        meta = studio.find_meta(path.read_text(encoding="utf-8"))
        issues = studio.validate_meta(meta, "prototype")
        if issues:
            raise ValueError("; ".join(issues))
        items = check_links(meta, tests, stage)
        results["stages"][stage] = entry
        for case in tests:
            js = runner.replace("/*__CASE__*/null", json.dumps(case).replace("<", "\\u003c"))
            expected = [(s["id"], s["expect"]) for s in case["steps"] if "expect" in s]
            runs = []
            for size in dict.fromkeys([(1280, 800), *viewports]):
                result = render(path, chrome, runner="<script>" + js + "</script>", viewport=size)
                error = result.get("failed") or result.get("error")
                observations = result.get("observations", [])
                if not error and (result.get("width"), result.get("height")) != size:
                    error = "Requested viewport was unavailable"
                if not error and [(row["control"], row["actual"]) for row in observations] != expected:
                    error = "Missing or inconsistent observations"
                if error:
                    report.error("behavior", f"{case['id']} ({stage}, {size[0]}px): {error}")
                runs.append({"width": size[0], "height": result.get("height"), "observations": observations, "error": error})
            outcome = next((run for run in runs if run["error"]), runs[0])
            error, observations = outcome["error"], outcome["observations"]
            control = _control(case)
            entry["cases"].append({"id": case["id"], "scenario": case["scenario"], "control": control,
                                   "decision": case.get("decision", ""), "feedback": case.get("feedback", ""),
                                   "state": case["state"],
                                   "views": runs, "observations": observations, "ok": not error, "error": error or ""})
            if "requirement" in case:
                item = items[case["requirement"]]
                entry["cases"][-1].update(requirement=item["id"], source=item["source"])
        if signature(folder, stage) != entry["signature"]:
            raise ValueError(f"{stage} changed during verification. Run again.")
    if results["sources"] != source_ids(origin):
        raise ValueError("Requirement sources changed during verification. Review the checks and run again.")
    report.ran.append("behavior")
    if record:
        from wb_records import _write, workspace_lock
        if hashlib.sha256(spec.read_bytes()).hexdigest() != plan:
            raise ValueError("Behavior checks changed while running.")
        root = next((p.parent for p in folder.parents if p.name == "workspaces"), folder)
        with workspace_lock(str(root)):
            if (results["sources"] != source_ids(origin) or results["inputs"] != change_inputs(origin, tests)
                    or hashlib.sha256(spec.read_bytes()).hexdigest() != plan):
                raise ValueError("Requirement sources changed before saving. Review the checks and run again.")
            for stage, entry in results["stages"].items():
                if entry["signature"] != signature(folder, stage):
                    raise ValueError("Prototype changed before saving. Run again.")
                if origin != folder and entry["original"] != signature(origin, stage):
                    raise ValueError("Original prototype changed during review. Run again.")
            _write(str(folder / RESULT_FILE), json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    return results


def _same_product(folder, origin, stage):
    """Older review copies have no original signature. Only accept identical single-page products."""
    def product(base):
        page = base / ("prototype-" + stage) / "index.html"
        if set(fingerprint(base, stage)) != {page.relative_to(base).as_posix()}:
            return None
        html = studio.strip_block(page.read_text(encoding="utf-8"))
        if base == folder:
            html = studio.META_RE.sub("", html)
        return re.sub(r"\s*</body>", "</body>", html).strip()
    original = product(origin)
    return original is not None and product(folder) == original


def _stage_rows(folder, origin, stage, plan, receipts, current, sources, version):
    entry = receipts.get("stages", {}).get(stage, {})
    valid = current and entry.get("signature") == signature(folder, stage)
    by_id = {c["id"]: c for c in entry.get("cases", [])}
    previous = receipts.get("settled", receipts).get("sources")
    changed = [key for key in SOURCES if sources is not None and isinstance(previous, dict)
               and previous.get(key) != sources.get(key)]
    if valid and origin != folder:
        try:
            same = (entry["original"] == signature(origin, stage) if "original" in entry
                    else _same_product(folder, origin, stage))
        except (ValueError, OSError):
            same = False
        if not same:
            changed.append("prototype-" + stage + "/index.html")

    rows = []
    for case in plan:
        old = by_id.get(case["id"], {})
        control = _control(case)
        row = {"decision": case.get("decision", ""), "case": case["id"], "control": control,
               "scenario": case["scenario"], "state": case["state"], "stage": stage,
               "version": version, "status": "unchecked", "actual": "", "kind": "display" if case.get("display") else "interaction"}
        if case.get("feedback"):
            row["feedback"] = case["feedback"]
        if "requirement" in case:
            row["requirement"] = case["requirement"]
        if valid and old and old.get("requirement") == case.get("requirement"):
            expected = [(s["id"], s["expect"]) for s in case["steps"] if "expect" in s]
            observed = [(r["control"], r["actual"]) for r in old["observations"]]
            status = "verified" if old.get("ok") is True and not old.get("error") and expected == observed else "failed"
            row["viewports"] = [view["width"] for view in old.get("views", [])]
            if case.get("decision") or case.get("feedback"):
                linked = all(old.get(k, "") == case.get(k, "") for k in ("decision", "feedback", "scenario", "state"))
                row["rendered"] = (entry.get("rendered") is True and isinstance(receipts.get("inputs"), dict)
                                   and len(by_id) == len(entry["cases"]) and linked and old.get("control") == control)
            if "requirement" in case:
                row["source"] = old.get("source", "")
            if sources is None or previous != sources or changed:
                row.update(status="recheck", changed=changed, recorded_status=status)
            else:
                row.update(status=status, actual=observed[-1][1] if observed else "")
        rows.append(row)
    return rows


def evidence(folder, versions, sources=None, *, origin=None):
    """Join receipts to the live requirement. A missing stage cannot invalidate a sibling."""
    origin = origin or source_folder(folder)
    path = folder / CHECK_FILE
    saved = folder / RESULT_FILE
    if not path.is_file() or path.is_symlink() or saved.is_symlink():
        return []
    try:
        plan = cases(path)
        receipts = json.loads(saved.read_text(encoding="utf-8")) if saved.is_file() else {}
        current = receipts.get("plan") == hashlib.sha256(path.read_bytes()).hexdigest()
        inputs = receipts.get("settled", receipts).get("inputs")
        if inputs is not None and inputs != change_inputs(origin, plan):
            current = False
    except (ValueError, AttributeError, KeyError, TypeError, OSError):
        return []
    if sources is None:
        try:
            sources = source_ids(origin)
        except (ValueError, OSError):
            sources = None
    rows = []
    for stage in ("lofi", "hifi"):
        directory = folder / ("prototype-" + stage)
        if not (directory / "index.html").is_file() or directory.is_symlink():
            continue
        try:
            rows.extend(_stage_rows(folder, origin, stage, plan, receipts, current, sources,
                                    versions.get(stage, "")))
        except (ValueError, AttributeError, KeyError, TypeError, OSError):
            # A damaged stage must not erase other observations or count as a pass.
            rows.extend(_stage_rows(folder, origin, stage, plan, {}, False, sources,
                                    versions.get(stage, "")))
    return rows


def change_status(folder, checks, ref):
    """Evaluate only the original pages. A review copy cannot close a change."""
    result = {}
    for stage in ("lofi", "hifi"):
        page = folder / ("prototype-" + stage) / "index.html"
        rows = [r for r in checks if r["stage"] == stage and not r.get("review_copy")
                and ref in (r.get("decision"), r.get("feedback"))]
        if page.parent.is_symlink() or page.is_symlink() or not page.is_file():
            result[stage] = "absent"
        elif not rows:
            result[stage] = "unchecked"
        else:
            states = {r["status"] if r["status"] != "verified" or r.get("rendered") else "unchecked"
                      for r in rows}
            result[stage] = next(s for s in ("failed", "recheck", "unchecked", "verified") if s in states)
    return result


def requirement_outcomes(folder, checks):
    """For handoff, also show declared rules that have no test or no criterion."""
    rows = []
    for stage in ("lofi", "hifi"):
        path = folder / ("prototype-" + stage) / "index.html"
        if not path.is_file() or path.is_symlink() or path.parent.is_symlink():
            continue
        try:
            meta = studio.find_meta(path.read_text(encoding="utf-8"))
            if studio.validate_meta(meta, "prototype"):
                continue
        except (OSError, ValueError, TypeError, AttributeError):
            continue
        for item in meta.get("requirements", []):
            linked = [c for c in checks if c["stage"] == stage and c.get("requirement") == item["id"]]
            statuses = {c["status"] for c in linked}
            status = next((s for s in ("failed", "recheck", "unchecked", "verified") if s in statuses), "unchecked")
            rows.append({"stage": stage, "id": item["id"], "label": item["label"], "source": item["source"],
                         "expected": item.get("expected"), "cases": [c["case"] for c in linked],
                         "status": status if item.get("expected") else "missing criterion"})
    return rows
