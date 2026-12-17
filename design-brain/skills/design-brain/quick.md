# Quick Track

Use Quick for a bounded change on one surface with a clear direction. For an existing requirement, follow [Continue a requirement](SKILL.md#continue-a-requirement), including source access, asset checks and versions. Route tracked feedback and decisions to [Apply changes](apply-changes.md).

Read `<plugin>/shared/methods/first-principles-ux.md` before designing. Its blocking findings still apply at every step. Also read `personal/design-taste.md` if it exists so the prototype avoids recurring review pitfalls from the first draft.

## Use the available evidence

Start with the brief, current design, active decisions and relevant constraints. Inspect supplied screens and [Figma references](../../shared/figma.md) within scope. Reuse the existing layout, terminology and applicable `product-packs/<slug>/ux-patterns.md`. Check related work with `python3 "<plugin>/scripts/workbench.py" siblings --root . --requirement <ID>` when relevant.

Check [source access](SKILL.md#source-access) and use [Research by question](../../shared/research.md) for material gaps. Verify Zoom rules in the Technical Library. Screenshots show UI only. Use permitted discussions for a recent debate or shared Zoom link. Continue independent edits while a dependent change remains open.

Proceed directly when the target and result are clear. Ask only for missing information that changes the design or scope. Explain the trade-off and recommend a choice. Request a missing screen only when it matters. If core decisions conflict or the direction needs exploration, explain why and offer [Standard](discovery.md) before expanding the work.

## Change only what is needed

- **Existing design.** Follow [local edits](design.md#local-edits) on the requested page. Keep other stages intact. For a change to steps, permissions, consequences or multiple screens, use [Revisions](design.md#revisions-where-to-re-enter) to identify the affected work and confirm any expansion.
- **New design.** Write a concise `ux-flow.md` per [Design step 3](design.md#3-write-ux-flowmd), then build the clickable Lo-fi page from the available baseline. Retain flow documentation for approved behavior changes and requested formal flow deliverables.

## Verify and show the result

Preview affected and adjacent states first per [scope and evidence](../../shared/behavior-checks.md#scope-and-evidence). Follow [Design](design.md) step 4 for Lo-fi, including `proto-verify.py --render`, the self-check, rendered views, behavior checks and browser walkthrough of every step, applicable edge state and documented risk. Fix all first-principles UX blocking findings before showing the prototype. Keep Pause 2 for Lo-fi and step 5 checks for Hi-fi edits with the [selected design system](../../shared/zoomkit.md).

Link the changed screen, show old and new wording when useful, and report what was verified and what remains open. Flag related files that still differ.
