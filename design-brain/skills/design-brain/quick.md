# Quick Track

Goal: take a small, well-bounded change (such as a toggle, modal, copy or state tweak, or a single localized interaction on an existing screen) to a clickable grayscale prototype quickly, without heavy multi-round discovery or multi-option wireframes, while still keeping a concise `ux-flow.md` so later reviews, feedback sync, and handoff stay connected.

Read `<plugin>/shared/methods/first-principles-ux.md` before designing. Its blocking findings still apply at every step. Also read `personal/design-taste.md` if it exists so the prototype avoids recurring review pitfalls from the first draft.

## When to stay on Quick (and when to escalate)

Stay on Quick when the requirement touches one focused surface, the direction is already clear, and there are no competing architectural flows to compare. If your check uncovers conflicting stakeholder decisions, missing core scope, or 2+ structurally different flow options, tell the designer in one sentence and offer to switch to the **Standard** track (`discovery.md`) before building.

## 1. Ground the change (fast, parallel)

1. **Current UI baseline & UX patterns (optional but encouraged):** if `product-packs/<slug>/ux-patterns.md` exists, read it so the change matches established product UI conventions; run `python3 "<plugin>/scripts/workbench.py" siblings --root . --requirement <ID>` to spot any active sibling requirement touching the same surface. If the designer shared a screenshot or Figma link of the existing screen, inspect it first (`<plugin>/shared/figma.md` for Figma links; record the link with `workbench.py link`). Note the real entry point, surrounding layout, visible controls, and exact UI labels. Screenshots and Figma frames ground the **visual UI baseline**, not backend product rules. If none was shared and the change edits an existing Zoom screen, ask once in step 2 whether they have a screenshot or Figma link to paste — never block if they don't.
2. **Product facts (only what could change the design):** if the change depends on a Zoom capability, permission, or limit, dispatch 1–2 focused Technical Library agents (per [discovery.md](discovery.md) step 2, line A). Skip line B (internal Zoom discussions) unless the designer mentions recent debate or shares a Zoom link, and run it only when the Zoom assets capability is On: check with `workbench.py context --root . --requirement <ID>` first (it also records this conversation's requirement so an Off switch is enforced), and use only permitted links and references. Cite Technical Library pages for verified facts; mark anything unverified as unconfirmed.

## 2. One focused clarification round

Ask **one short round** of 2–3 numbered questions (with your recommended answer on each, using `grilling` formatting):

1. **Core job & trigger:** confirm the single Must job ("As a [role], when [trigger], I want to [task], so that [outcome]") and the main **Threat** (what could go wrong or worry the user).
2. **Boundary & constraints:** any hard constraint, permission rule, or edge state (empty, error, disabled) that must be handled.
3. **Current UI (only if not yet shared and editing an existing screen):** optional screenshot or Figma link so the prototype matches the real screen.

Wait for the designer's reply. If everything is already unambiguous from their initial prompt and attached screen, state your 3-line summary and move straight to step 3 without forcing a round.

## 3. Write concise ux-flow.md

For a copy-only or local state adjustment in an existing requirement, update only affected passages and screens. When the existing flow still describes the behavior, leave it alone. With no flow, describe this bounded adjustment and its verification in the change summary. Keep the existing clarification and prototype checks. Restore the flow requirement for changes to permissions, user consequences, multi-screen behavior, or explicitly requested formal deliverables.

Otherwise write a short, half-page `ux-flow.md` in the language set in `personal/profile.md` (translate headings to that language). Keep it tight so later revisions and handoff can read it directly:

- **Jobs:** `J1 (Must)` one-line job story, its **Threat** (`J1.threat`), and observable **Success criteria**. Use the IDs from [design.md](design.md) step 3, including `` `state:empty` ``-style IDs for the states the flow covers.
- **Current UI baseline:** *(omit if greenfield or none provided)* the Figma link or screenshot reference and a brief bullet list of the existing screen's entry point, layout, and controls being modified.
- **Selected direction:** 2–3 sentences describing the change and why it fits.
- **Step-by-step behavior:** entry point, user action, system feedback, and applicable empty, error, disabled, or edge states.
- **Jobs check:** how the steps reach J1's success criteria and answer its Threat.
- **Open questions / Unconfirmed:** any unverified product facts or assumptions (with Technical Library links for verified facts).

## 4. Build and verify the low-fidelity prototype

Follow step 4 ("Build the low-fidelity prototype") and **Pause 2** in [design.md](design.md):

- Build `prototype-lofi/index.html` anchored in the Current UI baseline (when available) so surrounding navigation, labels, and entry points match the real screen.
- Run `proto-verify.py --render` (it includes the self-check) as in design.md step 4, then click through every step, edge state, and Threat scenario in the host's browser tool; fix every blocking finding under first-principles UX before showing it.
- Pause at **Pause 2** (the single pause for Quick): give the clickable path, state what was covered and any findings worth discussing, and offer independent Design review, Content review, revision, or Hi-fi via ZoomKit.
