---
description: Check Zoom for new discussions on requirements with continuous tracking on (or one requirement)
argument-hint: "[requirement ID or title]"
---

Run only step e2 (Continuous tracking) of the `design-brain:morning-brief` skill, then its step 5 dashboard update. Do not write Today.

If `$ARGUMENTS` names a requirement, run `workbench.py tracking-targets --root . --requirement <it>`. When its Continuous tracking or Zoom assets capability is Off, don't search: say so in one sentence and ask whether to turn it on (`workbench.py capability --root . --scope requirement --requirement <ID> --name "<capability>" --value On`); track it only after the designer agrees. Otherwise track every requirement `tracking-targets` lists.

When nothing has Continuous tracking On, say so in one sentence and how to turn it on for a requirement ("track <requirement>" or the command above); search nothing.

Report in a few lines: per requirement, the new inputs recorded (NI numbers), anything settled, and sources that failed.
