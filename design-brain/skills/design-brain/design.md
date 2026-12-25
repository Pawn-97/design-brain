# Design

Goal: let the designer explore and choose from real alternatives, write `ux-flow.md`, complete the chosen one as a clickable grayscale prototype, and, when requested, build Hi-fi in the selected design system.

Draw the options in step 2 before reading `<plugin>/shared/methods/first-principles-ux.md`. Then use it to check the options, `ux-flow.md` and both prototypes. Separate blocking findings from visual suggestions and points worth discussing. Blocking findings are fixed before the user sees anything, at every step. Read `personal/design-taste.md` first if it exists so candidate options, `ux-flow.md`, and prototypes respect the designer's confirmed personal taste and avoid recurring review pitfalls from draft 1.

## 1. Prepare the input

Read the full `discovery.md` when present, including tables, footnotes and prose alongside older jobs. Use the designer's brief and supplied material directly when Discovery was skipped. Check current decisions and their sources. Design can proceed without a map. Do not rewrite Discovery to fit a downstream format.

Design for the confirmed outcomes and constraints, including rules without a priority. Keep explicit priorities, success criteria, risk protections and exclusions. Preserve Must coverage over Should or Delight. Distinguish proposals, inferences and open decisions from agreed behavior. Resolve material conflicts with the designer. Never invent a job, priority, concern or criterion to fill a template.

Anchor the design in the existing layout, entry point and terminology when a UI baseline, screenshot or Figma reference is available. Respect its stated scope. Use [Research by question](../../shared/research.md) to verify missing product facts in the Technical Library. Consult internal discussions only on request. Continue independent design work and keep any affected options conditional until their prerequisites are verified.

## 2. Choose a direction

Follow [Compare three options first](SKILL.md#compare-three-options-first) to decide whether to compare and how many. Reuse a selected direction. Resolve other gaps through [how to resolve uncertainty](SKILL.md#decide-how-to-resolve-uncertainty).

**Draw first, check after.** Start from the request, confirmed constraints, verified facts, the UI baseline and the designer's taste. First settle what success means here, such as what counts as enough and what must never happen. Then choose layout and interactions freely. Use the same scenario and data in every option.

**Make every option one the designer could pick as it is.** Each meets the confirmed scope and Must coverage by itself and suits a different situation, way of working or priority. The same idea in another layout is not another option. Neither is one that needs a piece of another option to work. If an option depends on a capability nobody has confirmed, say so on the option. Novelty is welcome when it helps, never required.

**Help them compare.** For each option say when to choose it, what is good and what it costs. Show the main screen before and after the key action without making the designer click to see it, and make that action work. Recommend one and say why.

Follow [Lo-fi visuals](#lo-fi-visuals) and the interaction requirements in step 4. Separate comparison notes from interface copy. For multiple options in `wireframes.html`, mark each frame with `data-db-option`, list options and mixable parts in `db-meta` and inject the [decision bar](../../shared/prototype-studio.md). A single preview needs no picker.

Walk each path under first-principles UX, using the static checks for static artifacts. Fix blocking findings before showing anything. Inspect every rendered frame as in step 4, test promised interactions in the browser and link the preview. Resolve only the open choice. Check any mix for conflicts, outcomes and recovery. Record the chosen direction and supporting evidence in `ux-flow.md`. Keep unselected proposals separate.

## 3. Write ux-flow.md

Follow the designer's requested format when specified. Use the document language in `personal/profile.md`. Organize the flow around what drives the behavior, such as actions, roles, rules or state transitions. Choose steps, a table, a Mermaid diagram or a combination that makes the behavior clear. No fixed headings or job list are required.

- Explain the chosen direction and why. Link `wireframes.html` when available and summarize the alternatives and trade-offs. Include the relevant UI baseline when supplied.
- Show how someone enters, what triggers each change, the conditions that apply, the system response and the observable result. Include relevant empty, loading, permission, error and recovery paths. Keep open branches conditional and separate from the agreed path.
- Trace each confirmed requirement to its behavior and expected result, citing the relevant passage, table row or active decision ID inline. Reuse existing references across revisions. When needed, give a step or scenario a local reference without assigning a business priority. Flag missing evidence or acceptance criteria explicitly.

**Compatibility.** Retain existing job and risk references (e.g. `J1 (Must)`, `J2 (Should)`, `J1.threat`) with their original meaning, including in mixed documents. Keep explicitly unranked items unranked and retain scenario IDs. Use the supported state IDs where applicable (`state:normal`, `state:empty`, `state:error`, `state:no-permission`, `state:dense`, `state:loading`). Add relevant business states using `state:custom-<slug>` in the flow and Studio.

Check against the full source. Every in-scope requirement needs a reachable result and any stated protection, every step needs feedback, and no blocking finding may remain. Report gaps as unresolved. An empty list of recognized IDs cannot establish coverage.

**Before prototyping.** Translate confirmed rules and outcomes directly into the prototype's `requirements` entries. Reuse existing `jobs` where applicable. Keep the flow intact. Never add placeholder jobs, invent priorities or mark an unknown criterion as met.

## 4. Build the low-fidelity prototype

Write `prototype-lofi/index.html`. Complete the chosen option: keep its layout, hierarchy and visual treatment and add the missing steps, states and recovery. Do not redraw it:

- **One file, opened directly:** inline HTML, CSS, and JavaScript. No framework, server, build step, or persisted data; keep state in memory.
- **Grayscale and finished:** follow [Lo-fi visuals](#lo-fi-visuals).
- **Follow `ux-flow.md`:** each step can be reached by clicking. Represent the empty, error, and edge states described in the flow, and make them reachable.
- **Keep logic apart from the view:** put the flow's state machine, validation, mock data, state presets, and copy strings in one `<script id="app-state">` block; the rendering code only reads from it. Edits and Apply changes then touch one place, and the Hi-fi rebuild can carry the same behavior over.
- **Review controls (`<plugin>/shared/prototype-studio.md`, section 1):** do not hand-write a controls bar. Put the product UI in `<main id="product-canvas">`, make every scenario and state from `ux-flow.md` render from `data-db-scenario` / `data-db-state` (or the `db:change` event), give key controls a `data-db-id`, and write the `db-meta` block (requirements with source references, existing jobs, scenarios and applicable states). Then run `python3 "<plugin>/scripts/studio.py" inject "<folder>/prototype-lofi/index.html"`, fix any `db-meta` problem it reports, and re-run it after every later edit.
- **Use English interface copy** unless `personal/profile.md` says otherwise. Use the product user's language, not internal terminology.
- **Follow the Lo-fi quality rules** below.

### Lo-fi visuals

Lo-fi limits color, never care. Type, spacing, hierarchy and emphasis get full design attention in wireframes and prototypes. "It is only low fidelity" is not a reason to skip them.

- **Black is the only accent.** Use a white page, near-black text and system fonts. Give the selected item and the primary action a solid black fill with white text, so both stand out at a glance. Whatever looks selectable must respond to a click, so give read-only results a plainer look. Use no blue or other accent, including links, focus rings and native controls (`accent-color: #111`).
- **Never mark a selection with only an outline or a pale gray fill.** Light gray may separate regions, highlight the row being worked on or mute read-only content.
- **One clear focus per screen.** Rank content by size, weight and position. Give the main decision the most space and contrast. Keep supporting detail quieter but readable.
- **Generous, consistent spacing.** Let rows breathe, align columns and separate groups with space. When a panel gets crowded, order it by the decision being made and move secondary detail away instead of shrinking the text.
- **Status without color.** Use words, weight and simple symbols for warnings and errors.

These apply to new Lo-fi work. A local edit keeps the page's existing look.

### Lo-fi quality rules

Fix findings in place without flattening the chosen design. Keep the grayscale shell, product terms, scenarios and review controls for formal work. For explicit informal exploration only, match the artifact to the validation goal in [explore.md](explore.md).

**Visual defaults.** Prefer a single frame, meaningful spacing and short headings. Nested groups, dividers and visible repeated actions are suggestions to review. Keep them where they clarify real grouping, preserve familiar product patterns, support touch, or make frequent actions easier. Keep conditions, eligibility, consequences and recovery cues visible next to the affected action.

**Interaction requirements.** Hidden secondary actions must remain keyboard reachable and become visible on focus. Mark repeated actions `data-db-secondary`. If hiding an action, reserve its space and reveal it on hover and focus-within. Never rely on hover on touch devices.

- **Multi-level menus.** Match the product's input model. Use menu and menuitem roles, associate the trigger with its submenu via aria-controls or an adjacent menu, and optionally mark the menu `data-db-menu="hover|click|touch"`. Test reaching and choosing an item, switching, backing out and reopening. For hover, move diagonally across the next row. For touch, tap without hovering. Use real keys to enter, see focus, select, escape and recover focus. Synthetic probes sample a branch and cannot certify native input or focus styling.

Use [scope and evidence](../../shared/behavior-checks.md#scope-and-evidence) to select target viewports. For a local change preview affected and adjacent states first. Use full checks for broad or uncertain impact and all formal reviews and delivery.

1. **Contract check:** run `python3 "<plugin>/scripts/proto-verify.py" --input "<folder>/prototype-lofi/index.html" --render`. It checks the review controls and recognized job, Threat and state IDs. Check requirements outside that coverage against the flow in the walkthrough. Fix every error (in the page or in `ux-flow.md`, whichever is wrong), re-run `studio.py inject`, and repeat until it passes. Judge each warning and say which ones you left.
2. **Self-check:** `--render` opens a copy of the page in headless Chrome at 1280px, runs the Self-check (`window.DesignBrainStudio.audit()`) in every scenario and state, and lists its findings under `[render]`. Fix every error it lists (sideways scrolling, elements outside the window, cut-off content, text spilling out of controls, empty views, script errors, and interaction problems: wrapped control labels, covered text, hidden row actions that Tab cannot reach or reveal, and menus that close en route or lose keyboard access), and build any state it warns looks exactly like the default. Judge each warning (nested boxes, dividers, small misalignments, row actions always shown) against the Lo-fi quality rules, and say which warnings you left and why. Repeat until it passes. If `proto-verify.py` warns that Chrome was not found, run the Self-check in the host's browser tool instead: open the page, resize the window to 1280px wide, keep the tab in front, and run `await window.DesignBrainStudio.audit()`. If neither can run, tell the user the self-check did not run.
3. **Look at the rendered page:** the rendered pixels decide, not the CSS values you wrote or computed. At the desktop baseline and target viewport sizes, take a screenshot of every scenario and state, and zoom in where content is dense. Compare with [Lo-fi visuals](#lo-fi-visuals): the selection, the primary action and the main decision must stand out at a glance. Check alignment, unwanted line wrapping (control labels and navigation items above all), cramped or uneven spacing, and anything drawn over text. Also check the Lo-fi quality rules: nested boxes, extra dividers, hidden-row actions, and menu behavior. Fix usability issues and look again.
4. **Verify critical behavior** per `<plugin>/shared/behavior-checks.md`. Use synthetic data for success and material failure/retry cases. Link the requirement and decision IDs when applicable. Report missing criteria, unrun cases and failed observations separately from verified results.
5. **Click through** every step and scenario in `ux-flow.md`. For each confirmed requirement, start from its trigger and check the result, applicable restrictions and stated protections on screen. Confirm that every clickable control responds and no link or action is dead. Fix issues and repeat the affected path. Then review it with first-principles UX: walk the path, apply every principle, and run the separate checks in its Boundaries section. Fix every blocking finding before showing it; keep findings worth discussing for the user.

Done when `proto-verify.py` and the self-check report no errors, the rendered page shows no alignment, wrapping, spacing, or covering problem and meets the interaction requirements, every step and scenario has been clicked through successfully, the prototype meets every confirmed success criterion, and no blocking finding remains.

## Pause 2

Save a formal version first (`--stage lofi --trigger "milestone pause-2"`, [SKILL.md](SKILL.md) → Versions). Then give the user a path they can open directly. Briefly report the requirements, steps and scenarios covered, any omissions or unverified outcomes, the `proto-verify.py` and self-check results in one line (or that the self-check could not run), and findings worth discussing. Offer independent reviews when the next step is open. Honor an existing choice of either, both or neither:

- **Design review** uses [principle-grounded-design-review](../principle-grounded-design-review/SKILL.md) to assess hierarchy, comprehension and task flows.
- **Content review** uses [prism-content-design](../prism-content-design/SKILL.md) to check English UI text, including voice, terminology and formatting. It works with any prototype and needs no ZoomKit installation.

When resuming an unchanged prototype, go straight to the requested task without replaying Pause 2 or saving another milestone. Follow [Continue a requirement](SKILL.md#continue-a-requirement) when the next step is open.

### Review the prototype

Review only the selected Lo-fi or Hi-fi page and the requested scope. For one wording question, answer directly with [Prism](../prism-content-design/SKILL.md). For other [focused questions](critique-first.md#focused-feedback), use focused feedback. Neither writes files.

For formal review, run only the chosen reviews. Give each reviewer the absolute paths to the bundled skill, requirement folder and selected page, the scope and exclusions, and the response language from `personal/profile.md`. Run separate background reviewers in parallel when authorized and available, otherwise perform separate passes. Open the page in the host's browser and exercise the relevant paths. Use Studio controls to reach states and exclude them from both reviews. Report any missing coverage.

> **Design review.** Invoke `principle-grounded-design-review` and review `<selected prototype path>`, including each in-scope step and scenario. Use the full `discovery.md`, `ux-flow.md` and effective decisions where available for the page goal, design intent and product rules. Include prose, table rows and footnotes alongside legacy tasks. Judge whether users can achieve each confirmed outcome under its stated conditions, including unranked requirements, every Must job's success criteria and any stated Threat. Cite the source passage or decision ID. Judge comprehension for <known users, what they already know and how often they use this surface, or "unknown">. Distinguish supported risks from hypotheses and keep unresolved permissions, scope and proposals open. Put any decision-changing question they leave open under To verify and finish the review without waiting. Skip the annotated HTML. Return the full review in <language>. Do not edit files.

> **Content review.** Invoke the bundled [prism-content-design](../prism-content-design/SKILL.md) on `<selected prototype path>`. Read both references and check all user-facing strings across the selected states. Return the full findings table, summary and coverage in <language>. Preserve the UI language for current and suggested text. Do not edit files.

Wait for all selected reviews. Compare their coverage with the requested scope and observed behavior. Lead with the highest-impact supported finding. Summarize must-resolve UX issues, terminology or consent risks, other significant copy changes and open questions as applicable. Flag overlap with earlier findings and any choice that affects the agreed next step. Keep each full report, severity, evidence and coverage intact. Copy findings alone do not change the design verdict. A review alone does not authorize revisions.

For read-only or standalone requests, give the reports in chat and stop before writes or imports. For a saved requirement review, prepend one `## YYYY-MM-DD · Round N` to `review-lofi.md`, preserving earlier rounds. Identify the reviewed stage, path and [source revisions](../../shared/behavior-checks.md#source-checks). Include each requested report verbatim in a separate section. Note any missing criterion or unresolved conflict separately. Link the saved report.

Use [review feedback](../../shared/review-feedback.md) to capture actionable findings as `New` with source type `AI review` and source `review-lofi.md#round-N`. Combine overlapping findings from the same round and check existing feedback before importing.

For tracked decisions or `FB-NNN` feedback, follow [apply-changes.md](apply-changes.md) for the selected design and scope. For other revisions, follow [Revisions](#revisions-where-to-re-enter) and verify the affected paths as in step 4. Return to Pause 2 for Lo-fi changes. Changes to Discovery or direction need the designer's agreement first.

## 5. High fidelity, when requested

Repeat the same critical outcomes on both pages per `<plugin>/shared/behavior-checks.md` before delivery. Resolve discrepancies and report any unverified paths.

Use the [design system choice](../../shared/zoomkit.md) for builds and edits. Respect the selected Lo-fi, flow and decisions. Use only the allowed parts of a Figma reference (a shell supplies no interaction decisions). Resolve routine component mappings yourself. Improve spacing, hierarchy and layout while preserving scope, steps, states, explanations, safeguards, copy intent and feedback. For a behavior change, substantial component gap or conflicting guideline, show the relevant alternatives side by side with consequences and a recommendation. Get the designer's choice before changing the affected part.

Build `prototype-hifi/index.html`. Reuse state logic and metadata where possible. Keep review controls, requirements, scenario and state IDs, pins and behavior targets stable across view changes. Keep state in memory. Use `<main id="product-canvas">` for the frame and reserve `var(--db-studio-top, 0px)` in full-height layouts. Run `studio.py inject` per [Prototype Studio](../../shared/prototype-studio.md).

Set Hi-fi `db-meta.designSystem` to `zoomkit` for a ZoomKit build or the chosen alternative name otherwise. For ZoomKit, invoke its prototype skill and follow its build loop. Pick a suitable shell from the target platform (desktop-app, meeting or blank). Use the shell's .app or .stage as the canvas, keep local runtime and assets beside the page and map components using the element catalog.

Run `proto-verify.py --input "<folder>/prototype-hifi/index.html" --render`, inspect rendered views and check every step, scenario and console in the browser. Run applicable system checks. Review with first-principles UX as in step 4. Resolve blocking findings before showing the page. Require clean checks, working scenarios and verified critical outcomes for completion. Report gaps and any unchecked differences.

Save a formal version (`--stage hifi --trigger "milestone hifi"`, [SKILL.md](SKILL.md) → Versions). Link the page and screenshots, report custom parts, copy changes, verification and findings worth discussing. Offer walkthrough, handoff, drift review, bundled preview or confirmed pattern capture when relevant.

### Share via Figma HTML upload (optional)

When the designer wants to share the prototype for team preview and comments in Figma (no extra hosting needed):

1. Bundle `prototype-hifi/index.html` (or any multi-file prototype directory) into one zero-external-dependency HTML file:
   ```bash
   python3 "<plugin>/scripts/bundle-html.py" --root . --input "<folder>/prototype-hifi/index.html"
   ```
   Pass `--strip-controls` if the designer wants a clean stakeholder preview: it removes the review controls, and the page opens in its first scenario and state. Report any `missing` or `external` URL warnings returned by the script.
2. Give the designer the clickable path to `<folder>/prototype-hifi-share.html` and regenerate the dashboard (`build-dashboard.py`) so **Shareable HTML** appears in Design assets.
3. Tell the designer they can upload `prototype-hifi-share.html` directly to Figma for team preview and comments, then paste the Figma link back here so you can attach it (`workbench.py link`), sync Figma comments (`<plugin>/shared/figma.md`), and run Apply changes ([apply-changes.md](apply-changes.md)) to fold team feedback straight back into the prototype.

## Local edits

For a change to wording, visuals or an existing state's presentation, use the selected page or the only unambiguous target and follow [Quick](quick.md).

## Revisions: where to re-enter

A revision changes an existing design because of new information: a PM suggestion, an engineering limit, review feedback, a decision, an earlier discussion the designer shares, or the designer going back to an earlier version. Compare the [source revisions](../../shared/behavior-checks.md#source-checks) before editing. Identify affected map nodes, flow steps, prototype checks, review findings and handoff statements by their existing references. For [tracked changes](apply-changes.md), keep the feedback workflow and its evidence requirements. Use the table within the approved scope. Leave excluded files untouched and report any remaining differences. Find the earliest layer the new information changes:

| The new information changes… | Re-enter at | Then |
|---|---|---|
| users, scope, business rules, required outcomes, risks or the problem | Discovery (update `discovery.md` and follow [step 5](discovery.md#5-choose-a-visual)) | Pause 1 again, then `ux-flow.md`, low fidelity, Pause 2 |
| information architecture, entry points, the core path | direction (compare options for the affected part in `wireframes.html` as in step 2, settle it with the designer) | `ux-flow.md`, low fidelity, Pause 2 |
| steps, states, edge cases | flow (`ux-flow.md`) | low fidelity (and high fidelity if it exists), Pause 2 |
| only presentation or copy | [local edits](#local-edits) on the selected prototype | Pause 2 for low fidelity; none for high fidelity only |

- **Flow or interface only** (the last two rows): proceed with clear, authorized edits. Resolve conflicts or scope changes first. For a local edit keep the existing page and verify it without rebuilding earlier stages.
- **Discovery or direction** (the first two rows): redoing them takes longer and rewrites more files, so ask first. In one message say which new information reaches that layer and why, where you would re-enter, and which downstream files would be redone or checked; start only after the designer agrees. In Apply changes this goes into the impact preview and is confirmed with the scope, so it adds no extra stop. If the designer prefers a lighter change, do it at the layer they choose and flag the discrepancy as unconfirmed in the version summary or in `discovery.md` if its revision was approved.
- When it is unclear which of two layers the change reaches and the two lead to different work, ask; otherwise decide yourself.
- **Verify the impact** using each affected stage's usual rules (blocking first-principles findings fixed first, prototypes clicked through by you). Check downstream dependencies and revise only affected work within scope. Report excluded stages as unchecked unless actually verified.
- **Save the version** when the run ends, as [SKILL.md](SKILL.md) → Versions says, adding `--reentered <research|direction|flow|lofi|hifi>` for the layer you re-entered.
