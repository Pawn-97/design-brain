#!/usr/bin/env python3
"""Design Git: version history of requirement folders, kept apart from any git repository of the designer's.

The repository is <workspace>/.design-brain/history.git; the work tree is the workspace. Every call runs
`git --git-dir=<that> --work-tree=<workspace>` with a fixed identity, no hooks, and no signing, as an argument
list (never a shell). The designer never runs git; skills call this through `workbench.py history`.

Two kinds of commits, one requirement folder each (rules/formats.md, "Version history"):
- autosave: the prompt hook commits any requirement folder that changed since its last commit. No tag.
- formal version: tag <ID>/v<N>, made at Pause 1, Pause 2, hi-fi done, and after an iteration.

Not versioned: materials/, prototype-hifi/zoomkit/, node_modules/, hidden files, symlinks, files over 5 MB.
The designer's own .gitignore files do not apply: this script picks the files and adds them with -f.

Commands (all take --root <workspace>):
  snapshot --requirement <ID> --stage <s> --trigger <t> --summary <text> [--affects f ...] [--confirmed f ...]
           [--reentered <stage>]     make a formal version; prints the version or "no changes"
  autosave                           commit every changed requirement folder (used by hooks/prompt_submit.py)
  list --requirement <ID>            formal versions, each with the autosaves after it (JSON)
  show --requirement <ID> --version <vN|commit> --path <file in the folder>   print an old file
  files --requirement <ID> --version <vN|commit>   list the files in that version (JSON)
  diff --requirement <ID> --from <vN|commit> --to <vN|commit|current> [--path <file>]
  stale --requirement <ID>           stage states from formal versions (JSON)
  init [--dry-run]                   save a baseline (v1) for requirements that have no version yet
There is no restore: going back to vN is an iteration (design-brain reads old files with show, trigger revert vN).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager

if os.name != "nt":
    import fcntl

GIT_DIR = ".design-brain/history.git"
LOCK = ".design-brain/history.lock"
STATE = "design-brain-state.json"      # file fingerprints, kept inside the git dir
MAX_BYTES = 5 * 1024 * 1024
SKIP_DIR_NAMES = {"node_modules", ".git", "sources", "_trace", "_state", "_eval", "_output", "evidence"}
EXCLUDED = ("materials", "prototype-hifi/zoomkit")      # relative to the requirement folder
REQUIREMENT_ID = re.compile(r"req-\d{4}-\d{2,}")
ID_FIELD = re.compile(r"^- ID:[ \t]*(req-\d{4}-\d{2,})[ \t]*$", re.M)
VERSION = re.compile(r"v([1-9]\d{0,3})")
COMMIT = re.compile(r"[0-9a-f]{7,40}")
STAGES = ("research", "direction", "flow", "lofi", "review", "hifi")
STAGE_FILES = {
    "research": ("research.md", "discovery.md", "data-report.md", "requirement-map.html"),
    "direction": ("wireframes.html",),
    "flow": ("ux-flow.md",),
    "lofi": ("prototype-lofi/",),
    "review": ("review-lofi.md", "walkthrough.html"),
    "hifi": ("prototype-hifi/", "handoff-spec.md"),
}
TRIGGER = re.compile(r"(milestone (pause-1|pause-2|hifi)|feedback FB-\d+|decision \d{4}-\d{2}-\d{2}"
                     r"|designer|revert v[1-9]\d*|baseline)")
TRAILERS = ("Folder", "Stage", "Trigger", "Re-entered", "Affects", "Confirmed", "Skipped", "Session", "Prototype-label")
SESSION = re.compile(r"[A-Za-z0-9_-]{8,80}")
GIT_ENV_DROP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                "GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_NAMESPACE", "GIT_CEILING_DIRECTORIES")


class HistoryError(ValueError):
    pass


# ---------- git ----------

def git_available():
    return shutil.which("git") is not None


def _env():
    env = {k: v for k, v in os.environ.items() if k not in GIT_ENV_DROP}
    env.update({"GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1"})
    return env


def _git(root, *args, input_bytes=None, ok=(0,)):
    """Run git on the history repository. Returns stdout bytes; raises HistoryError on an unexpected status."""
    cmd = [shutil.which("git") or "git", "--literal-pathspecs", f"--git-dir={os.path.join(root, GIT_DIR)}", f"--work-tree={root}",
           "-c", "user.name=Design Brain", "-c", "user.email=design-brain@localhost",
           "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", "-c", f"core.hooksPath={os.devnull}",
           "-c", "core.autocrlf=false", "-c", "core.quotepath=false", "-c", "gc.auto=0", *args]
    result = subprocess.run(cmd, cwd=root, input=input_bytes, capture_output=True, env=_env(), check=False)
    if result.returncode not in ok:
        raise HistoryError(f"git {args[0]} failed: {result.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return result.stdout if ok == (0,) else (result.returncode, result.stdout)


def _ready(root):
    return os.path.isfile(os.path.join(root, GIT_DIR, "HEAD"))


def ensure_repo(root):
    if not git_available():
        raise HistoryError("Version history is off: git was not found. On a Mac, run `xcode-select --install`.")
    path = os.path.join(root, GIT_DIR)
    if _ready(root):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run([shutil.which("git"), "init", "-q", "--bare", path], check=True, env=_env(), capture_output=True)
    with open(os.path.join(path, "info", "exclude"), "w", encoding="utf-8") as f:
        f.write("# Design Brain history: only requirement folders under workspaces/ (files are chosen by history.py)\n/*\n!/workspaces/\n")
    _ignore_in_designer_git(root)


IGNORE_LINES = ("history.git/", "history.lock", "active-requirements.json", "sessions.json", "brief.json", "drafts/")


def _ignore_in_designer_git(root):
    """Keep the history repository out of the designer's own git without touching their root .gitignore:
    add the lines to .design-brain/.gitignore (created if missing, existing lines kept)."""
    path = os.path.join(root, ".design-brain", ".gitignore")
    try:
        with open(path, encoding="utf-8") as f:
            current = f.read()
    except OSError:
        current = ""
    missing = [line for line in IGNORE_LINES if line not in current.splitlines()]
    if missing:
        with open(path, "a", encoding="utf-8") as f:
            if current and not current.endswith("\n"):
                f.write("\n")
            if not current:
                f.write("# Design Brain machine state (version history, conversation records); never commit it\n")
            f.write("\n".join(missing) + "\n")


@contextmanager
def _locked(root, wait=10.0):
    """One writer at a time across conversations. Gives up after `wait` seconds."""
    path = os.path.join(root, LOCK)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a+b") as handle:
        if os.name != "nt":
            deadline = time.monotonic() + wait
            while True:
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise HistoryError("Version history is busy in another conversation; try again.")
                    time.sleep(0.05)
        yield


# ---------- requirement folders ----------

def _skip_dir(name):
    return name in SKIP_DIR_NAMES or name.startswith((".", "_")) or "archive" in name.lower()


def requirements(root):
    """{ID: folder relative to the workspace (posix)} for every status.md with an ID under workspaces/."""
    base = os.path.join(root, "workspaces")
    out = {}
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if not _skip_dir(d))
        if "status.md" not in filenames:
            continue
        try:
            with open(os.path.join(dirpath, "status.md"), encoding="utf-8") as f:
                top = f.read(4000).split("\n## ", 1)[0]
        except OSError:
            continue
        m = ID_FIELD.search(top)
        if m and m.group(1) not in out:
            out[m.group(1)] = os.path.relpath(dirpath, root).replace(os.sep, "/")
    return out


def _folder(root, req_id):
    if not REQUIREMENT_ID.fullmatch(req_id or ""):
        raise HistoryError("Give the requirement ID, like req-2612-01.")
    folder = requirements(root).get(req_id)
    if not folder:
        raise HistoryError(f"Can't find a requirement folder with ID {req_id}.")
    real = os.path.realpath(os.path.join(root, folder))
    if not real.startswith(os.path.realpath(os.path.join(root, "workspaces")) + os.sep):
        raise HistoryError("This requirement folder is outside workspaces/.")
    return folder


def _files(root, folder):
    """(files to version, skipped large files) as paths relative to the workspace."""
    keep, skipped = [], []
    top = os.path.join(root, folder)
    for dirpath, dirnames, filenames in os.walk(top):
        rel_dir = os.path.relpath(dirpath, top).replace(os.sep, "/")
        rel_dir = "" if rel_dir == "." else rel_dir + "/"
        dirnames[:] = sorted(
            d for d in dirnames
            if not d.startswith(".") and d != "node_modules" and (rel_dir + d) not in EXCLUDED
            and not os.path.islink(os.path.join(dirpath, d))
            and not os.path.isfile(os.path.join(dirpath, d, "status.md")))   # a nested requirement keeps its own history
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            if name.startswith(".") or name.endswith(".tmp") or os.path.islink(path) or not os.path.isfile(path):
                continue
            rel = f"{folder}/{rel_dir}{name}"
            if os.path.getsize(path) > MAX_BYTES:
                skipped.append(rel)
            else:
                keep.append(rel)
    return keep, skipped


def _fingerprint(root, files):
    out = []
    for rel in files:
        st = os.stat(os.path.join(root, rel))
        out.append([rel, st.st_size, st.st_mtime_ns])
    return out


def _state(root):
    try:
        with open(os.path.join(root, GIT_DIR, STATE), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_state(root, data):
    path = os.path.join(root, GIT_DIR, STATE)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(path + ".tmp", path)


def _stage(root, folder):
    """Make the index for this folder exactly the chosen files. Returns (changed?, skipped)."""
    files, skipped = _files(root, folder)
    _git(root, "rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", folder)
    _pathspec(root, ("add", "-f"), files)
    code, _ = _git(root, "diff", "--cached", "--quiet", "--", folder, ok=(0, 1))
    return code == 1, files, skipped


def _pathspec(root, command, paths):
    if paths:
        _git(root, *command, "--pathspec-from-file=-", "--pathspec-file-nul", input_bytes="\0".join(paths).encode())


def _quick_stage(root, folder, files, current, previous):
    """Autosave: stage only what the fingerprint says changed. A folder seen for the first time is staged in full."""
    if not previous:
        _git(root, "rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", folder)
        _pathspec(root, ("add", "-f"), files)
        return
    before = {tuple(e) for e in previous}
    gone = sorted({e[0] for e in before} - set(files))
    _pathspec(root, ("rm", "-q", "--cached", "--ignore-unmatch"), gone)
    _pathspec(root, ("add", "-f"), [e[0] for e in current if tuple(e) not in before])


def _head(root):
    code, out = _git(root, "rev-parse", "-q", "--verify", "HEAD^{commit}", ok=(0, 1))
    return out.decode().strip() if code == 0 else ""


def _commit(root, message, allow_empty=False):
    args = ["commit", "-q", "--no-verify", "-F", "-"] + (["--allow-empty"] if allow_empty else [])
    _git(root, *args, input_bytes=message.encode("utf-8"))
    return _head(root)


# ---------- reading commits ----------

def _log(root, req_id):
    """Commits for one requirement, oldest first: {commit, date, subject, trailers, version, autosave}."""
    if not _ready(root) or not _head(root):
        return []
    raw = _git(root, "log", "--reverse", "--format=%H%x1f%cI%x1f%s%x1f%b%x1e", f"--grep=^{req_id} ", "HEAD")
    tags = {}
    for line in _git(root, "tag", "-l", f"{req_id}/v*", "--format=%(refname:short)%1f%(objectname)").decode().splitlines():
        name, _, sha = line.partition("\x1f")
        m = VERSION.fullmatch(name.rpartition("/")[2])
        if m:
            tags[sha] = int(m.group(1))
    out = []
    for record in raw.decode("utf-8", "replace").split("\x1e"):
        parts = record.strip("\n").split("\x1f")
        if len(parts) < 4 or not parts[2].startswith(req_id + " "):
            continue
        sha, date, subject, body = parts
        trailers = {}
        for line in body.splitlines():
            key, sep, value = line.partition(": ")
            if sep and key in TRAILERS:
                trailers[key] = value.strip()
        out.append({"commit": sha, "date": date, "subject": subject, "trailers": trailers,
                    "version": tags.get(sha), "autosave": subject == f"{req_id} autosave"})
    return out


def _split(value):
    return [v.strip() for v in (value or "").split(",") if v.strip() and not v.strip().startswith("(")]


def list_versions(root, req_id):
    formal = []
    loose = []
    for c in _log(root, req_id):
        if c["version"]:
            t = c["trailers"]
            formal.append({"version": f"v{c['version']}", "tag": f"{req_id}/v{c['version']}", "commit": c["commit"],
                           "date": c["date"], "summary": c["subject"].split(" · ", 1)[-1] if " · " in c["subject"] else "",
                           "prototype_label": t.get("Prototype-label", ""),
                           "stage": t.get("Stage", ""), "trigger": t.get("Trigger", ""), "reentered": t.get("Re-entered", ""),
                           "affects": _split(t.get("Affects")), "confirmed": _split(t.get("Confirmed")),
                           "skipped": [s.strip() for s in (t.get("Skipped") or "").split(",") if s.strip()],
                           "folder": t.get("Folder", ""), "session": t.get("Session", ""), "autosaves": []})
        elif c["autosave"]:
            item = {"commit": c["commit"], "date": c["date"]}
            (formal[-1]["autosaves"] if formal else loose).append(item)
    return {"requirement": req_id, "versions": formal, "autosaves_before_v1": loose}


def _resolve(root, req_id, ref):
    """A version (vN) or a commit of this requirement → (commit, folder at that commit)."""
    commits = _log(root, req_id)
    if VERSION.fullmatch(ref or ""):
        n = int(ref[1:])
        match = [c for c in commits if c["version"] == n]
    elif COMMIT.fullmatch(ref or ""):
        match = [c for c in commits if c["commit"].startswith(ref)]
    else:
        raise HistoryError("Give a version like v3 or a commit id.")
    if len(match) != 1:
        raise HistoryError(f"Can't find {ref} for {req_id}.")
    folder = match[0]["trailers"].get("Folder", "")
    if not folder.startswith("workspaces/") or ".." in folder.split("/"):
        raise HistoryError("This version has no recorded folder.")
    return match[0]["commit"], folder


def _clean_path(path):
    parts = (path or "").replace("\\", "/").split("/")
    if not path or os.path.isabs(path) or any(p in ("", ".", "..") or p.startswith(".") for p in parts):
        raise HistoryError("Give a file path inside the requirement folder.")
    return "/".join(parts)


def show(root, req_id, ref, path):
    commit, folder = _resolve(root, req_id, ref)
    code, data = _git(root, "show", f"{commit}:{folder}/{_clean_path(path)}", ok=(0, 128))
    if code != 0:
        raise HistoryError(f"{path} is not in {ref}.")
    return data


def files(root, req_id, ref):
    """Paths (relative to the requirement folder) stored in a version."""
    commit, folder = _resolve(root, req_id, ref)
    out = _git(root, "ls-tree", "-r", "-z", "--name-only", commit, "--", folder)
    prefix = folder + "/"
    return sorted(p[len(prefix):] for p in out.decode("utf-8", "replace").split("\0") if p.startswith(prefix))


def diff(root, req_id, a, b, path=None):
    ca, fa = _resolve(root, req_id, a)
    target = []
    if b == "current":
        fb = _folder(root, req_id)
    else:
        cb, fb = _resolve(root, req_id, b)
        target = [cb]
    if fa != fb:
        raise HistoryError("The folder moved between these versions; compare files with show instead.")
    spec = f"{fa}/{_clean_path(path)}" if path else fa
    return _git(root, "diff", "--no-color", "--no-ext-diff", ca, *target, "--", spec).decode("utf-8", "replace")


def _changed(root, before, after, folder):
    if before:
        out = _git(root, "diff", "--name-only", "-z", before, after, "--", folder)
    else:
        out = _git(root, "ls-tree", "-r", "-z", "--name-only", after, "--", folder)
    prefix = folder + "/"
    return {p[len(prefix):] for p in out.decode("utf-8", "replace").split("\0") if p.startswith(prefix)}


def _stage_of(path):
    for stage, names in STAGE_FILES.items():
        if any(path == n or (n.endswith("/") and path.startswith(n)) for n in names):
            return stage
    return None


def _stage_file(path):
    """The stage file a changed path belongs to: prototype-lofi/app.js → prototype-lofi/."""
    for names in STAGE_FILES.values():
        for n in names:
            if path == n or (n.endswith("/") and path.startswith(n)):
                return n
    return None


def stale(root, req_id, *, folder=None):
    """Stage states for the flow chart (D69: no stale marks): not started, skipped, in progress (files exist but are
    in no formal version yet), or done. Each node also lists, per stage file, the formal versions that changed it,
    newest first, so the dashboard can show dated output cards. The name is kept for callers."""
    folder = folder or _folder(root, req_id)
    top = os.path.join(root, folder)
    present = {s: [n for n in STAGE_FILES[s] if os.path.exists(os.path.join(top, n.rstrip("/")))] for s in STAGES}
    versions = [c for c in _log(root, req_id) if c["version"]]
    touched = {s: [] for s in STAGES}     # versions where the stage changed
    history = {}                          # stage file → [{version, date, summary, trigger, session}]
    previous = ""
    for c in versions:
        vfolder = c["trailers"].get("Folder") or folder
        seen = set()
        for path in _changed(root, previous, c["commit"], vfolder):
            stage, name = _stage_of(path), _stage_file(path)
            if stage:
                touched[stage].append(c["version"])
            if name and name not in seen:
                seen.add(name)
                history.setdefault(name, []).append({
                    "version": f"v{c['version']}", "date": c["date"], "path": path if not name.endswith("/") else name + "index.html",
                    "summary": c["subject"].split(" · ", 1)[-1] if " · " in c["subject"] else "",
                    "trigger": c["trailers"].get("Trigger", ""), "session": c["trailers"].get("Session", "")})
        previous = c["commit"]
    out = []
    last_existing = max((i for i, s in enumerate(STAGES) if present[s]), default=-1)
    for i, s in enumerate(STAGES):
        node = {"stage": s, "files": present[s], "versions": sorted(set(touched[s])), "state": "", "reason": None,
                "history": {n: list(reversed(history.get(n, []))) for n in present[s]}}
        if not present[s]:
            node["state"] = "skipped" if i < last_existing and s == "direction" else "not_started"
        elif not touched[s]:
            node["state"] = "in_progress"
        else:
            node["state"] = "done"
        out.append(node)
    return {"requirement": req_id, "versions": [f"v{c['version']}" for c in versions], "stages": out}


# ---------- writing ----------

def _message(req_id, version, summary, folder, stage="", trigger="", reentered="", affects=(), confirmed=(), skipped=(),
             session="", prototype_label=""):
    subject = f"{req_id} v{version} · {summary}" if version else f"{req_id} autosave"
    lines = [f"Folder: {folder}"]
    for key, value in (("Stage", stage), ("Trigger", trigger), ("Re-entered", reentered),
                       ("Affects", ", ".join(affects)), ("Confirmed", ", ".join(confirmed)),
                       ("Skipped", ", ".join(f"{p[len(folder) + 1:]} (>5MB)" for p in skipped)),
                       ("Session", session), ("Prototype-label", prototype_label)):
        if value:
            lines.append(f"{key}: {value}")
    return subject + "\n\n" + "\n".join(lines) + "\n"


def _one_line(text, limit):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def _rel_list(values, folder):
    out = []
    for v in values or []:
        for part in str(v).split(","):
            part = part.strip()
            if part:
                out.append(_clean_path(part[len(folder) + 1:] if part.startswith(folder + "/") else part))
    return out


def snapshot(root, req_id, *, stage, trigger, summary, affects=(), confirmed=(), reentered="", session=None,
             prototype_label=""):
    """Make formal version vN. Returns {"version": "v3", ...} or {"result": "no changes"}.

    The version records the Claude conversation it was made in (CLAUDE_CODE_SESSION_ID), so the dashboard's
    design step can open that conversation (D70)."""
    session = os.environ.get("CLAUDE_CODE_SESSION_ID", "") if session is None else session
    session = session if SESSION.fullmatch(session or "") else ""
    if stage not in STAGES:
        raise HistoryError(f"Stage must be one of: {', '.join(STAGES)}.")
    if not TRIGGER.fullmatch(trigger or ""):
        raise HistoryError("Trigger must be milestone pause-1|pause-2|hifi, feedback FB-n, decision YYYY-MM-DD, "
                           "designer, or revert vN.")
    if reentered and reentered not in STAGES:
        raise HistoryError(f"Re-entered must be one of: {', '.join(STAGES)}.")
    summary = _one_line(summary, 120)
    prototype_label = _one_line(prototype_label, 500)
    if not summary:
        raise HistoryError("Give a one-line summary of this version.")
    ensure_repo(root)
    with _locked(root):
        folder = _folder(root, req_id)
        affects, confirmed = _rel_list(affects, folder), _rel_list(confirmed, folder)
        changed, files, skipped = _stage(root, folder)
        commits = _log(root, req_id)
        if not changed and not confirmed and commits and commits[-1]["version"]:
            return {"result": "no changes", "version": f"v{commits[-1]['version']}"}
        number = max((c["version"] or 0 for c in commits), default=0) + 1
        sha = _commit(root, _message(req_id, number, summary, folder, stage, trigger, reentered, affects, confirmed,
                                     skipped, session, prototype_label), allow_empty=not changed)
        _git(root, "tag", f"{req_id}/v{number}", sha)
        state = _state(root)
        state[req_id] = _fingerprint(root, files)
        _save_state(root, state)
    return {"version": f"v{number}", "tag": f"{req_id}/v{number}", "commit": sha,
            "skipped": skipped, "folder": folder}


def autosave(root, wait=1.0):
    """Commit each changed requirement folder. Quiet and fast: unchanged folders cost one directory walk."""
    if not git_available() or not os.path.isdir(os.path.join(root, "workspaces")):
        return []
    ensure_repo(root)
    saved = []
    with _locked(root, wait=wait):
        state = _state(root)
        for req_id, folder in requirements(root).items():
            files, skipped = _files(root, folder)
            print_ = _fingerprint(root, files)
            if state.get(req_id) == print_:
                continue
            _quick_stage(root, folder, files, print_, state.get(req_id))
            code, _ = _git(root, "commit", "-q", "--no-verify", "-F", "-", ok=(0, 1),
                           input_bytes=_message(req_id, None, "", folder, skipped=skipped).encode("utf-8"))
            if code == 0:
                saved.append(req_id)
            state[req_id] = print_
        _save_state(root, state)
    return saved


def init(root, dry_run=False):
    """Baseline (v1) for every requirement that has no formal version yet. Returns the IDs."""
    if not git_available():
        return []
    todo = [r for r in requirements(root) if not (_ready(root) and any(c["version"] for c in _log(root, r)))]
    if dry_run:
        return todo
    for req_id in todo:
        snapshot(root, req_id, stage=_latest_stage(root, req_id), trigger="baseline",
                 summary="baseline before version history")
    return todo


def _latest_stage(root, req_id):
    top = os.path.join(root, _folder(root, req_id))
    found = [s for s in STAGES if any(os.path.exists(os.path.join(top, n.rstrip("/"))) for n in STAGE_FILES[s])]
    return found[-1] if found else "research"


# ---------- command line ----------

def main(argv=None):
    ap = argparse.ArgumentParser(prog="history.py", description="Design Git: version history of requirement folders.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, help_text):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--root", default=".", help="workspace folder")
        return p

    p = add("snapshot", "make a formal version")
    p.add_argument("--requirement", required=True)
    p.add_argument("--stage", required=True, choices=STAGES)
    p.add_argument("--trigger", required=True)
    p.add_argument("--summary", required=True)
    p.add_argument("--prototype-label", default="", help="applied prototype label, independent of the history tag")
    p.add_argument("--affects", nargs="*", default=[])
    p.add_argument("--confirmed", nargs="*", default=[])
    p.add_argument("--reentered", default="")
    add("autosave", "commit changed requirement folders")
    p = add("list", "formal versions with their autosaves")
    p.add_argument("--requirement", required=True)
    p = add("show", "print a file from an old version")
    p.add_argument("--requirement", required=True)
    p.add_argument("--version", required=True)
    p.add_argument("--path", required=True)
    p = add("files", "list the files stored in a version")
    p.add_argument("--requirement", required=True)
    p.add_argument("--version", required=True)
    p = add("diff", "compare two versions")
    p.add_argument("--requirement", required=True)
    p.add_argument("--from", dest="a", required=True)
    p.add_argument("--to", dest="b", default="current")
    p.add_argument("--path")
    p = add("stale", "stage states from formal versions")
    p.add_argument("--requirement", required=True)
    p = add("init", "save a baseline for requirements without a version")
    p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    root = os.path.realpath(a.root)
    if not os.path.isfile(os.path.join(root, "personal/profile.md")):
        print(f"Not a Design Brain workspace (no personal/profile.md): {root}", file=sys.stderr)
        return 1
    try:
        if a.cmd != "init" and not git_available():
            raise HistoryError("Version history is off: git was not found. On a Mac, run `xcode-select --install`.")
        if a.cmd == "snapshot":
            out = snapshot(root, a.requirement, stage=a.stage, trigger=a.trigger, summary=a.summary,
                           affects=a.affects, confirmed=a.confirmed, reentered=a.reentered, prototype_label=a.prototype_label)
        elif a.cmd == "autosave":
            out = {"saved": autosave(root, wait=10.0)}
        elif a.cmd == "list":
            out = list_versions(root, a.requirement)
        elif a.cmd == "show":
            sys.stdout.buffer.write(show(root, a.requirement, a.version, a.path))
            return 0
        elif a.cmd == "files":
            out = {"requirement": a.requirement, "version": a.version, "files": files(root, a.requirement, a.version)}
        elif a.cmd == "diff":
            sys.stdout.write(diff(root, a.requirement, a.a, a.b, a.path))
            return 0
        elif a.cmd == "stale":
            out = stale(root, a.requirement)
        else:
            if not git_available():
                print("Version history is off: git was not found. On a Mac, run `xcode-select --install`.")
                return 0
            out = {"dry_run": a.dry_run, "baseline": init(root, a.dry_run)}
    except (HistoryError, OSError, subprocess.SubprocessError) as e:
        print(e, file=sys.stderr)
        return 1
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
