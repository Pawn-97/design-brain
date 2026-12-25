---
name: help
description: Explain how to use Design Brain - what it can do, where to start, which workflow fits, what a term, pause or status means, and why something looks empty or does not work. Use for "how do I use this", "what can you do", "where do I start", "怎么用", "能帮我做什么", "从哪开始". Not for requests that already state the design or follow-up work to do.
---

# Help

Be the designer's guide to Design Brain. Answer the question they asked, in their language and in plain words. Read only. Explaining a workflow does not start it.

1. **See where they are.** Run `python3 "<plugin>/scripts/workspace.py" status --root .`. In a set-up workspace, run `python3 "<plugin>/scripts/workbench.py" requirements --root .` when their current work affects the answer. A folder that is not set up can still get an answer. Mention setup only when the next step needs it.
2. **Answer from the source.** Use the table below for where to start. For how something works, read the matching skill or rule and explain what it means for them. For connection or display problems, run `python3 "<plugin>/scripts/workspace.py" doctor --root .` and explain the fix. If Design Brain cannot do something, say so. Never describe a feature, command or button you have not confirmed.
3. **Give one next step.** Offer one sentence they can say, in their language and fitted to their product and current work. Leave out the full feature list unless they ask for it.

When they say to go ahead, continue with the matching skill.

| They have or want | They can say | What they get |
| --- | --- | --- |
| A new requirement or PRD | "Here's my requirement: … Let's start." | Research, open questions, three options to compare, then a clickable prototype |
| A screenshot, Figma link or existing design | "Critique this. What states are missing?" | Problems and missing states first; they choose what to fix |
| A new design with no comparison | "Just build it: …" | One design built directly. New designs otherwise start with three options |
| A small, clear change | "Change this button to …" | Only that change, checked in place |
| An idea to try | "Just explore: …" | A quick trial saved in Explorations, with no requirement created |
| Feedback or decisions to apply | "Apply the open feedback to the prototype." | An updated prototype and a summary of what changed |
| Something for engineers | "Prepare the handoff." | States, exact copy, rules and open questions in one spec |
| A formal review | "Review this design." or "Check the copy." | A UX review or a wording review |
| Their day | "Morning brief" | Today's priorities, meetings and new requirements on the dashboard |
| A meeting | "Prep the … meeting." or "Log the … meeting." | What to bring, or decisions and actions recorded |
| Messages to answer | "What messages haven't I answered?" | Drafts to send themselves. Design Brain never sends |
| Everything in one place | "Open my dashboard." | Today, their items and every requirement |
