"""Check the selected design against formal versions. No writes or remote calls."""
import argparse
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

import history

STAGES = {"flow": "ux-flow.md", "lofi": "prototype-lofi", "hifi": "prototype-hifi"}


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


def fingerprint(folder, stage):
    """Git blob identities also work offline, independent of file dates."""
    result = {}
    for path in asset_files(folder, stage):
        stat = path.stat()
        if stat.st_size > history.MAX_BYTES:
            raise ValueError("Design file exceeds the history limit.")
        result[path.relative_to(folder).as_posix()] = _blob(
            path, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
    return result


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


def _inspect_versions(root, req, versions, stages):
    folder = Path(root, "workspaces", req["folder"])
    present = {stage for stage, path in STAGES.items()
               if (folder / (path if stage == "flow" else path + "/index.html")).is_file()}
    result = {"state": "unchecked", "reasons": [], "versions": {}, "figma": "unchecked"}
    if not versions or not present:
        return result
    try:
        manifest = _manifest(root, versions[-1]["commit"], versions[-1]["folder"])
        changed = set()
        for stage in present:
            prefix = STAGES[stage]
            actual = fingerprint(folder, stage)
            expected = {path: oid for path, oid in manifest.items() if path == prefix or (
                path.startswith(prefix + "/") and Path(path).suffix.lower() in (".html", ".js", ".mjs", ".css", ".json", ".svg"))}
            if actual != expected:
                changed.add(stage)
        latest = {n["stage"]: max(n["versions"], default=0) for n in stages if n["stage"] in present}
        for version in versions:
            number = int(version["version"][1:])
            for path in version.get("affects", []):
                stage = history._stage_of(path)
                if stage in present and path.endswith((".js", ".html", ".md", ".json", ".css", ".mjs")):
                    latest[stage] = max(latest.get(stage, 0), number)
            for path in version.get("confirmed", []):
                for stage in present:
                    if path in (STAGES[stage], STAGES[stage] + "/index.html"):
                        latest[stage] = max(latest.get(stage, 0), int(version["version"][1:]))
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


def inspect_assets(root, req, versions, stages):
    import behavior
    result = _inspect_versions(root, req, versions, stages)
    folder = Path(root, "workspaces", req["folder"])
    result["checks"] = behavior.evidence(folder, result["versions"])
    if any(c["status"] == "failed" for c in result["checks"]):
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
    print(json.dumps(inspect_assets(board.ROOT, req, versions, stages), ensure_ascii=False))


if __name__ == "__main__":
    main()
