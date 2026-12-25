# Critique-First Track

Goal: start from an existing design artifact the designer already has — a Figma link, screenshot(s), an existing prototype, or a draft PRD/spec — diagnose what is strong, what conflicts with product facts or team discussions, and which outcomes, constraints or edge states are missing, then iterate directly into an updated `ux-flow.md` and clickable prototype without forcing a from-scratch Discovery.

Read `<plugin>/shared/methods/first-principles-ux.md` before evaluating.

## Focused feedback

For a local question, apply the same first-principles UX rules to the requested area. Use the artifact, brief and relevant decisions. Lead with the most consequential finding, the exact visible evidence, the effect on the task and a concrete recommendation. Cite any product fact or mark it Unconfirmed. Label behavior a still image cannot establish as To verify. Use the same evidence and severity if expanding to formal review. Answer in chat and stop. No link, file, feedback, decision or design changes.

## 1. Inspect the supplied artifact

1. **Read what the designer brought:**
   - **Figma link:** read the frame(s), layers, and copy via the bundled `figma` MCP server (`<plugin>/shared/figma.md`), and record the link on the requirement with `workbench.py link`.
   - **Screenshot(s) or existing HTML prototype:** inspect every visible screen and state (open HTML prototypes in the host's browser tool and click through them).
   - **PRD or spec link/text:** extract the proposed flow, constraints, and open assumptions (record PRD/Doc links with `workbench.py link`).
2. **Capture the Current UI baseline & check sibling requirements:** read `product-packs/<slug>/ux-patterns.md` if it exists, and run `python3 "<plugin>/scripts/workbench.py" siblings --root . --requirement <ID>` to catch overlaps with other active work in the same product line. Summarize the current entry point, screen structure, visible controls, and interface copy. Remember: a Figma frame, screenshot, or PRD shows **current or proposed UI**, never authoritative backend product behavior.

## 2. Check assumptions

Follow [Research by question](../../shared/research.md) for assumptions that could change the diagnosis. Check [source access](SKILL.md#source-access) first. Verify product rules against Technical Library pages. Use permitted discussions for settled constraints and concerns, recording unsettled review feedback via [review feedback](../../shared/review-feedback.md) when in scope. Diagnose visible issues immediately and keep evidence-dependent findings provisional.

## 3. Diagnose gaps and edge cases

Lead with the issue that most affects the reader’s decision. Explain its impact across screens once and cite the relevant passages or links where useful. Keep the diagnosis as short as the evidence allows. Evaluate all four lenses below.

1. **Outcome and constraint check:** compare the artifact with the brief, relevant Discovery passages and active decisions. Identify unreachable outcomes, broken rules or unaddressed risks. Label inferred intent as a hypothesis and cite the visible evidence. Do not infer priority or permissions from a screen.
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

- Which issues should be addressed now? Clarify any inference that would change the chosen scope or behavior.
- Whether to record any settled Zoom constraints found in step 2 into `decisions.md` (same rules as [discovery.md](discovery.md) Pause 1: check duplicates per `<plugin>/rules/record-keeping.md` → Cross-Record Consistency, set status `Not in design yet`, source `design-brain discovery`, then run `build-dashboard.py`).
- Whether they want to **jump straight to revising the flow and clickable prototype**, or **compare alternative directions first** (offer this when the core flow itself needs rethinking).

After the designer answers, save a formal version of the folder as it stands before the revision (`--stage flow --trigger "milestone pause-1"`, [SKILL.md](SKILL.md) → Versions).

## 5. Iterate into ux-flow.md and prototype

Once the designer selects the changes:

1. If the chosen changes alter how the core task works, or they want to compare, follow [design.md](design.md) step 2. Otherwise follow [how to resolve uncertainty](SKILL.md#decide-how-to-resolve-uncertainty) for the chosen fixes.
2. In either case, write `ux-flow.md` per [design.md](design.md) step 3. Reference the supplied baseline and map each approved finding to the changed behavior or state. Leave unapproved suggestions out of the agreed flow.
3. Build and click-verify `prototype-lofi/index.html` per [design.md](design.md) step 4, ensuring every newly added edge state and documented risk scenario is listed in `db-meta` so the review controls can switch to it, then stop at **Pause 2**.
