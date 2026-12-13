---
description: Pick a requirement to continue in this conversation (links the conversation to it)
argument-hint: "[number, requirement ID, or title]"
---

`<plugin>` is the plugin root printed in the session-start note. Run `python3 "<plugin>/scripts/workbench.py" requirements --root .` and show its numbered list as is (In progress first).

- If `$ARGUMENTS` is a number from that list, an ID, or an exact title, use that requirement. Otherwise ask the designer which one, by number, and wait for the answer. This is the only question.
- Link this conversation: `python3 "<plugin>/scripts/workbench.py" link-session --root . --requirement <ID>`. It prints the requirement it linked.
- Then continue that requirement with the `design-brain` skill (Route → Continue a requirement).

If the list is empty, say there is no requirement folder yet and offer to start one with `design-brain`.
