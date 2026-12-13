#!/usr/bin/env python3
"""Claude PreToolUse hook: enforce a requirement's capability switches. Never blocks anything else.

When this conversation works on a requirement (`workbench.py scope list` recorded it in
.design-brain/active-requirements.json, at most ACTIVE_HOURS ago), deny the tools of a capability that is Off
for that requirement: "Zoom assets" -> Zoom connector tools; "Online data" -> shell commands that run a data
tool (mms-semantic-cli, mms-dashboard-cli, mms-telemetry-cli). The check runs for subagents too: they share
the conversation's session_id.

Zoom tools are recognized by the part after the server name, because the server name differs by host
(`mcp__claude_ai_Zoom_for_Claude__search` in the CLI, `mcp__<uuid>__search` in the desktop app).
Codex has no such hook; there the skills follow the switches by their instructions only.
"""
import json
import os
import sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKER = ".design-brain/workspace.json"

ZOOM_TOOLS = {
    "search", "ask", "search_meetings", "get_meeting_assets", "get_recording_resource", "my_notes_get_note_content",
    "get_file_content", "hub_get_file_content", "search_describe_capabilities", "capabilities_discover",
    "capabilities_describe", "capabilities_invoke_read",
}
ZOOM_PREFIXES = ("canvas_",)                     # Zoom Docs (Canvas) connector
NOT_ZOOM_SERVERS = ("technical-library", "figma")  # never blocked: product facts and design files
DATA_TOOLS = ("mms-semantic-cli", "mms-dashboard-cli", "mms-telemetry-cli")   # schema.DATA_TOOLS
LINES = {"Zoom assets": "line B", "Online data": "line C"}


def zoom_tool(name):
    if not name.startswith("mcp__"):
        return False
    server, _, tool = name[len("mcp__"):].rpartition("__")
    if not server or any(s in server.lower() for s in NOT_ZOOM_SERVERS):
        return False
    return tool in ZOOM_TOOLS or tool.startswith(ZOOM_PREFIXES)


def capability_of(data):
    """The capability a tool call needs, or "". Kept cheap: this runs before every shell command."""
    name = str(data.get("tool_name") or "")
    if name == "Bash":
        command = (data.get("tool_input") or {}).get("command")
        return "Online data" if isinstance(command, str) and any(t in command for t in DATA_TOOLS) else ""
    return "Zoom assets" if zoom_tool(name) else ""


def workspace_root(cwd):
    path = os.path.realpath(cwd or os.getcwd())
    for _ in range(8):
        if os.path.isfile(os.path.join(path, MARKER)):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            break
        path = parent
    return ""


def decision(data):
    """The hook's JSON reply, or None to allow."""
    capability = capability_of(data)
    if not capability:
        return None
    root = workspace_root(str(data.get("cwd") or ""))
    if not root:
        return None
    os.environ["DESIGN_BRAIN_WORKSPACE"] = root
    sys.path.insert(0, os.path.join(PLUGIN, "scripts"))
    import workbench
    req_id = workbench.active_requirement(str(data.get("session_id") or ""), root)
    if not req_id:
        return None
    req = workbench.resolve_requirement(req_id, workbench.parse_requirements())
    if not req or not req.get("folder"):
        return None
    if workbench.effective_capabilities(req)[capability]["value"] != "Off":
        return None
    reason = (f"Design Brain: the {capability} capability is Off for {req_id} ({req['name']}), so this tool is blocked "
              f"in this conversation. Do not try another way to get this information. Record {LINES[capability]} as Off in "
              f"research.md and continue without it. The designer can turn it on with: workbench.py capability "
              f"--scope requirement --requirement {req_id} --name \"{capability}\" --value On. If this call is not "
              f"for {req_id} (other work in the same conversation), run `workbench.py active --clear` and retry.")
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def main():
    try:
        data = json.load(sys.stdin)
        out = decision(data) if isinstance(data, dict) else None
    except Exception:   # a broken check must never stop the session
        return
    if out:
        print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
