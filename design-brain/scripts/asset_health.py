"""Check the selected design against formal versions. No writes or remote calls."""
import argparse
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

import history

STAGES = {"flow": "ux-flow.md", "lofi": "prototype-lofi", "hifi": "prototype-hifi"}
SOURCES = ("discovery.md", "decisions.md", "ux-flow.md")
TARGETS = ("requirement-map.html", "ux-flow.md", "prototype-lofi/", "prototype-hifi/",
           "review-lofi.md", "walkthrough.html", "handoff-spec.md")


def asset_files(folder, stage):
    target = folder / STAGES[stage]
    if target.is_symlink():
        raise ValueError("Linked design file cannot be verified.")
    if stage == "flow":
        if target.is_file():
            yield target
        return
    def fail(error):
        raise error
    for base, dirs, names in os.walk(target, onerror=fail):
        dirs[:] = [name for name in dirs if not name.startswith(".") and name not in ("node_modules", "zoomkit")
                   and not (Path(base) / name).is_symlink()]
        for name in sorted(names):
            path = Path(base) / name
            if name.startswith(".") or path.suffix.lower() not in (".html", ".js", ".mjs", ".css", ".json", ".svg"):
                continue
            if path.is_symlink():
                raise ValueError("Linked design file cannot be verified.")
            yield path


@lru_cache(maxsize=1024)
def _blob(path, size, modified, changed):
    data = path.read_bytes()
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def file_id(path):
    if path.is_symlink():
        raise ValueError("Linked file cannot be verified.")
    stat = path.stat()
    if stat.st_size > history.MAX_BYTES:
        raise ValueError("File exceeds the history limit.")
    return _blob(path, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)


def source_ids(folder):
    """Keep only content identities. Addition and removal also change the comparison."""
    return {name: file_id(folder / name) for name in SOURCES
            if (folder / name).is_file() or (folder / name).is_symlink()}


def fingerprint(folder, stage):
    """Git blob identities also work offline, independent of file dates."""
    return {path.relative_to(folder).as_posix(): file_id(path) for path in asset_files(folder, stage)}


@lru_cache(maxsize=128)
def _manifest(root, commit, folder):
    prefix = folder + "/"
    raw = history._git(root, "ls-tree", "-rz", commit, "--", folder)
    files = {}
    for entry in raw.split(b"\0"):
        if entry:
            info, path = entry.decode().split("\t", 1)
            files[path[len(prefix):]] = info.split()[2]
    return files


def _baselines(versions, stages):
    # Handoff shares a stage with Hi-fi. Editing the spec must not advance the prototype.
    refs = {name: entries[0]["version"] for stage in stages
            for name, entries in stage.get("history", {}).items() if entries}
    for version in reversed(versions):
        for path in version.get("confirmed", []):
            name = path.removesuffix("index.html") if path.endswith("/index.html") else path
            if name in ("prototype-lofi", "prototype-hifi"):
                name += "/"
            if int(refs.get(name, "v0")[1:]) < int(version["version"][1:]):
                refs[name] = version["version"]
    return refs


def _source_gaps(root, folder, versions, refs, sources):
    """Compare each output with its own last saved or explicitly reviewed inputs."""
    by_version = {v["version"]: v for v in versions}
    gaps = []
    for name in TARGETS:
        path = name + "index.html" if name.endswith("/") else name
        if not (folder / path).is_file() or name not in refs:
            continue
        base = by_version[refs[name]]
        previous = _manifest(root, base["commit"], base["folder"])
        inputs = ("discovery.md",) if name == "requirement-map.html" else SOURCES
        changed = [key for key in inputs if key != name and previous.get(key) != sources.get(key)]
        if changed:
            gaps.append({"stage": history._stage_of(path), "target": path, "baseline": base["version"],
                         "changed": changed})
    return gaps


def _inspect_versions(root, req, versions, stages):
    folder = Path(root, "workspaces", req["folder"])
    present = {stage for stage, path in STAGES.items()
               if (folder / (path if stage == "flow" else path + "/index.html")).is_file()}
    result = {"state": "unchecked", "reasons": [], "versions": {}, "figma": "unchecked",
              "sources": None, "source_gaps": []}
    try:
        result["sources"] = source_ids(folder)
        if not versions:
            return result
        refs = _baselines(versions, stages)
        result["source_gaps"] = _source_gaps(root, folder, versions, refs, result["sources"])
        if not present:
            return result
        manifest = _manifest(root, versions[-1]["commit"], versions[-1]["folder"])
        changed = set()
        for stage in present:
            prefix = STAGES[stage]
            actual = fingerprint(folder, stage)
            expected = {path: oid for path, oid in manifest.items() if path == prefix or (
                path.startswith(prefix + "/") and Path(path).suffix.lower() in (".html", ".js", ".mjs", ".css", ".json", ".svg"))}
            if actual != expected:
                changed.add(stage)
        latest = {s: int(refs.get(STAGES[s] + ("" if s == "flow" else "/"), "v0")[1:]) for s in present}
        result["versions"] = {stage: ("current" if stage in changed else f"v{v}" if v else "")
                              for stage, v in latest.items()}
        for earlier, later in (("flow", "lofi"), ("flow", "hifi"), ("lofi", "hifi")):
            if earlier not in present or later not in present:
                continue
            if earlier in changed or latest.get(earlier, 0) > latest.get(later, 0):
                source = next((v for v in versions if v["version"] == result["versions"].get(earlier)), {})
                result["reasons"].append({"from": earlier, "to": later, "summary": source.get("summary", ""),
                                          "affected": source.get("affects", [])})
        result["state"] = "review" if result["reasons"] else "unchecked" if changed else "no_known_gap"
    except (OSError, ValueError, history.HistoryError) as exc:
        result["reason"] = str(exc)
    return result


def inspect_assets(root, req, versions, stages, *, details=False):
    import behavior
    from review_files import linked_reviews
    result = _inspect_versions(root, req, versions, stages)
    folder = Path(root, "workspaces", req["folder"]).absolute()
    result["checks"] = behavior.evidence(folder, result["versions"], result["sources"])
    if details:
        result["requirements"] = behavior.requirement_outcomes(folder, result["checks"])
    try:
        for review in linked_reviews(root, folder):
            label = review.relative_to(Path(root).absolute()).as_posix()
            rows = behavior.evidence(review, {}, result["sources"], origin=folder)
            if not rows or any(c["status"] == "unchecked" for c in rows):
                result["state"] = "review"
            if not rows:
                result["review_unavailable"] = True
            for row in rows:
                row["review_copy"] = label
            result["checks"].extend(rows)
            if details:
                result["requirements"].extend(dict(item, review_copy=label)
                                              for item in behavior.requirement_outcomes(review, rows))
    except (OSError, ValueError):
        result.update(state="review", review_unavailable=True)
    if result["source_gaps"] or any(c["status"] in ("failed", "recheck") for c in result["checks"]):
        result["state"] = "review"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--requirement", required=True)
    args = parser.parse_args()
    os.environ["DESIGN_BRAIN_WORKSPACE"] = os.path.realpath(args.root)
    import board
    from wb_index import _folder_requirement
    req = _folder_requirement(args.requirement)
    versions, stages = [], []
    if req["record_id"] and board._history_state()[0]:
        versions, stale = board._history_of(req, board._history_token())
        stages = stale["stages"] if stale else []
    result = inspect_assets(board.ROOT, req, versions, stages, details=True)
    # Keep single-requirement handoff checks local. Peer lookup is a separate read.
    import decision_evidence
    from wb_index import parse_decisions
    decisions = []
    for d in parse_decisions([req]):
        if d["src"] != req["folder"] and d["requirement"] != req["id"]:
            continue
        d["requirement_id"] = req["id"]
        ref = d["record_id"] or d["id"]
        d["checks"] = [c for c in result["checks"] if c.get("decision") == ref]
        decisions.append(d)
    req["detail"] = {"health": result}
    decision_evidence.attach([req], decisions)
    result["delivery"] = req["detail"]["delivery"]
    result["evidence_gap"] = req["detail"].get("evidence_gap", False)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
