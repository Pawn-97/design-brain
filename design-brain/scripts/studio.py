#!/usr/bin/env python3
"""Inject the Prototype Review Studio runtime into a prototype or wireframes page.

The AI writes the product page plus one declarative block:
    <script type="application/json" id="db-meta">{ ... }</script>
This script validates that block and inlines the plugin's runtime (scripts/runtime/studio.js + studio.css)
between paired markers, so re-running replaces the block instead of stacking a second bar.

Usage:
  studio.py inject   <html> [--file <source-path>] [--kind prototype|wireframes]
  studio.py strip    <html>
  studio.py validate <html> [--kind prototype|wireframes]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent / "runtime"
START = "<!-- db-studio:start -->"
END = "<!-- db-studio:end -->"
BLOCK_RE = re.compile(re.escape(START) + r".*?" + re.escape(END) + r"\n?", re.S)
META_RE = re.compile(
    r"<script\b(?=[^>]*\bid\s*=\s*[\"']db-meta[\"'])(?=[^>]*\btype\s*=\s*[\"']application/json[\"'])[^>]*>(.*?)</script\s*>",
    re.S | re.I,
)

# Shared ID vocabulary (also used in ux-flow.md; see the plan's section 6.5).
JOB_ID_RE = re.compile(r"^J[1-9][0-9]?$")
REQUIREMENT_ID_RE = re.compile(r"[a-z][a-z0-9_-]{0,63}")
SCENARIO_ID_RE = re.compile(r"^(?:J[1-9][0-9]?\.threat|[a-z0-9][a-z0-9-]{0,39})$")
OPTION_ID_RE = re.compile(r"^[A-Z]$")
STATES = ("normal", "empty", "error", "no-permission", "dense", "loading")
STATE_IDS = tuple(f"state:{s}" for s in STATES)
PRIORITIES = ("Must", "Should", "Delight")
SOURCE_PATH_RE = re.compile(r"^(?:prototype-(?:lofi|hifi)/index\.html|wireframes\.html)$")
MAX_TEXT = 400


def _text(value, where, errors, *, required=True, limit=MAX_TEXT):
    if value is None and not required:
        return
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{where} must be a non-empty string.")
    elif len(value) > limit:
        errors.append(f"{where} is longer than {limit} characters.")


def valid_state(name):
    return isinstance(name, str) and (name in STATES or bool(re.fullmatch(r"custom-[a-z][a-z0-9-]{0,31}", name)))


def _state(value, where, errors):
    if not isinstance(value, str) or not value.startswith("state:") or not valid_state(value[6:]):
        errors.append(f"{where} {value!r} is not a known state ID ({', '.join(STATE_IDS)}).")


def validate_meta(meta, kind: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(meta, dict):
        return ["db-meta must be a JSON object."]
    if meta.get("version") != 1:
        errors.append("db-meta version must be 1.")
    if kind == "wireframes":
        options = meta.get("options")
        if not isinstance(options, list) or not 1 <= len(options) <= 26:
            return errors + ["db-meta options must list 1-26 candidates."]
        seen = set()
        for i, opt in enumerate(options):
            where = f"options[{i}]"
            if not isinstance(opt, dict):
                errors.append(f"{where} must be an object.")
                continue
            oid = opt.get("id")
            if not isinstance(oid, str) or not OPTION_ID_RE.match(oid):
                errors.append(f"{where}.id must be one capital letter (A, B, C).")
            elif oid in seen:
                errors.append(f"{where}.id {oid!r} is duplicated.")
            seen.add(oid)
            _text(opt.get("label"), f"{where}.label", errors, limit=80)
            parts = opt.get("parts", [])
            if not isinstance(parts, list) or len(parts) > 8:
                errors.append(f"{where}.parts must be a list of up to 8 names.")
            else:
                for j, part in enumerate(parts):
                    _text(part, f"{where}.parts[{j}]", errors, limit=60)
        return errors

    jobs = meta.get("jobs", [])
    requirements = meta.get("requirements", [])
    if not jobs and not requirements:
        errors.append("db-meta needs at least one requirement or job.")
    if not isinstance(requirements, list):
        errors.append("db-meta requirements must be a list.")
        requirements = []
    ids = set()
    for i, item in enumerate(requirements):
        where = f"requirements[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{where} must be an object.")
            continue
        key = item.get("id")
        if not isinstance(key, str) or not REQUIREMENT_ID_RE.fullmatch(key) or key in ids:
            errors.append(f"{where}.id needs a unique local ID such as filtered-export.")
        else:
            ids.add(key)
        for field in ("label", "source"):
            _text(item.get(field), f"{where}.{field}", errors)
        _text(item.get("expected"), f"{where}.expected", errors, required=False)
        if item.get("priority") is not None and item["priority"] not in PRIORITIES:
            errors.append(f"{where}.priority must be one of {', '.join(PRIORITIES)}.")
    job_ids = set()
    if not isinstance(jobs, list):
        errors.append("db-meta jobs must be a list.")
        jobs = []
    for i, job in enumerate(jobs):
        where = f"jobs[{i}]"
        if not isinstance(job, dict):
            errors.append(f"{where} must be an object.")
            continue
        jid = job.get("id")
        if not isinstance(jid, str) or not JOB_ID_RE.match(jid):
            errors.append(f"{where}.id {jid!r} must look like J1, J2.")
        elif jid in job_ids:
            errors.append(f"{where}.id {jid!r} is duplicated.")
        else:
            job_ids.add(jid)
        if job.get("priority") is not None and job["priority"] not in PRIORITIES:
            errors.append(f"{where}.priority must be one of {', '.join(PRIORITIES)}.")
        _text(job.get("story"), f"{where}.story", errors)
        criteria = job.get("criteria", [])
        if not isinstance(criteria, list):
            errors.append(f"{where}.criteria must be a list.")
        else:
            for j, crit in enumerate(criteria):
                _text(crit, f"{where}.criteria[{j}]", errors)
        _text(job.get("threat"), f"{where}.threat", errors, required=False)

    states = meta.get("states", ["state:normal"])
    if not isinstance(states, list) or not states:
        errors.append("db-meta states must be a non-empty list of state IDs.")
        states = []
    for i, st in enumerate(states):
        _state(st, f"states[{i}]", errors)
    if all(isinstance(s, str) for s in states) and len(set(states)) != len(states):
        errors.append("db-meta states contains duplicates.")

    labels = meta.get("stateLabels", {})
    if not isinstance(labels, dict):
        errors.append("stateLabels must map state IDs to display names.")
    else:
        for name, label in labels.items():
            if "state:" + name not in states:
                errors.append(f"Undeclared state label: {name}.")
            _text(label, f"stateLabels.{name}", errors, limit=80)
    scenarios = meta.get("scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        errors.append("db-meta scenarios must list at least one scenario.")
        scenarios = []
    seen = set()
    for i, sc in enumerate(scenarios):
        where = f"scenarios[{i}]"
        if not isinstance(sc, dict):
            errors.append(f"{where} must be an object.")
            continue
        sid = sc.get("id")
        if not isinstance(sid, str) or not SCENARIO_ID_RE.match(sid):
            errors.append(f"{where}.id {sid!r} must be lowercase-kebab (main, bulk-edit) or J1.threat.")
        elif sid in seen:
            errors.append(f"{where}.id {sid!r} is duplicated.")
        else:
            seen.add(sid)
            if sid.endswith(".threat") and sid.split(".")[0] not in job_ids:
                errors.append(f"{where}.id {sid!r} refers to a job that is not in jobs.")
        _text(sc.get("label"), f"{where}.label", errors, limit=80)
        _text(sc.get("step"), f"{where}.step", errors, required=False, limit=80)
        if "state" in sc:
            _state(sc["state"], f"{where}.state", errors)
            if sc["state"] not in states:
                errors.append(f"{where}.state {sc['state']!r} is not listed in states.")
    return errors


FLOW_JOB_RE = re.compile(r"\b(J[1-9][0-9]?)\s*[(（]\s*(Must|Should|Delight)\s*[)）]")
FLOW_THREAT_RE = re.compile(r"\b(J[1-9][0-9]?)\.threat\b")
FLOW_BAD_THREAT_RE = re.compile(r"\bJ[1-9][0-9]?(?:[_-][Tt]hreat|\.Threat|\.THREAT)\b")
FLOW_STATE_RE = re.compile(r"\bstate:([A-Za-z][A-Za-z0-9_-]*)")


def flow_ids(text: str) -> dict:
    """Read the language-neutral IDs from ux-flow.md: jobs `J1 (Must)`, threats `J1.threat`, states `state:empty`.

    Returns {"jobs": {id: priority}, "threats": set, "states": set (with the state: prefix), "problems": [str]}.
    A flow written before the convention simply yields empty sets and no problems."""
    jobs: dict[str, str] = {}
    for jid, prio in FLOW_JOB_RE.findall(text):
        jobs.setdefault(jid, prio)
    threats = set(FLOW_THREAT_RE.findall(text))
    problems = []
    for bad in sorted(set(FLOW_BAD_THREAT_RE.findall(text))):
        problems.append(f"{bad!r} should be written as {re.match(r'J[0-9]+', bad).group()}.threat.")
    states = set()
    for name in FLOW_STATE_RE.findall(text):
        if valid_state(name):
            states.add(f"state:{name}")
        else:
            problems.append(f"state:{name} is not a known state ID ({', '.join(STATE_IDS)}).")
    if jobs:
        for jid in sorted(threats - set(jobs)):
            problems.append(f"{jid}.threat refers to a job not listed as `{jid} (Must|Should|Delight)`.")
    return {"jobs": jobs, "threats": {f"{j}.threat" for j in threats}, "states": states,
            "problems": list(dict.fromkeys(problems))}


def find_meta(html: str):
    matches = META_RE.findall(BLOCK_RE.sub("", html))
    if not matches:
        raise ValueError('No <script type="application/json" id="db-meta"> block found.')
    if len(matches) > 1:
        raise ValueError("More than one db-meta block found.")
    try:
        return json.loads(matches[0])
    except ValueError as exc:
        raise ValueError(f"db-meta is not valid JSON: {exc}") from exc


def default_kind(path: Path) -> str:
    return "wireframes" if path.name == "wireframes.html" else "prototype"


def default_source(path: Path) -> str:
    path = path.resolve()
    if path.name == "index.html" and path.parent.name in ("prototype-lofi", "prototype-hifi"):
        return f"{path.parent.name}/index.html"
    return path.name


def strip_block(html: str) -> str:
    return BLOCK_RE.sub("", html)


# ZoomKit's check.mjs flags every source line with a hard-coded colour unless the line says zk-allow-color.
# The scaffolding stylesheet is therefore emitted as one line carrying that exemption.
ALLOW_COLOR = "/* zk-allow-color: prototype controls are scaffolding, not product UI */"


def one_line_css(css: str) -> str:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return " ".join(line.strip() for line in css.splitlines() if line.strip())


def build_block(config: dict) -> str:
    js = (RUNTIME / "studio.js").read_text(encoding="utf-8")
    css = (RUNTIME / "studio.css").read_text(encoding="utf-8")
    for name, body in (("studio.js", js), ("studio.css", css)):
        if re.search(r"</(?:script|style|template)", body, re.I):
            raise ValueError(f"runtime/{name} must not contain a closing script/style/template tag.")
    cfg = json.dumps(config, ensure_ascii=False).replace("</", "<\\/")
    return (
        f"{START}\n"
        f'<script type="application/json" id="db-studio-config">{cfg}</script>\n'
        f'<template id="db-studio-style"><style>{ALLOW_COLOR} {one_line_css(css)}</style></template>\n'
        f'<script id="db-studio-runtime">\n{js}</script>\n'
        f"{END}\n"
    )


def inject(html: str, config: dict) -> str:
    html = strip_block(html)
    block = build_block(config)
    idx = html.lower().rfind("</body>")
    if idx == -1:
        return html.rstrip("\n") + "\n" + block
    return html[:idx] + block + html[idx:]


def _load(path: Path) -> str:
    if not path.is_file():
        raise SystemExit(f"error: {path} does not exist.")
    return path.read_text(encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_inject = sub.add_parser("inject", help="Validate db-meta and inject (or replace) the runtime.")
    p_inject.add_argument("html", type=Path)
    p_inject.add_argument("--file", help="Pin source path (default: derived from the HTML location).")
    p_inject.add_argument("--kind", choices=("prototype", "wireframes"))
    p_strip = sub.add_parser("strip", help="Remove the injected runtime block.")
    p_strip.add_argument("html", type=Path)
    p_validate = sub.add_parser("validate", help="Only validate db-meta.")
    p_validate.add_argument("html", type=Path)
    p_validate.add_argument("--kind", choices=("prototype", "wireframes"))
    args = parser.parse_args(argv)

    path: Path = args.html
    html = _load(path)
    if args.cmd == "strip":
        out = strip_block(html)
        if out != html:
            path.write_text(out, encoding="utf-8")
        print(f"stripped {path}" if out != html else f"nothing to strip in {path}")
        return 0

    kind = args.kind or default_kind(path)
    try:
        meta = find_meta(html)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    errors = validate_meta(meta, kind)
    if errors:
        print(f"error: db-meta in {path} has {len(errors)} problem(s):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 2
    if args.cmd == "validate":
        print(f"db-meta ok ({kind})")
        return 0

    source = args.file or default_source(path)
    if not SOURCE_PATH_RE.match(source):
        print(f"warning: pin source {source!r} is not prototype-lofi/index.html, prototype-hifi/index.html, "
              "or wireframes.html; exported pins will not import into review-feedback.md.", file=sys.stderr)
    path.write_text(inject(html, {"kind": kind, "file": source}), encoding="utf-8")
    print(f"injected studio runtime into {path} ({kind}, source {source})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
