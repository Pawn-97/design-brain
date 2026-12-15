#!/usr/bin/env python3
"""Local morning-brief evidence and source checkpoints. Does not call any connector."""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO

if __name__ == "__main__" and "--root" in sys.argv[:-1]:
    os.environ["DESIGN_BRAIN_WORKSPACE"] = os.path.abspath(sys.argv[sys.argv.index("--root") + 1])

import history
from schema import CLOSED, FEEDBACK_FILE, PENDING, RECORD_FILES, REQUIREMENT_FIELD, REQUIREMENT_ID
from wb_index import _parse_items, parse_decisions, parse_requirements, resolve_requirement
from wb_memory import write_today
from wb_records import (
    DECISIONS, ITEMS, PROFILE, ROOT, TODAY, WORKSPACE, _clean, _now, _read, _skip_dir,
    _strip_fences, _write, _ws_file, append_update, archives, read_batch, workspace_lock,
)
from wb_requirements import backfill_requirement_ids
from wb_research import effective_capabilities, upgrade_report
from wb_roadmap import parse_snapshot, roadmap_row_name

STATE = Path(ROOT, ".design-brain", "brief.json")
SOURCES = ("meetings", "chat", "docs", "other")
STAMP = "%Y-%m-%d %H:%M"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def load():
    if STATE.is_symlink() or STATE.parent.is_symlink():
        raise ValueError("Brief metadata must stay inside the workspace.")
    # Always re-read the checkpoint under the lock, even in a cached batch.
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    if not isinstance(state, dict):
        raise ValueError("Unreadable brief metadata. Check the last successful window before continuing.")
    return state


def save(state):
    STATE.parent.mkdir(exist_ok=True)
    history._ignore_in_designer_git(ROOT)
    content = json.dumps(state, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    if content != _read(STATE):
        _write(STATE, content)


def _stamp(path):
    st = os.stat(path)
    return [st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def inventory():
    """Discover nested requirements once. Keep failed paths separate from deletions."""
    folders, assets, gaps, loose = {}, {}, [], []
    def problem(exc):
        gaps.append(os.path.relpath(exc.filename or WORKSPACE, WORKSPACE))

    for top, dirs, files in os.walk(WORKSPACE, onerror=problem):
        rel = os.path.relpath(top, WORKSPACE)
        dirs[:] = sorted(d for d in dirs if not _skip_dir(d) and not os.path.islink(os.path.join(top, d))
                         and d not in ("materials", "zoomkit"))
        parent = os.path.dirname(top)
        owner = rel if "status.md" in files else folders.get(parent)
        folders[top] = owner
        if owner == rel:
            assets[owner] = {}
        if not owner:
            if any(n in files for n in ("discovery.md", "INPUT.md", "wireframes.html", "ux-flow.md")):
                loose.append(rel)
            continue
        for name in sorted(files):
            if name in RECORD_FILES or name in (FEEDBACK_FILE, "research.md", "behavior-results.json") or name.startswith((".", "_")):
                continue
            path = os.path.join(top, name)
            if name.endswith(".tmp") or os.path.islink(path):
                continue
            try:
                info = _stamp(path)
                if os.path.isfile(path):
                    if not os.access(path, os.R_OK):
                        gaps.append(os.path.relpath(path, WORKSPACE))
                        continue
                    assets[owner][os.path.relpath(path, WORKSPACE)] = info
            except OSError as exc:
                problem(exc)
    return assets, gaps, loose


def _links_need_repair(path):
    return any(m[1] not in ("", "—") and not REQUIREMENT_ID.fullmatch(m[1])
               for m in REQUIREMENT_FIELD.finditer(_strip_fences(_read(path))))


def _repair(state, reqs):
    # Archive imports are rare. Check cheap file stamps before opening old records.
    paths = [ITEMS, DECISIONS] + archives("open-items") + archives("decisions")
    paths += [os.path.join(WORKSPACE, r["folder"], "decisions.md") for r in reqs]
    stamps = {os.path.relpath(p, ROOT): _stamp(p) for p in paths if os.path.isfile(p)}
    previous = state.get("links", {})
    changed = [os.path.join(ROOT, p) for p, sig in stamps.items() if previous.get(p) != sig]
    names = {row["name"] for row in parse_snapshot()[0]}
    if ("links" not in state or any(not r["record_id"] or
            (r["name"] in names and not roadmap_row_name(r["roadmap"])) for r in reqs)
            or any(_links_need_repair(p) for p in changed)):
        # Reopen records under the write lock, never apply stale text from the discovery scan.
        with read_batch():
            result = backfill_requirement_ids()
        state["links"] = {os.path.relpath(p, ROOT): _stamp(p) for p in paths if os.path.isfile(p)}
        return result
    state["links"] = stamps
    return None


def _windows(state, now):
    start = now - timedelta(days=1)
    while start.weekday() >= 5:
        start -= timedelta(days=1)
    fallback = start.strftime("%Y-%m-%d 09:00")
    match = re.search(r"^> Generated (\d{4}-\d\d-\d\d \d\d:\d\d)", _read(TODAY), re.M)
    if match:
        fallback = match[1]
    elif os.path.isfile(TODAY):
        fallback = datetime.fromtimestamp(os.path.getmtime(TODAY)).strftime(STAMP)
    return {key: state.get("through", {}).get(key, fallback) for key in SOURCES}


def _due(stamp, now):
    match = re.match(r"\d{4}-\d\d-\d\d(?: \d\d:\d\d)?", stamp)
    try:
        return not match or now - datetime.fromisoformat(match[0]) > timedelta(days=3)
    except ValueError:
        return True


def _work(reqs, active, now, query=""):
    items = _parse_items(ITEMS)
    if query and "https://" in query:
        for path in archives("open-items"):
            items.extend(_parse_items(path))
    decisions = parse_decisions(reqs, archived=bool(query and "https://" in query))
    results = []
    for row in items + decisions:
        target = resolve_requirement(row["requirement"], reqs, legacy_decision="points" in row)
        rid = target["id"] if target else row["requirement"]
        if query:
            if (query.casefold() not in json.dumps(row, ensure_ascii=False).casefold() and rid != query
                    and not (target and target["name"].casefold() == query.casefold())):
                continue
        elif not (row["open"] or row.get("proposed")) or not (rid in active or _due(row["checked"], now)):
            continue
        results.append({"id": row.get("record_id") or row["id"], "title": row["title"],
                        "requirement": rid, "source": row["source"], "status": row["status"],
                        "since": row["checked"] or row.get("first_seen") or row.get("date"),
                        "first_seen": row.get("first_seen") or row.get("date")})
        if query:
            if "points" in row:
                results[-1].update(points=row["points"], impact=row["impact"])
            else:
                results[-1]["note"] = row["note"]
            results[-1]["latest"] = row["updates"][-1:]
    return results


def _delta(current, previous):
    return {"added": sorted(current.keys() - previous.keys()),
            "modified": sorted(p for p in current.keys() & previous.keys() if current[p] != previous[p]),
            "deleted": sorted(previous.keys() - current.keys())}


def prepare(mode="full", now=None, query="", activity=()):
    if not now:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
        timezone = re.search(r"^- Timezone:[ \t]*(.+)$", _read(PROFILE), re.M)
        try:
            zone = ZoneInfo(timezone[1].strip()) if timezone else None
        except (ZoneInfoNotFoundError, ValueError):
            zone = None
        now = datetime.now(zone).replace(tzinfo=None)
    state = load()
    output = {"mode": mode, "access": effective_capabilities()}
    if mode == "boards":
        return {**output, "boards": state.get("boards", {})}
    if query:
        with read_batch():
            reqs = parse_requirements(assets=False, archived=False)
            matches = [r for r in reqs if query.casefold() in (r["name"] + " " + r["id"] + " " +
                       r["discussion"] + " " + r["roadmap"] + " " + str(r["links"])).casefold()]
            meetings = [line for line in _read(os.path.join(ROOT, "records/meetings.md")).splitlines()
                        if line.startswith("|") and query.casefold() in line.casefold()]
            evidence = _work(reqs, set(), now, query)
            linked = {entry["requirement"] for entry in evidence}
            linked.update(r["id"] for r in reqs if any(r["id"] in line for line in meetings))
            return {"matches": [{"id": r["id"], "name": r["name"], "situation": r["situation"]}
                                for r in reqs if r["id"] in linked or r in matches],
                    "meetings": meetings, "evidence": evidence}
    if mode == "full":
        import archive
        with redirect_stdout(StringIO()):
            output["archived"] = archive.run(today=now.date())
    with read_batch():
        assets, gaps, loose = inventory()
        reqs = parse_requirements(folders=sorted(assets), assets=False, archived=False)
        if mode == "full":
            if "links" not in state:
                output["upgrade"] = [r for r in upgrade_report()["requirements"] if r["tracking_retired"] or r["pending"]]
            output["repair"] = _repair(state, reqs)
            if output["repair"]:
                with read_batch():
                    reqs = parse_requirements(folders=sorted(assets), assets=False, archived=False)
        previous = state.get("files", {})
        changes, pending, restricted = [], [], {}
        active = set(activity)
        records = [ITEMS, DECISIONS]
        for r in reqs:
            rid = r["id"]
            folder = r["folder"]
            records.extend(os.path.join(WORKSPACE, folder, name) for name in ("status.md", "decisions.md"))
            denied = [name for name, settings in effective_capabilities(r).items() if settings["value"] == "Off"]
            if denied:
                restricted[rid] = denied
            if r["column"] == CLOSED:
                continue
            if any(p == "." or p == folder or p.startswith(folder + os.sep) for p in gaps):
                continue
            delta = _delta(assets[folder], previous.get(rid, {}))
            if any(delta.values()):
                active.add(rid)
                changes.append({"id": rid, "name": r["name"], **delta})
        for path in records:
            for i, line in enumerate(_read(path).splitlines(), 1):
                if PENDING in line:
                    pending.append({"path": os.path.relpath(path, ROOT), "line": i, "text": line.strip()})
        output.update(recheck=_work(reqs, active, now, query), gaps=gaps, restricted=restricted)
        output["notes"] = pending
        output["requirements"] = [[r["id"], r["name"]] for r in reqs if r["column"] != CLOSED]
        if mode != "full":
            return output
        windows = _windows(state, now)
        output.update(windows=windows, through=now.strftime(STAMP), changes=changes,
                      unmatched=loose, boards=state.get("boards", {}))
        # One in-flight inventory. A second prepare invalidates stale writes, never confirmed work.
        token = digest([assets, windows, output["through"], previous])
        output["scan"] = token
        with workspace_lock():
            latest = load()
            if latest.get("files", {}) != previous or latest.get("through") != state.get("through"):
                raise ValueError("Another brief finished. Refresh before writing.")
            latest.update(links=state["links"], through=windows, pending={"scan": token, "through": output["through"],
                          "windows": windows, "files": {r["id"]: assets[r["folder"]] for r in reqs
                          if r["column"] != CLOSED}, "gaps": gaps})
            save(latest)
        return output


def progress(data):
    """Acknowledge only reviewed data from this scan. No checkpoint on an unreadable tree."""
    with workspace_lock():
        state = load()
        scan = state.get("pending", {})
        if not scan or scan["scan"] != data.get("scan"):
            raise ValueError("Outdated brief scan. Prepare again.")
        reqs = parse_requirements(assets=False, archived=False)
        written = []
        for rid, summary in data.get("reviewed", {}).items():
            req = next((r for r in reqs if r["id"] == rid), None)
            if not req or rid not in scan["files"] or req["column"] == CLOSED:
                raise ValueError("Unknown or closed requirement.")
            if any(p == "." or p.startswith(req["folder"] + os.sep) or p == req["folder"] for p in scan["gaps"]):
                continue
            current = scan["files"][rid]
            prior = state.setdefault("files", {}).get(rid, {})
            if current == prior:
                continue
            situation = ""
            if isinstance(summary, dict):
                situation = _clean(summary.get("situation"), 500)
                summary = summary.get("summary", "")
            if not isinstance(summary, str):
                raise ValueError("Provide a progress summary or an empty string.")
            text = _clean(summary, 500)
            if text or situation:
                path = _ws_file(req["folder"], "status.md")
                md = _read(path)
                line = f"- {_now()[0]} · workspace · Design progress: {text}"
                if text and line not in md.splitlines():
                    md = append_update(md, line)
                if situation:
                    match = re.search(r"^## Current situation[ \t]*\n(.*?)(?=^## |\Z)", _strip_fences(md), re.M | re.S)
                    if match:
                        md = md[:match.start(1)] + "\n" + situation + "\n\n" + md[match.end(1):]
                if md != _read(path):
                    _write(path, md)
                    written.append(rid)
            state["files"][rid] = current
        save(state)
        return {"written": written}


def publish(data):
    state = load()
    scan = state.get("pending", {})
    if not scan or data.get("scan") != scan["scan"]:
        raise ValueError("Prepare a current scan before publishing.")
    complete = data.get("complete", [])
    if not isinstance(complete, list) or any(k not in SOURCES for k in complete):
        raise ValueError("Unknown coverage source.")
    today = data["today"]
    if isinstance(today, dict) and isinstance(today.get("top_items"), list):
        # Remove literal replays only. Similar-looking actions may have different owners or consequences.
        lines = [_clean(text, 600) for text in today["top_items"]]
        today = {**today, "top_items": list(dict.fromkeys(line for line in lines if line))}
    if not isinstance(today, dict) or len(today.get("top_items") or []) > 3:
        raise ValueError("Expected a Today object with at most three priorities.")
    gaps = set(SOURCES) - set(complete)
    if (gaps or scan["gaps"]) and not today.get("not_retrieved"):
        raise ValueError("Describe the missing coverage in not_retrieved.")
    with workspace_lock():
        state = load()
        if state.get("pending") != scan:
            raise ValueError("Another scan started. Coverage was not advanced.")
        result = write_today(today, locked=True)
        state["through"] = {k: scan["through"] if k in complete else v for k, v in scan["windows"].items()}
        state.pop("pending")
        save(state)
    return result


def requests(data):
    """Return only uncovered reads, keeping different queries, intervals and failed reads distinct."""
    def instant(value):
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            raise ValueError("Use UTC or explicit offsets for evidence windows.")
        return stamp

    confirmed = {}
    for read in data.get("checked", []):
        if read["status"] in ("ok", "empty"):
            key = (read["source"], read["target"])
            confirmed.setdefault(key, []).append((instant(read["start"]), instant(read["end"])))
    reads = []
    for request in data["requests"]:
        key = (request["source"], request["target"])
        start, end = instant(request["start"]), instant(request["end"])
        if start > end:
            raise ValueError("Invalid read interval.")
        if any(a <= start and end <= b for a, b in confirmed.get(key, [])):
            continue
        if any((r["source"], r["target"]) == key and instant(r["start"]) <= start and
               instant(r["end"]) >= end for r in reads):
            continue
        reads = [r for r in reads if (r["source"], r["target"]) != key
                 or instant(r["start"]) < start or instant(r["end"]) > end]
        reads.append(request)
    return reads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "lookup", "progress", "publish", "boards", "requests"))
    parser.add_argument("--root")
    parser.add_argument("--mode", choices=("full", "items", "boards"), default="full")
    parser.add_argument("--query", default="")
    parser.add_argument("--activity", nargs="*", default=[])
    args = parser.parse_args()
    if not os.path.isfile(PROFILE):
        parser.error("No workspace profile.")
    try:
        if args.action == "prepare":
            result = prepare(args.mode, activity=args.activity)
        elif args.action == "lookup":
            if not args.query:
                parser.error("Provide a source, requirement or topic.")
            result = prepare("items", query=args.query)
        elif args.action == "requests":
            result = requests(json.load(sys.stdin))
        elif args.action == "boards":
            from brief_boards import sync
            result = sync(json.load(sys.stdin))
        else:
            result = (progress if args.action == "progress" else publish)(json.load(sys.stdin))
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
