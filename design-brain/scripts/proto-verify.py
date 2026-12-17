#!/usr/bin/env python3
"""Check a prototype against its ux-flow.md before it is handed to the designer.

Static checks (no browser):
  - runtime:  the review controls are injected and match the plugin's current runtime.
  - db-meta:  the db-meta block is valid (same rules as studio.py).
  - coverage: check explicit legacy job, Threat and state IDs. Compare prose and rules manually.
  - parity:   a Hi-fi prototype keeps Lo-fi requirements, jobs, Threats, scenarios and states.

Rendered check (--render, needs Chrome or Chromium):
  - render:   opens the page in headless Chrome at 1280px and runs the Self-check
              (window.DesignBrainStudio.audit()): layout problems and the Lo-fi quality rules in every
              scenario and state. The page itself is not changed. Set CHROME to pick the browser.

Usage:
  proto-verify.py --input <folder>/prototype-lofi/index.html [--flow <folder>/ux-flow.md]
  proto-verify.py --input <folder>/prototype-hifi/index.html [--lofi <folder>/prototype-lofi/index.html]
  add --render to also run the Self-check in headless Chrome; add --json for a machine-readable report.

--flow defaults to ux-flow.md in the requirement folder; for a Hi-fi page, --lofi defaults to the sibling
prototype-lofi/index.html. Exit code 1 when any error is found, 0 when only warnings or nothing.
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from browser import find_chrome
import studio  # noqa: E402

CONFIG_RE = re.compile(r'<script type="application/json" id="db-studio-config">(.*?)</script>', re.S)


class Report:
    def __init__(self):
        self.findings: list[dict] = []
        self.ran: list[str] = []
        self.requirements: list[dict] = []

    def error(self, check: str, message: str):
        self.findings.append({"level": "error", "check": check, "message": message})

    def warn(self, check: str, message: str):
        self.findings.append({"level": "warning", "check": check, "message": message})

    @property
    def errors(self):
        return [f for f in self.findings if f["level"] == "error"]


def load_meta(html: str, kind: str, report: Report, label: str = ""):
    try:
        meta = studio.find_meta(html)
    except ValueError as exc:
        report.error("db-meta", f"{label}{exc}")
        return None
    problems = studio.validate_meta(meta, kind)
    for problem in problems:
        report.error("db-meta", f"{label}{problem}")
    return None if problems else meta


def check_runtime(html: str, kind: str, report: Report):
    report.ran.append("runtime")
    block = studio.BLOCK_RE.search(html)
    if not block:
        report.error("runtime", "Review controls are not injected; run studio.py inject on this page.")
        return
    match = CONFIG_RE.search(block.group(0))
    try:
        config = json.loads(match.group(1).replace("<\\/", "</")) if match else None
    except ValueError:
        config = None
    if not isinstance(config, dict):
        report.error("runtime", "The injected block has no readable db-studio-config; re-run studio.py inject.")
        return
    if config.get("kind") != kind:
        report.error("runtime", f"Controls were injected as {config.get('kind')!r} but this page is {kind!r}; re-run studio.py inject.")
    elif block.group(0).rstrip("\n") != studio.build_block(config).rstrip("\n"):
        report.warn("runtime", "Injected controls are older than the plugin's runtime; re-run studio.py inject.")


def meta_sets(meta: dict) -> dict:
    jobs = {j["id"]: j.get("priority") for j in meta.get("jobs", [])}
    return {
        "jobs": jobs,
        "requirements": {r["id"]: r for r in meta.get("requirements", [])},
        "threats": {f"{j['id']}.threat" for j in meta.get("jobs", []) if j.get("threat")},
        "scenarios": {s["id"] for s in meta.get("scenarios", [])},
        "states": set(meta.get("states", ["state:normal"])),
    }


def check_coverage(meta: dict, flow_text: str, flow_name: str, report: Report):
    report.ran.append("coverage")
    flow = studio.flow_ids(flow_text)
    for problem in flow["problems"]:
        report.error("coverage", f"{flow_name}: {problem}")
    if meta.get("requirements"):
        report.warn("coverage", "Check prose and rules against their sources manually. The tool checks declared outcomes only.")
    elif not flow["jobs"]:
        report.warn("coverage", f"{flow_name} has no IDs for ranked jobs. Check scope against the source manually.")
    have = meta_sets(meta)
    for jid, prio in sorted(flow["jobs"].items()):
        if prio == "Delight":
            continue
        if jid not in have["jobs"]:
            report.error("coverage", f"{jid} ({prio}) is in {flow_name} but not in db-meta jobs.")
        elif have["jobs"][jid] is None:
            report.warn("coverage", f"{jid} is {prio} in {flow_name} but has no priority in db-meta.")
        elif have["jobs"][jid] != prio:
            report.error("coverage", f"{jid} is {prio} in {flow_name} but {have['jobs'][jid]} in db-meta.")
    if flow["jobs"]:
        for jid in sorted(set(have["jobs"]) - set(flow["jobs"])):
            if have["jobs"][jid] is None:
                report.warn("coverage", f"Check unranked job {jid} against {flow_name} manually.")
            else:
                report.error("coverage", f"db-meta declares {jid}, which {flow_name} does not list.")
    for threat in sorted(flow["threats"]):
        jid = threat.split(".")[0]
        if jid not in have["jobs"]:
            if jid not in flow["jobs"]:
                report.warn("coverage", f"{threat} has no matching job. Check the risk manually.")
            continue
        if threat not in have["threats"]:
            report.error("coverage", f"{threat} is in {flow_name} but db-meta job {jid} has no threat.")
        elif threat not in have["scenarios"] and flow["jobs"].get(jid) == "Must":
            report.warn("coverage", f"{threat} has no scenario of its own; make sure the main flow shows how the design answers it.")
    for state in sorted(flow["states"] - have["states"]):
        report.error("coverage", f"{state} is in {flow_name} but not in db-meta states, so reviewers cannot switch to it.")
    if flow["states"]:
        for state in sorted(have["states"] - flow["states"] - {"state:normal"}):
            report.warn("coverage", f"db-meta offers {state}, which {flow_name} does not describe.")


def check_parity(hifi: dict, lofi: dict, report: Report):
    report.ran.append("parity")
    a, b = meta_sets(lofi), meta_sets(hifi)
    for key, noun in (("requirements", "requirement"), ("jobs", "job"), ("threats", "Threat"),
                      ("scenarios", "scenario"), ("states", "state")):
        for missing in sorted(set(a[key]) - set(b[key])):
            report.error("parity", f"Hi-fi lost the {noun} {missing} that the Lo-fi prototype has.")
    for key in sorted(a["requirements"].keys() & b["requirements"].keys()):
        before, after = a["requirements"][key], b["requirements"][key]
        for field in ("label", "source", "expected", "priority"):
            if before.get(field) != after.get(field):
                report.error("parity", f"Hi-fi changed {field} for requirement {key}.")
    for jid in sorted(a["jobs"].keys() & b["jobs"].keys()):
        if a["jobs"][jid] != b["jobs"][jid]:
            report.error("parity", f"Hi-fi changed priority for job {jid}.")


def track_requirements(report, meta, stage):
    for item in meta.get("requirements", []):
        status = "unchecked" if item.get("expected") else "missing criterion"
        report.requirements.append({"stage": stage, "id": item["id"], "source": item["source"],
                                    "label": item["label"], "expected": item.get("expected"), "status": status})
        if not item.get("expected"):
            report.warn("coverage", f"{stage}: {item['id']} has no acceptance criterion.")


def summarize_requirements(report, evidence):
    for item in report.requirements:
        stage = evidence["stages"].get(item["stage"], {})
        linked = [case for case in stage.get("cases", []) if case.get("requirement") == item["id"]]
        if linked:
            item["cases"] = [case["id"] for case in linked]
            item["status"] = "verified" if all(case["ok"] for case in linked) else "failed"


def kind_of(path: Path) -> str:
    return studio.default_kind(path)


def verify(input_path: Path, flow_path: Path | None = None, lofi_path: Path | None = None) -> Report:
    report = Report()
    html = input_path.read_text(encoding="utf-8")
    kind = kind_of(input_path)
    check_runtime(html, kind, report)
    meta = load_meta(html, kind, report)
    if kind == "wireframes" or meta is None:
        return report

    folder = input_path.resolve().parent
    if folder.name in ("prototype-lofi", "prototype-hifi"):
        folder = folder.parent
    from behavior import source_folder
    flow_path = flow_path or source_folder(folder) / "ux-flow.md"
    if flow_path.is_file():
        check_coverage(meta, flow_path.read_text(encoding="utf-8"), flow_path.name, report)
    else:
        report.warn("coverage", f"{flow_path} not found; coverage was not checked.")

    is_hifi = input_path.resolve().parent.name == "prototype-hifi"
    if is_hifi and meta.get("designSystem") == "zoomkit":
        for asset in ("zoomkit.js", "zoomkit.css", "variables.css"):
            if not (input_path.parent / "zoomkit" / asset).is_file():
                report.error("design-system", f"Required ZoomKit dependency zoomkit/{asset} is missing.")
    track_requirements(report, meta, "hifi" if is_hifi else "lofi")
    if lofi_path is None and is_hifi:
        candidate = folder / "prototype-lofi" / "index.html"
        lofi_path = candidate if candidate.is_file() else None
    if lofi_path is not None:
        lofi_meta = load_meta(lofi_path.read_text(encoding="utf-8"), "prototype", report, label="Lo-fi db-meta: ")
        if lofi_meta is not None:
            track_requirements(report, lofi_meta, "lofi")
            check_parity(meta, lofi_meta, report)
    return report


RESULT_RE = re.compile(r'<pre id="db-render-result">(.*?)</pre>', re.S)
RUNNER = """<script>addEventListener("load", function () { setTimeout(function () {
  var out = function (v) { var p = document.createElement("pre"); p.id = "db-render-result"; p.textContent = JSON.stringify(v); document.body.appendChild(p); };
  if (!window.DesignBrainStudio || !window.DesignBrainStudio.audit) return out({ failed: "The page has no Self-check; run studio.py inject on it." });
  window.DesignBrainStudio.audit({ settleMs: 50 }).then(function (audit) {
    // Legacy runtimes report width only. Measure both dimensions in the tested frame.
    out({...audit, viewport: {...audit.viewport, width: window.innerWidth, height: window.innerHeight}});
  }, function (e) { out({ failed: "Self-check stopped: " + (e && e.message || e) }); });
}, 100); });</script>"""


def run_audit(input_path: Path, chrome: str, timeout: int = 180, *, runner=RUNNER, viewport=None) -> dict:
    """Run the Self-check on a copy of the page in headless Chrome and return its result.

    The copy lives in a temporary folder with a <base> pointing at the page's folder, so the page's own
    files (zoomkit/, assets/) load and nothing is written next to the page. Virtual time runs the page's
    timers (menu delays) instantly and the same way on every machine.
    """
    page = input_path.read_text(encoding="utf-8")
    base = f'<base href="{input_path.resolve().parent.as_uri()}/">'
    if not re.search(r"<base\b", page, re.I):
        head = re.search(r"<head[^>]*>", page, re.I)
        page = page[:head.end()] + base + page[head.end():] if head else base + page
    close = page.lower().rfind("</body>")
    page = page[:close] + runner + page[close:] if close != -1 else page + runner
    with tempfile.TemporaryDirectory(prefix="db-render-") as tmp:
        copy = Path(tmp) / "page.html"
        # Chrome constrains window widths and subtracts browser chrome from height.
        # An inner browsing context preserves the exact CSS viewport on every host.
        if viewport:
            relay = """<script>
              new MutationObserver(function (_, observer) {
                var result = document.getElementById("db-render-result");
                if (result) {
                  observer.disconnect();
                  parent.document.body.appendChild(result.cloneNode(true));
                }
              }).observe(document, {subtree:true, childList:true});
            </script>"""
            (Path(tmp) / "frame.html").write_text(page + relay, encoding="utf-8")
            page = (f'<!doctype html><body style="margin:0"><iframe style="border:0" '
                    f'width="{viewport[0]}" height="{viewport[1]}" src="frame.html"></iframe>')
        copy.write_text(page, encoding="utf-8")
        width, height = viewport or (1280, 800)
        try:
            res = subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                                  "--hide-scrollbars", "--allow-file-access-from-files", f"--user-data-dir={Path(tmp) / 'profile'}",
                                  f"--window-size={width},{height + 120}", "--force-device-scale-factor=1", "--virtual-time-budget=150000", "--dump-dom", copy.as_uri()],
                                 capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"failed": f"Chrome did not finish within {timeout}s."}
    found = RESULT_RE.search(res.stdout)
    if not found:
        return {"failed": "The Self-check did not finish in headless Chrome. " + res.stderr.strip()[-300:]}
    return json.loads(htmllib.unescape(found.group(1)))


def viewport_size(value):
    if not re.fullmatch(r"[0-9]{3,4}x[0-9]{3,4}", value):
        raise argparse.ArgumentTypeError("Use WIDTHxHEIGHT, for example 390x844.")
    size = tuple(map(int, value.split("x")))
    if not all(240 <= n <= 4096 for n in size):
        raise argparse.ArgumentTypeError("Use dimensions between 240 and 4096.")
    return size


def check_render(input_path: Path, kind: str, report: Report, viewports=(), scope=None) -> dict | None:
    audits = []
    for size in dict.fromkeys([(1280, 800), *viewports]):
        audit = _one_render(input_path, kind, report, size, scope)
        if audit is None:
            return None
        audits.append(audit)
    if len(audits) == 1:
        return audits[0]
    return {"ok": all(a.get("ok") is True for a in audits), "views": audits}


def _one_render(input_path, kind, report, size, scope) -> dict | None:
    if kind == "wireframes":
        report.warn("render", "Wireframes have no Self-check yet; look at each frame as design.md step 2 says.")
        return None
    chrome = find_chrome()
    if not chrome:
        report.warn("render", "Chrome was not found, so the rendered check did not run. Run the Self-check in the host's "
                              "browser tool instead (design.md, step 4), or set CHROME to the browser's path.")
        return None
    if "render" not in report.ran:
        report.ran.append("render")
    config = {"settleMs": 50, "targetWidth": size[0], **(scope or {})}
    runner = RUNNER.replace("{ settleMs: 50 }", json.dumps(config).replace("<", "\\u003c"))
    audit = run_audit(input_path, chrome, runner=runner, viewport=size)
    if not audit.get("failed") and tuple(audit.get("viewport", {}).get(k) for k in ("width", "height")) != size:
        audit["failed"] = f"Browser did not render at {size[0]}x{size[1]}. Check the target viewport manually."
    if scope and not audit.get("partial"):
        audit["failed"] = "Scoped audit unavailable. Re-inject current Studio controls."
    if audit.get("failed"):
        report.error("render", audit["failed"])
        return audit
    for f in audit.get("findings", []):
        where = ", ".join(f.get("where", [])) + (f" +{f['count'] - len(f['where'])} more" if f.get("count", 0) > len(f.get("where", [])) else "")
        message = f"{size[0]}px [{f['type']}] {f['target']} — {f['detail']} ({f['text']}; {where})"
        (report.error if f["level"] == "error" else report.warn)("render", message)
    for note in audit.get("notes", []):
        if "window is" not in note:
            report.warn("render", note)
    return audit


def render(report: Report, input_path: Path) -> str:
    lines = [f"proto-verify {input_path}", f"checks run: {', '.join(report.ran) or 'none'}"]
    for level in ("error", "warning"):
        for f in (x for x in report.findings if x["level"] == level):
            lines.append(f"  {level.upper():7} [{f['check']}] {f['message']}")
    n_err = len(report.errors)
    n_warn = len(report.findings) - n_err
    label = "FAIL" if n_err else "CHECKS PASSED WITH WARNINGS" if n_warn else "PASS"
    lines.append(f"{label}: {n_err} error(s), {n_warn} warning(s)")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", required=True, type=Path, help="prototype-lofi/index.html, prototype-hifi/index.html, or wireframes.html")
    parser.add_argument("--flow", type=Path, help="ux-flow.md (default: in the requirement folder)")
    parser.add_argument("--lofi", type=Path, help="Lo-fi page to compare a Hi-fi page against (default: sibling prototype-lofi)")
    parser.add_argument("--render", action="store_true", help="also run the Self-check in headless Chrome at 1280px")
    parser.add_argument("--viewport", action="append", default=[], type=viewport_size,
                        help="Additional target WIDTHxHEIGHT for rendering and behavior, repeatable")
    parser.add_argument("--scenario", action="append", help="Preview only these scenarios")
    parser.add_argument("--state", action="append", help="Preview only these states, without state:")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--behavior", type=Path, help="run observable outcomes on Lo-fi and the selected prototype")
    parser.add_argument("--record-behavior", action="store_true", help="save evidence against current prototype content")
    parser.add_argument("--target-only", action="store_true", help="run behavior on this page only, retaining parity checks")
    args = parser.parse_args(argv)
    scope = {k: v for k, v in (("scenarios", args.scenario), ("states", args.state)) if v}
    if scope and (not args.render or args.record_behavior):
        parser.error("Scoped previews require --render and cannot replace recorded full checks.")
    if args.viewport and not (args.render or args.behavior):
        parser.error("--viewport needs --render or --behavior.")
    if args.record_behavior and not args.behavior:
        parser.error("--record-behavior requires --behavior")
    if args.target_only and not args.behavior:
        parser.error("--target-only requires --behavior")
    if args.record_behavior and (args.input.is_symlink() or args.input.parent.is_symlink() or args.behavior.is_symlink()):
        parser.error("Record only on the original local page and plan.")
    for p in (args.input, args.flow, args.lofi):
        if p is not None and not p.is_file():
            print(f"error: {p} does not exist.", file=sys.stderr)
            return 2
    import behavior
    target = args.input.resolve()
    folder = target.parent.parent
    stage = "hifi" if target.parent.name == "prototype-hifi" else "lofi"
    pages = {stage: target}
    if args.record_behavior and stage == "hifi" and not args.target_only:
        pages["lofi"] = folder / "prototype-lofi/index.html"
    try:
        signatures = behavior.begin_recording(folder, pages, args.behavior) if args.record_behavior else {}
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    report = verify(args.input, args.flow, args.lofi)
    audit = check_render(args.input, kind_of(args.input), report, args.viewport, scope) if args.render else None
    if scope:
        report.warn("render", "Partial preview only. Remaining combinations unchecked.")
    status = "not run"
    evidence = None
    if args.behavior:
        chrome = find_chrome()
        if not chrome:
            report.error("behavior", "Chrome unavailable. Behavior was not verified.")
        else:
            try:
                rendered = set()
                if (args.record_behavior and audit and audit.get("ok") is True and not report.errors
                        and not args.flow and not args.lofi):
                    rendered.add(stage)
                    if len(pages) > 1 and pages["lofi"].is_file():
                        other = verify(pages["lofi"])
                        other_audit = check_render(pages["lofi"], "prototype", other, args.viewport)
                        if other_audit and other_audit.get("ok") is True and not other.errors:
                            rendered.add("lofi")
                        report.findings.extend(other.findings)
                if any(behavior.signature(folder, s) != sig for s, sig in signatures.items()):
                    raise ValueError("Prototype changed during the self-check. Run again.")
                evidence = behavior.execute(target, args.behavior, chrome, run_audit, report,
                                            record=args.record_behavior, rendered=rendered, target_only=args.target_only,
                                            viewports=args.viewport, scope=scope)
                summarize_requirements(report, evidence)
                status = "failed" if any(f["check"] == "behavior" for f in report.errors) else "passed"
                if status == "passed" and (scope or any(item["status"] != "verified" for item in report.requirements)):
                    status = "partial"
            except (ValueError, OSError, TypeError, KeyError) as exc:
                report.error("behavior", str(exc))
    if args.json:
        out = {"input": str(args.input), "checks": report.ran, "findings": report.findings, "ok": not report.errors}
        out["behavior"] = {"status": status, "evidence": evidence}
        out["requirements"] = report.requirements
        if audit is not None:
            out["audit"] = audit
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(render(report, args.input))
        print("Behavior:", status)
        for item in report.requirements:
            print(f"  {item['stage']} · {item['id']} · {item['label']} · {item['status']} ({item['source']})")
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
