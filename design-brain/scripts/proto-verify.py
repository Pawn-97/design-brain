#!/usr/bin/env python3
"""Check a prototype against its ux-flow.md before it is handed to the designer.

Static checks (no browser):
  - runtime:  the review controls are injected and match the plugin's current runtime.
  - db-meta:  the db-meta block is valid (same rules as studio.py).
  - coverage: every Must/Should job, Threat, and state ID in ux-flow.md is declared in db-meta, and db-meta
              declares no job that ux-flow.md does not have.
  - parity:   a Hi-fi prototype keeps every job, Threat, scenario, and state of the Lo-fi prototype.

Usage:
  proto-verify.py --input <folder>/prototype-lofi/index.html [--flow <folder>/ux-flow.md]
  proto-verify.py --input <folder>/prototype-hifi/index.html [--lofi <folder>/prototype-lofi/index.html]
  add --json for a machine-readable report.

--flow defaults to ux-flow.md in the requirement folder; for a Hi-fi page, --lofi defaults to the sibling
prototype-lofi/index.html. Exit code 1 when any error is found, 0 when only warnings or nothing.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import studio  # noqa: E402

CONFIG_RE = re.compile(r'<script type="application/json" id="db-studio-config">(.*?)</script>', re.S)


class Report:
    def __init__(self):
        self.findings: list[dict] = []
        self.ran: list[str] = []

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
    jobs = {j["id"]: j.get("priority", "Must") for j in meta.get("jobs", [])}
    return {
        "jobs": jobs,
        "threats": {f"{j['id']}.threat" for j in meta.get("jobs", []) if j.get("threat")},
        "scenarios": {s["id"] for s in meta.get("scenarios", [])},
        "states": set(meta.get("states", ["state:normal"])),
    }


def check_coverage(meta: dict, flow_text: str, flow_name: str, report: Report):
    report.ran.append("coverage")
    flow = studio.flow_ids(flow_text)
    for problem in flow["problems"]:
        report.error("coverage", f"{flow_name}: {problem}")
    if not (flow["jobs"] or flow["threats"] or flow["states"]):
        report.warn("coverage", f"{flow_name} has no IDs (J1 (Must), J1.threat, state:empty); coverage was not checked.")
        return
    have = meta_sets(meta)
    for jid, prio in sorted(flow["jobs"].items()):
        if prio == "Delight":
            continue
        if jid not in have["jobs"]:
            report.error("coverage", f"{jid} ({prio}) is in {flow_name} but not in db-meta jobs.")
        elif have["jobs"][jid] != prio:
            report.error("coverage", f"{jid} is {prio} in {flow_name} but {have['jobs'][jid]} in db-meta.")
    if flow["jobs"]:
        for jid in sorted(set(have["jobs"]) - set(flow["jobs"])):
            report.error("coverage", f"db-meta declares {jid}, which {flow_name} does not list.")
    for threat in sorted(flow["threats"]):
        jid = threat.split(".")[0]
        if jid not in have["jobs"]:
            continue  # already reported as a missing job, or a Delight job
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
    for key, noun in (("jobs", "job"), ("threats", "Threat"), ("scenarios", "scenario"), ("states", "state")):
        for missing in sorted(set(a[key]) - set(b[key])):
            report.error("parity", f"Hi-fi lost the {noun} {missing} that the Lo-fi prototype has.")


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
    flow_path = flow_path or folder / "ux-flow.md"
    if flow_path.is_file():
        check_coverage(meta, flow_path.read_text(encoding="utf-8"), flow_path.name, report)
    else:
        report.warn("coverage", f"{flow_path} not found; coverage was not checked.")

    is_hifi = input_path.resolve().parent.name == "prototype-hifi"
    if lofi_path is None and is_hifi:
        candidate = folder / "prototype-lofi" / "index.html"
        lofi_path = candidate if candidate.is_file() else None
    if lofi_path is not None:
        lofi_meta = load_meta(lofi_path.read_text(encoding="utf-8"), "prototype", report, label="Lo-fi db-meta: ")
        if lofi_meta is not None:
            check_parity(meta, lofi_meta, report)
    return report


def render(report: Report, input_path: Path) -> str:
    lines = [f"proto-verify {input_path}", f"checks run: {', '.join(report.ran) or 'none'}"]
    for level in ("error", "warning"):
        for f in (x for x in report.findings if x["level"] == level):
            lines.append(f"  {level.upper():7} [{f['check']}] {f['message']}")
    n_err = len(report.errors)
    n_warn = len(report.findings) - n_err
    lines.append(f"{'FAIL' if n_err else 'PASS'}: {n_err} error(s), {n_warn} warning(s)")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", required=True, type=Path, help="prototype-lofi/index.html, prototype-hifi/index.html, or wireframes.html")
    parser.add_argument("--flow", type=Path, help="ux-flow.md (default: in the requirement folder)")
    parser.add_argument("--lofi", type=Path, help="Lo-fi page to compare a Hi-fi page against (default: sibling prototype-lofi)")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)
    for p in (args.input, args.flow, args.lofi):
        if p is not None and not p.is_file():
            print(f"error: {p} does not exist.", file=sys.stderr)
            return 2
    report = verify(args.input, args.flow, args.lofi)
    if args.json:
        print(json.dumps({"input": str(args.input), "checks": report.ran, "findings": report.findings,
                          "ok": not report.errors}, ensure_ascii=False, indent=2))
    else:
        print(render(report, args.input))
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
