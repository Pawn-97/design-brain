# Critique-First Track

Goal: start from an existing design artifact the designer already has — a Figma link, screenshot(s), an existing prototype, or a draft PRD/spec — diagnose what is strong, what conflicts with product facts or team discussions, and which user jobs or edge states are missing, then iterate directly into an updated `ux-flow.md` and clickable prototype without forcing a from-scratch Discovery.

Read `<plugin>/shared/methods/first-principles-ux.md` before evaluating.

## 1. Inspect the supplied artifact

1. **Read what the designer brought:**
   - **Figma link:** read the frame(s), layers, and copy via the bundled `figma` MCP server (`<plugin>/shared/figma.md`), and record the link on the requirement with `workbench.py link`.
   - **Screenshot(s) or existing HTML prototype:** inspect every visible screen and state (open HTML prototypes in the host's browser tool and click through them).
   - **PRD or spec link/text:** extract the proposed flow, constraints, and open assumptions (record PRD/Doc links with `workbench.py link`).
2. **Capture the Current UI baseline & check sibling requirements:** read `product-packs/<slug>/ux-patterns.md` if it exists, and run `python3 "<plugin>/scripts/workbench.py" siblings --root . --requirement <ID>` to catch overlaps with other active work in the same product line. Summarize the current entry point, screen structure, visible controls, and interface copy. Remember: a Figma frame, screenshot, or PRD shows **current or proposed UI**, never authoritative backend product behavior.

## 2. Parallel reality check

Run only the checks that could change your diagnosis, in parallel:

- **Line A, product facts (Technical Library):** dispatch 1–3 targeted agents (per [discovery.md](discovery.md) step 2, line A) for any product capability, limit, permission, or system rule the supplied design assumes. Cite Technical Library pages; mark anything unsupported as `Unconfirmed`.
- **Line B, internal discussions (Zoom, if connected and the Zoom assets capability is On):** first run `workbench.py scope list --root . --requirement <ID>` (it prints the capabilities and records this conversation's requirement so an Off switch is enforced); if Zoom assets is Off, say so in one sentence and skip this line. Otherwise dispatch 1 agent (per [discovery.md](discovery.md) step 2, line B, with the scope entries that are already confirmed; no scope extraction here) to check whether PM/engineering already settled constraints or raised review concerns about this requirement in meetings, chats, or docs. If Zoom is not connected, say so in one sentence and continue. Capture any unsettled review feedback via `<plugin>/shared/review-feedback.md`.

## 3. Diagnose gaps and edge cases

Evaluate the supplied design along four lenses, keeping the report tight (about one screen):

1. **Inferred JTBD & Threat check:** state the provisional Must job(s) (`J1`, `J2`, …) and Threat(s) the design appears to serve, and call out where the current design fails to answer a Threat or leaves a success criterion unreachable.
2. **Fact & discussion alignment:** mismatches against Technical Library facts (cited) or settled Zoom constraints (with date and link; never treat Zoom-only product behavior as a verified fact).
3. **First-principles UX issues:** blocking issues first (`Must fix`), then items worth discussing (`Worth discussing`), anchored to exact visible elements.
4. **Missing edge-state audit:** explicitly check and flag any missing or underspecified state among:
   - Empty / first-use state
   - Loading / long-running state
   - Error / failure & recovery state
   - Permission / role / eligibility state
   - Extreme content / scale (long names, many items, overflow)

If the designer only asked for a standalone critique (no revision), offer to run the full `principle-grounded-design-review` or save actionable findings via `<plugin>/shared/review-feedback.md`, and stop there unless they want to iterate.

## 4. Confirm what to change (Pause 1 equivalent)

Present the diagnosis in the language set in `personal/profile.md` as a numbered list of concrete findings and missing edge states, with your recommendation on which ones to address now. Ask the designer:

- Which items to fix in the next iteration (and confirm/adjust the inferred Must job(s) and Threat)?
- Whether to record any settled Zoom constraints found in step 2 into `decisions.md` (same rules as [discovery.md](discovery.md) Pause 1: check duplicates per `<plugin>/rules/record-keeping.md` → Cross-Record Consistency, set status `Not in design yet`, source `design-brain discovery`, then run `build-dashboard.py`).
- Whether they want to **jump straight to revising the flow and clickable prototype**, or **compare 2–3 alternative directions (`wireframes.html`) first** (offer this when the core flow itself needs rethinking).

After the designer answers, save a formal version of the folder as it stands before the revision (`--stage flow --trigger "milestone pause-1"`, [SKILL.md](SKILL.md) → Versions).

## 5. Iterate into ux-flow.md and prototype

Once the designer selects the changes:

1. If they want to compare structural directions first, run step 2 ("Choose the direction, then grill the details") of [design.md](design.md).
2. Otherwise, grill only the unresolved interaction details needed for the chosen fixes (one short round at most), then write `ux-flow.md` per [design.md](design.md) step 3, adding two short sections when `discovery.md` was skipped:
   - **Current UI baseline:** link/reference to the supplied Figma frame or screenshot and the existing layout/controls being preserved or changed.
   - **Changes from baseline:** bullet list mapping each confirmed diagnosis item to the updated step/state in the flow.
3. Build and click-verify `prototype-lofi/index.html` per [design.md](design.md) step 4, ensuring every newly added edge state and Threat scenario is listed in `db-meta` so the review controls can switch to it, then stop at **Pause 2**.
