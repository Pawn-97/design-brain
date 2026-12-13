#!/usr/bin/env python3
"""Claude UserPromptSubmit hook, in a Design Brain workspace only. Prints nothing and never blocks the session.

1. Conversations: when the prompt names an existing requirement ID (req-YYMM-NN), link this conversation to it
   in .design-brain/sessions.json (ids and times only; nothing from the prompt is stored).
2. Autosave: commit every requirement folder that changed since its last version-history commit
   (scripts/history.py). Without git this does nothing.
Codex has no such hook; there the skills run `workbench.py history autosave` before editing a requirement folder,
and `scope list` links the conversation when it can.
"""
import json
import os
import re
import sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PLUGIN, "scripts"))

MARKER = ".design-brain/workspace.json"
MENTION = re.compile(r"req-\d{4}-\d{2,}")
MAX_IDS = 5


def link_mentions(root, session, prompt):
    """Link the conversation to the requirement IDs the prompt names (existing ones only). Returns the IDs."""
    found = list(dict.fromkeys(MENTION.findall(prompt or "")))
    if not found:
        return []
    os.environ["DESIGN_BRAIN_WORKSPACE"] = root
    import history
    import workbench
    known = history.requirements(root)
    ids = [i for i in found if i in known][:MAX_IDS]
    return [i for i in ids if workbench.link_session(i, session, root=root)]


def main():
    try:
        data = json.load(sys.stdin)
        root = os.path.realpath(data.get("cwd") or os.getcwd())
        if not os.path.isfile(os.path.join(root, MARKER)):
            return
        try:
            link_mentions(root, str(data.get("session_id") or ""), str(data.get("prompt") or ""))
        except Exception:
            pass
        import history
        history.autosave(root, wait=1.0)
    except Exception:   # a hook must never block or clutter the session
        return


if __name__ == "__main__":
    main()
