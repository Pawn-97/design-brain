# Quick Track

Use Quick for a bounded change on one surface. This page is enough for a local edit. Read more only when a line below sends you there.

- `FB-` or `D-` items: [Apply changes](apply-changes.md).
- Steps, permissions, consequences or several screens: [Revisions](design.md#revisions-where-to-re-enter). Confirm any expansion first.
- New design, including a new element whose way of working is open: after Before editing, follow [Design](design.md#2-choose-a-direction) from step 2 to Pause 2 instead of the rest of this page. Skip step 2 only as [Compare three options first](SKILL.md#compare-three-options-first) allows.
- Conflicting core decisions: explain why and offer [Standard](discovery.md).

## Before editing

1. Look at the current page, the brief, active decisions and `personal/design-taste.md` if it exists. For an existing requirement, follow [Continue a requirement](SKILL.md#continue-a-requirement).
2. Check [source access](SKILL.md#source-access) before outside sources. Verify Zoom product rules in the [Technical Library](../../shared/technical-library.md), otherwise mark them `Unconfirmed`. Screenshots and [Figma](../../shared/figma.md) show UI only.
3. Compare any outcome the new copy promises with what the page does. If they conflict or you cannot tell, show the gap and ask before applying the claim. Never change behavior or weaken a criterion to fit wording.

Proceed when the target and result are clear. Ask only what would change the design or scope.

## Edit

Change only the requested part of the requested page, reusing its layout, terms and components. Leave other prototypes and an accurate `ux-flow.md` alone. Do not create a missing flow. For Hi-fi, stay in its [design system](../../shared/zoomkit.md). After editing a prototype, run `python3 "<plugin>/scripts/studio.py" inject "<page>"`.

## Check

1. Run `python3 "<plugin>/scripts/proto-verify.py" --input "<page>" --render`. Fix errors your edit caused. Report earlier ones and any check that could not run.
2. Look at the changed part and its neighboring states in the browser and click them. Confirm the text fits, every action responds and conditions, consequences and recovery stay clear. Fix what fails.
3. Walk every step as in [Design step 4](design.md#4-build-the-low-fidelity-prototype) only if the impact is unclear or reaches shared UI, permissions or core behavior.

## Finish

Save a version with the command in [Versions](SKILL.md#versions), adding `--reentered lofi` or `--reentered hifi`:

- **Lo-fi:** `--stage lofi --trigger "milestone pause-2"`, then stop at Pause 2 for the designer to confirm.
- **Hi-fi only:** `--stage hifi --trigger "milestone hifi"`. No pause.

Link the page. Say what changed, with old and new wording when useful, what you verified, what you did not, and which related files still differ.
