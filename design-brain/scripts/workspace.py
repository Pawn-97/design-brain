#!/usr/bin/env python3
"""Set up and maintain a designer's workspace folder.

Commands (all take --root <folder>, default: current directory):
  status   print whether the folder is a workspace, skipped, or not set up (JSON)
  init     create the file tree from templates/workspace/ (never overwrites an existing file),
           fill Name in personal/profile.md with the computer account's full name if it is still empty,
           write .design-brain/workspace.json and, on Claude, the dashboard entry in .claude/launch.json
  launch   rewrite the dashboard entry in .claude/launch.json to point at this plugin copy
           (the plugin's install path changes on every update; the session-start hook runs this)
  pending-notes   list matching files and lines for dashboard notes awaiting the AI (JSON)
  connectors   read last connector checks, or record results with --set <name>=<status> (repeatable)
  check    print the start-of-session notes in plain text: whether this is a workspace, where the plugin is,
           and anything to do first (missing profile, format migration, pending dashboard notes).
           The Claude session-start hook prints the same text; skills run it when they saw no such note.
  doctor   check Python, workspace health, field formatting, ZoomKit plugin, MCP connectors, and port 8765
           with readable fix steps (pass --json for machine-readable output)
  skip     remember that the designer does not want this folder set up (.design-brain-skip)

Connector check results can only be recorded in an initialized workspace.
"""
import argparse
import glob
import json
import os
import shutil
import socket
import sys
from datetime import datetime
from time import monotonic

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import identity  # noqa: E402

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(PLUGIN, "templates/workspace")
CODEX_MANIFEST = os.path.join(PLUGIN, ".codex-plugin/plugin.json")
IS_CODEX = os.path.isfile(CODEX_MANIFEST)
FORMAT = 1           # bump when the workspace file layout changes; see rules/formats.md
MARKER = ".design-brain/workspace.json"
SKIP = ".design-brain-skip"
EMPTY_DIRS = ["memory/archive", "records/archive", "outputs", "product-packs", "workspaces"]
PORT = 8765


def _root():
    if "--root" in sys.argv:
        return os.path.realpath(sys.argv[sys.argv.index("--root") + 1])
    return os.path.realpath(os.getcwd())


def state(root):
    m = os.path.join(root, MARKER)
    if os.path.exists(m):
        try:
            with open(m, encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            info = {}
        return {"state": "workspace", "format": info.get("format", 0), "current_format": FORMAT,
                "has_profile": os.path.exists(os.path.join(root, "personal/profile.md"))}
    if os.path.exists(os.path.join(root, SKIP)):
        return {"state": "skipped"}
    return {"state": "not set up"}


def pending_notes(root, *, first_per_file=False, timeout=None):
    """Find pending markers in workspace Markdown. A timed-out scan returns no results."""
    deadline = monotonic() + timeout if timeout is not None else float("inf")
    notes = []
    for base in ("memory", "workspaces"):
        for directory, subdirectories, filenames in os.walk(os.path.join(root, base)):
            if monotonic() >= deadline:
                return []
            subdirectories.sort()
            for filename in sorted(filenames):
                if not filename.endswith(".md"):
                    continue
                if monotonic() >= deadline:
                    return []
                path = os.path.join(directory, filename)
                if os.path.islink(path) or not os.path.isfile(path):
                    continue
                relative_path = os.path.relpath(path, root)
                try:
                    with open(path, encoding="utf-8", errors="replace") as stream:
                        for number, line in enumerate(stream, start=1):
                            if monotonic() >= deadline:
                                return []
                            if "(pending AI)" in line:
                                notes.append({"path": relative_path, "line": number, "text": line.rstrip("\r\n")})
                                if first_per_file:
                                    break
                except OSError:
                    continue
    return notes


def write_launch(root):
    """Add or replace the "dashboard" entry in .claude/launch.json; keep any other entries."""
    path = os.path.join(root, ".claude/launch.json")
    data = {"version": "0.0.1", "configurations": []}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return False   # someone else's file we can't parse: leave it alone
    entry = {"name": "dashboard", "runtimeExecutable": "python3",
             "runtimeArgs": [os.path.join(PLUGIN, "scripts/dashboard-server.py"), "--root", root], "port": PORT}
    confs = [c for c in data.get("configurations", []) if c.get("name") != "dashboard"]
    old = next((c for c in data.get("configurations", []) if c.get("name") == "dashboard"), None)
    if old == entry:
        return False
    data["configurations"] = confs + [entry]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return True


def check(root, *, for_hook=False):
    """Start-of-session notes for the AI. Shared by the `check` command and the Claude session-start hook."""
    st = state(root)
    guide = "help skill from Design Brain" if IS_CODEX else "help skill (design-brain:help)"
    if st["state"] == "skipped":
        if for_hook:
            return ""
        return (f"Design Brain plugin (root: {PLUGIN}). The designer chose not to set up this folder ({root}) as a "
                "Design Brain workspace. Offer the onboarding skill only if they ask for workspace work here.")
    if st["state"] == "not set up":
        onboarding = "onboarding skill from Design Brain" if IS_CODEX else "onboarding skill (design-brain:onboarding)"
        return (
            f"Design Brain plugin (root: {PLUGIN}). The current folder ({root}) is not set up as a Design Brain workspace.\n"
            "If the user's request is design work (a requirement, a prototype, a design review) or Chief of Staff work "
            "(morning brief, meeting prep or follow-up, message drafts, the dashboard), or the user just opened the session "
            "with a greeting, ask once in plain words whether to set up this folder as their design workspace, then follow "
            f"the {onboarding} if they agree. Create nothing before they agree. If they decline, run "
            f"`python3 \"{PLUGIN}/scripts/workspace.py\" skip --root \"{root}\"` so they are not asked again. "
            f"If they ask how to use Design Brain or where to start, answer with the {guide} first; setup is not required. "
            "If the request is unrelated to design work, do not bring this up."
        )
    dashboard = "Dashboard: "
    if not IS_CODEX:
        dashboard += "in an app with a built-in browser, start the `dashboard` preview (.claude/launch.json); otherwise "
    lines = [
        f"Design Brain workspace: {root}",
        f"Plugin root (<plugin> in the skills): {PLUGIN}",
        "Before writing any record, read <plugin>/rules/operating-principles.md and <plugin>/rules/record-keeping.md; "
        "formats are in <plugin>/rules/formats.md.",
        dashboard + "run "
        f"`python3 \"{PLUGIN}/scripts/dashboard-server.py\" --root \"{root}\"` in the background and open "
        f"http://localhost:{PORT} in the system browser. To only regenerate dashboard.html, run "
        f"`python3 \"{PLUGIN}/scripts/build-dashboard.py\" --root \"{root}\"`.",
        f"If the user asks how to use Design Brain or where to start, use the {guide}.",
    ]
    if not st.get("has_profile"):
        lines.append("personal/profile.md is missing: run the onboarding skill before other work.")
    if st.get("format", 0) < FORMAT:
        lines.append(f"This workspace uses file format {st.get('format', 0)}; the plugin expects {FORMAT}. "
                     "Before other work, tell the user and follow the migration notes in <plugin>/rules/formats.md, "
                     "showing them each change first.")
    n = len(pending_notes(root, first_per_file=True, timeout=3))
    if n:
        lines.append(f"{n} file(s) contain dashboard notes marked (pending AI); process them first (record-keeping.md → Pending Dashboard Notes).")
    return "\n".join(lines)


def init(root):
    created = []
    for dirpath, _, files in os.walk(TEMPLATE):
        rel_dir = os.path.relpath(dirpath, TEMPLATE)
        for fn in files:
            if fn == ".DS_Store":
                continue
            rel = os.path.normpath(os.path.join(rel_dir, fn))
            dest = os.path.join(root, rel)
            if os.path.exists(dest):
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copyfile(os.path.join(dirpath, fn), dest)
            created.append(rel)
    for d in EMPTY_DIRS:
        p = os.path.join(root, d)
        if not os.path.isdir(p):
            os.makedirs(p)
            created.append(d + "/")

    # Real name: prefill from the computer account; the onboarding skill asks the designer to confirm it.
    name = identity.profile_name(root)
    if not name:
        name = identity.account_name()
        prof = os.path.join(root, "personal/profile.md")
        with open(prof, encoding="utf-8") as f:
            text = f.read()
        if "- Name:" in text:
            text = text.replace("- Name: —", f"- Name: {name}", 1)
            with open(prof, "w", encoding="utf-8") as f:
                f.write(text)

    os.makedirs(os.path.join(root, ".design-brain"), exist_ok=True)
    with open(os.path.join(root, MARKER), "w", encoding="utf-8") as f:
        json.dump({"format": FORMAT, "created": datetime.now().strftime("%Y-%m-%d %H:%M"),
                   "plugin_version": _plugin_version()}, f, indent=2)
        f.write("\n")
    if not IS_CODEX:
        write_launch(root)
    skip = os.path.join(root, SKIP)
    if os.path.exists(skip):
        os.remove(skip)
    return {"root": root, "name": name, "created": created}


def _plugin_version():
    manifest = CODEX_MANIFEST if IS_CODEX else os.path.join(PLUGIN, ".claude-plugin/plugin.json")
    try:
        with open(manifest, encoding="utf-8") as f:
            return json.load(f).get("version", "")
    except (OSError, ValueError):
        return ""


def connectors_command(argv):
    from workbench import CONNECTORS, CONNECTOR_STATUSES, connector_checks, save_connector_checks

    parser = argparse.ArgumentParser(prog="workspace.py connectors", description="Read or record last connector checks.")
    parser.add_argument("--root", default=".", help="workspace folder")
    parser.add_argument("--set", action="append", default=[], metavar="NAME=STATUS",
                        help=f"{', '.join(CONNECTORS)} with status {' or '.join(CONNECTOR_STATUSES)} (repeatable)")
    args = parser.parse_args(argv)
    root = os.path.realpath(args.root)
    updates = {}
    for assignment in args.set:
        name, _, status = assignment.partition("=")
        if name not in CONNECTORS or status not in CONNECTOR_STATUSES:
            parser.error(f"Invalid check {assignment!r}. See --help for valid names and statuses.")
        updates[name] = status
    if updates and state(root)["state"] != "workspace":
        parser.error("Run this in an initialized Design Brain workspace.")
    try:
        data = save_connector_checks(root, updates) if updates else connector_checks(root)
    except OSError as error:
        parser.error(f"Could not save connector checks: {error}")
    return {"root": root, "connectors": data}


def _find_zoomkit():
    home = os.path.expanduser("~")
    patterns = (
        os.path.join(home, ".claude/plugins/cache/*/zoomkit/*/skills/prototype/SKILL.md"),
        os.path.join(home, ".claude/plugins/marketplaces/*/plugins/zoomkit/skills/prototype/SKILL.md"),
        os.path.join(home, ".codex/plugins/cache/*/zoomkit/*/skills/prototype/SKILL.md"),
    )
    for pattern in patterns:
        try:
            matches = sorted(glob.glob(pattern))
        except OSError:
            matches = []
        if matches:
            return matches[-1]
    return ""


def _port_in_use(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.25):
            return True
    except OSError:
        return False


STALE_DAYS = 7   # connector checks older than this are shown as stale on the settings page
_GIT_VERSION = {}


def _git_version():
    """git's version number, or "" when git is missing. Cached per git path for the life of the process."""
    import re
    import subprocess
    git = shutil.which("git")
    if git not in _GIT_VERSION:
        version = ""
        if git:
            try:
                out = subprocess.run([git, "--version"], capture_output=True, text=True, timeout=5, check=True).stdout
                m = re.search(r"\d+\.\d+(?:\.\d+)?", out)
                version = m.group(0) if m else "unknown"
            except (OSError, subprocess.SubprocessError):
                version = ""
        _GIT_VERSION[git] = version
    return _GIT_VERSION[git]


def _dir_size(path):
    total = 0
    for dirpath, _, files in os.walk(path):
        for fn in files:
            try:
                total += os.path.getsize(os.path.join(dirpath, fn))
            except OSError:
                pass
    return total


def capability_report(root, wb):
    """Settings-page view (from v2.2): per capability, whether the designer allows it (profile ## Capabilities)
    and whether it can run now, with the reason when it can't; connector checks with their age. Reads files and
    PATH only; never calls a connector."""
    from datetime import timezone
    now = datetime.now(timezone.utc)
    connectors = {}
    for name, entry in wb.connector_checks(root).items():
        at = datetime.strptime(entry["checked_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        age = (now - at).days
        connectors[name] = {**entry, "age_days": age, "stale": age > STALE_DAYS}
    tools = {t: bool(shutil.which(t)) for t in wb.DATA_TOOLS}
    caps = wb.profile_capabilities()
    def connector_state(name, missing="not checked yet", bad="not connected"):
        c = connectors.get(name)
        if not c:
            return False, missing
        return (True, "") if c["status"] == "ok" else (False, bad)

    def data_state():
        if not all(tools.values()):
            return False, "not installed"
        return connector_state("data", bad="needs sign-in")

    zoom = connector_state("zoom")
    states = {"Zoom assets": zoom, "Online data": data_state()}
    capabilities = {name: {"allowed": value == "On", "available": states.get(name, (True, ""))[0],
                           "reason": states.get(name, (True, ""))[1]} for name, value in caps.items()}
    git_version = _git_version()
    history_dir = os.path.join(root, ".design-brain/history.git")
    always = {
        "Technical Library": dict(zip(("available", "reason"), connector_state("technical-library"))),
        "Version history": {"available": bool(git_version), "reason": "" if git_version else "git not found",
                            "git": git_version, "size": _dir_size(history_dir) if os.path.isdir(history_dir) else 0},
        "Figma comments": dict(zip(("available", "reason"), connector_state("figma", bad="needs sign-in"))),
    }
    return {"checked_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "stale_days": STALE_DAYS,
            "connectors": connectors, "tools": tools, "capabilities": capabilities, "always_on": always,
            "recheck": [n for n in ("technical-library", "zoom", "figma", "data")
                        if n not in connectors or connectors[n]["stale"]]}


def doctor(root):
    """Run read-only environment and workspace health checks with actionable fix steps."""
    checks = []
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_ok = sys.version_info >= (3, 9)
    checks.append({
        "name": "python",
        "status": "ok" if py_ok else "warn",
        "detail": f"Python {py_ver}",
        "fix": "" if py_ok else "Upgrade to Python 3.9+ for full compatibility.",
    })

    st = state(root)
    if st["state"] != "workspace":
        checks.append({
            "name": "workspace",
            "status": "warn",
            "detail": f"Folder is {st['state']}: {root}",
            "fix": f'Run `python3 "{PLUGIN}/scripts/workspace.py" init --root "{root}"` or run the onboarding skill.',
        })
    elif not st.get("has_profile"):
        checks.append({
            "name": "workspace",
            "status": "fail",
            "detail": "Workspace initialized, but personal/profile.md is missing.",
            "fix": "Run the onboarding skill to restore personal/profile.md.",
        })
    else:
        name = identity.profile_name(root)
        fmt_ok = st.get("format", 0) >= FORMAT
        checks.append({
            "name": "workspace",
            "status": "ok" if (name and fmt_ok) else "warn",
            "detail": f"Workspace ready (format {st.get('format', 0)}, owner: {name or 'unset'})",
            "fix": "" if (name and fmt_ok) else "Fill Name in personal/profile.md or complete format migration.",
        })

    if st["state"] == "workspace" and st.get("has_profile"):
        # Modules bind paths at import. Isolate a second workspace from a running dashboard.
        import subprocess
        if "wb_records" in sys.modules and sys.modules["wb_records"].ROOT != os.path.realpath(root):
            res = subprocess.run([sys.executable, __file__, "doctor", "--root", root, "--json"],
                                 capture_output=True, text=True, timeout=30)
            if res.returncode not in (0, 1) or not res.stdout:
                raise RuntimeError(res.stderr or "Could not inspect the requested workspace.")
            return json.loads(res.stdout)
        os.environ["DESIGN_BRAIN_WORKSPACE"] = str(root)
        import workbench as wb
        reqs = wb.parse_requirements()
        issues = wb.field_issues(reqs)
        checks.append({
            "name": "records",
            "status": "ok" if not issues else "warn",
            "detail": f"{len(reqs)} requirement(s), {len(issues)} file(s) with unrecognized field labels",
            "fix": "" if not issues else "Fix field labels listed by `build-dashboard.py` to match rules/formats.md.",
        })
        conn = wb.connector_checks(root)
        mcp_ok = os.path.isfile(os.path.join(PLUGIN, ".mcp.json"))
        unavail = [k for k, v in conn.items() if v.get("status") != "ok"]
        unchecked = [k for k in wb.CONNECTORS if k not in conn and k not in wb.OPTIONAL_CONNECTORS]
        if mcp_ok and not unavail and not unchecked:
            conn_status, conn_fix = "ok", ""
            conn_detail = "All connectors checked OK (technical-library, zoom, figma)"
        else:
            conn_status = "warn"
            parts = []
            if unavail:
                parts.append(f"unavailable: {', '.join(unavail)}")
            if unchecked:
                parts.append(f"unchecked: {', '.join(unchecked)}")
            if not mcp_ok:
                parts.append("plugin .mcp.json missing")
            conn_detail = "; ".join(parts) or "Connectors not fully verified"
            conn_fix = "Sign in to Zoom / Figma MCP connectors when prompted and record checks via `workspace.py connectors`."
        checks.append({"name": "connectors", "status": conn_status, "detail": conn_detail, "fix": conn_fix})
        settings = capability_report(root, wb)
    else:
        mcp_ok = os.path.isfile(os.path.join(PLUGIN, ".mcp.json"))
        checks.append({
            "name": "connectors",
            "status": "ok" if mcp_ok else "fail",
            "detail": "Plugin .mcp.json present" if mcp_ok else "Plugin .mcp.json missing",
            "fix": "" if mcp_ok else "Reinstall the design-brain plugin.",
        })

        settings = {}

    zk = _find_zoomkit()
    zk_fix = (
        "Optional for default Hi-fi builds. Prism content review is bundled with Design Brain. "
        "Claude: `/plugin marketplace add https://zoomkit-prototypes.fx.zoomdev.us/marketplace.json` then "
        "`/plugin install zoomkit@zoomkit-plugins`. Codex: install `zoomkit` from ZoomKit marketplace."
    )
    checks.append({
        "name": "zoomkit",
        "status": "ok" if zk else "warn",
        "detail": f"ZoomKit installed ({zk})" if zk else "ZoomKit plugin not detected in local cache",
        "fix": "" if zk else zk_fix,
    })

    busy = _port_in_use(PORT)
    checks.append({
        "name": "dashboard_port",
        "status": "ok",
        "detail": (
            f"Port {PORT} is currently listening (dashboard already running, or another local service)"
            if busy else f"Port {PORT} is available for dashboard-server.py"
        ),
        "fix": (
            f"If http://localhost:{PORT} is not your dashboard, pass `--port <other>` to dashboard-server.py."
            if busy else ""
        ),
    })

    ok = all(c["status"] != "fail" for c in checks)
    return {"root": root, "plugin": PLUGIN, "host": "codex" if IS_CODEX else "claude", "ok": ok, "checks": checks,
            **settings}


def format_doctor(report):
    lines = [f"Design Brain doctor ({report['host']}) — {report['root']}"]
    for c in report["checks"]:
        badge = {"ok": "OK  ", "warn": "WARN", "fail": "FAIL"}.get(c["status"], c["status"].upper())
        lines.append(f"[{badge}] {c['name']}: {c['detail']}")
        if c["fix"]:
            lines.append(f"       Fix: {c['fix']}")
    return "\n".join(lines)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "connectors":
        print(json.dumps(connectors_command(sys.argv[2:]), ensure_ascii=False, indent=2))
        return
    root = _root()
    if cmd == "doctor":
        report = doctor(root)
        if "--json" in sys.argv[2:]:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_doctor(report))
        sys.exit(0 if report["ok"] else 1)
    if cmd == "status":
        out = {"root": root, **state(root)}
    elif cmd == "init":
        out = init(root)
    elif cmd == "launch":
        if IS_CODEX:
            out = {"root": root, "changed": False, "reason": "Codex uses the system browser"}
        elif state(root)["state"] != "workspace":
            out = {"root": root, "changed": False, "reason": "not a workspace"}
        else:
            out = {"root": root, "changed": write_launch(root)}
    elif cmd == "pending-notes":
        out = {"root": root, "notes": pending_notes(root)}
    elif cmd == "check":
        print(check(root))
        return
    elif cmd == "skip":
        with open(os.path.join(root, SKIP), "w", encoding="utf-8") as f:
            f.write("The designer chose not to set up this folder as a Design Brain workspace. Delete this file to be asked again.\n")
        out = {"root": root, "state": "skipped"}
    else:
        print(__doc__)
        sys.exit(2)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
