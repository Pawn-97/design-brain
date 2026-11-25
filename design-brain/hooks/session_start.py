#!/usr/bin/env python3
"""Claude session-start hook: tell Claude whether the current folder is a Design Brain workspace.

It never creates a workspace. The notes come from `workspace.py check`, which skills also run on platforms
without hooks. In a workspace the hook also refreshes the dashboard entry in .claude/launch.json
(the plugin path changes after every plugin update).
"""
import json
import os
import sys

PLUGIN = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PLUGIN, "scripts"))

import workspace  # noqa: E402


def _cwd():
    try:
        data = json.load(sys.stdin)
        return data.get("cwd") or os.getcwd()
    except (ValueError, OSError):
        return os.getcwd()


def context(root):
    if workspace.state(root)["state"] == "workspace":
        workspace.write_launch(root)
    return workspace.check(root, for_hook=True)


def main():
    root = os.path.realpath(_cwd())
    try:
        text = context(root)
    except Exception as e:   # a hook must never block the session
        text = f"Design Brain session-start check failed: {e}"
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))


if __name__ == "__main__":
    main()
