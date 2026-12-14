# Design

Goal: choose a design with the user by comparing wireframes, write `ux-flow.md`, build a clickable grayscale prototype that follows the flow, and, when requested, rebuild it with ZoomKit.

Read `<plugin>/shared/methods/first-principles-ux.md` before step 2. It is the binding rule set for this whole stage: the candidate options, the wireframes, `ux-flow.md`, and both prototypes. Its Classify findings section defines two classes, referred to here as blocking findings (the first class) and findings worth discussing (the second). Blocking findings are fixed before the user sees anything, at every step. Also read `personal/design-taste.md` if it exists so candidate options, `ux-flow.md`, and prototypes respect the designer's confirmed personal taste and avoid recurring review pitfalls from draft 1.

## 1. Prepare the input

Use `discovery.md` when it exists; its jobs to be done (J1, J2, …) are what this stage must solve. Must jobs set the scope. Should jobs and Delight are extras, never pursued at the cost of a Must job. Each Threat is something the design must answer, and each success criterion is something the prototype must let a user reach. If `discovery.md` contains a **Current UI baseline** (or the designer supplied a screenshot or Figma link of the existing surface), read it first and anchor the wireframes, `ux-flow.md`, and low-fidelity prototype into that real surrounding layout, entry point, and visible terminology instead of inventing an unrelated screen. If the user skipped Discovery, start from their description and write down, in one line each, the job or jobs you are designing for; confirm them with the user in the first grilling question. For product facts the design depends on, dispatch Technical Library agents as described in [discovery.md](discovery.md), step 2, line A (skip line B, internal discussions, unless the user asks for it). Wait for all those searches, check the source links, and mark unverified facts as unconfirmed before entering step 2 below.

## 2. Choose the direction, then grill the details

1. **Settle the direction.** Invoke `grilling` for the direction-level questions, starting from the Must jobs: where the flow starts, what the core task is, and what result the user ends with. Converge on 2–3 candidates that differ in flow or information architecture, rather than only layout or wording. Every candidate solves every Must job. Follow any option-count preference in `personal/profile.md`. When the space is narrow, explain why, offer one option, and skip the wireframes.
2. **Draw the candidates.** Write `wireframes.html` in the requirement folder:
   - One file, opened directly: inline HTML and CSS, grayscale, outlines, and system fonts, the same style as the low-fidelity prototype. Follow the Lo-fi quality rules in step 4. The notes under each frame are the comparison, not interface copy, so the decorative-text rule applies only inside the frames.
   - One labeled frame per candidate, side by side. Each frame shows the candidate's key screens in order (entry, core step, result) with real interface copy.
   - Under each frame: a one-sentence summary, which jobs it solves (Must and Should), how it answers each Threat, its trade-off judged by first-principles UX, and the likely wrong conclusion a first-time user could draw.
   - **Decision bar (`<plugin>/shared/prototype-studio.md`, section 2):** mark each frame with `data-db-option`, add a `db-meta` block listing the options and their mixable parts, and run `studio.py inject` on the page. The plugin adds the choose / mix / notes controls and the **Copy decision** bar, so the designer clicks a choice (or mix) and pastes it back into the conversation.
   - Walk each candidate's path as a static artifact under first-principles UX and fix its blocking findings before showing it.

   Open the page with the current host's browser tool, confirm every frame renders, and look at each frame as in step 4's rendered-page check. Give the user the path and ask, as a `grilling` question, which candidate to take forward; record any mix they ask for.
3. **Grill the selected option.** Continue `grilling` on that option: what the user does at each step, how the system responds, and how empty, error, and edge states work.

Done when the `grilling` frontier is empty and one option is selected. Record the outcome in `ux-flow.md`; do not add a separate confirmation round.

## 3. Write ux-flow.md

Write in the language set in `personal/profile.md`. Include these sections and translate their headings into the output language:

- **IDs (whatever the language):** write each job as `J1 (Must)` / `J2 (Should)`, its Threat as `J1.threat`, and every state the flow covers as `` `state:empty` `` (`state:normal`, `state:empty`, `state:error`, `state:no-permission`, `state:dense`, `state:loading`). The prototype's `db-meta` uses the same IDs, and the plugin's checks match on them, so keep them in English and spelled exactly. Describe other states (disabled, partial) in prose.
- **Jobs:** the job numbers and one-line job stories this design solves, with their priority, copied from `discovery.md` (or defined in Quick / Critique-First), each with its `J<n>.threat` and success criteria.
- **Current UI baseline:** *(optional; include here when `discovery.md` was skipped and a screenshot or Figma frame was supplied)* link/reference and the existing layout, entry point, and controls being modified.
- **Options considered:** one sentence, the jobs it solves, and the trade-off for each, with a link to `wireframes.html` when it exists. Omit when wireframes were skipped.
- **Selected option.**
- **Flow diagram:** Mermaid.
- **Step-by-step behavior:** for every step, state the job it serves, the entry point, user action, and system feedback; cover applicable empty, error, and edge states.
- **Jobs check:** for each job, the steps that complete it, how each success criterion is reached, and where the design answers its Threat. A Must job without this is not done.
- **Open questions.**

Done when every Must job's success criteria and Threat are covered in the jobs check, every step has system feedback, applicable empty, error, and edge states are covered, and no step has a blocking finding.

## 4. Build the low-fidelity prototype

Write `prototype-lofi/index.html`. This is a disposable draft for checking whether the flow works:

- **One file, opened directly:** inline HTML, CSS, and JavaScript. No framework, server, build step, or persisted data; keep state in memory.
- **Grayscale:** use grays, outlines, and system fonts, with one accent color for the primary action. Leave visual polish for high fidelity.
- **Follow `ux-flow.md`:** each step can be reached by clicking. Represent the empty, error, and edge states described in the flow, and make them reachable.
- **Keep logic apart from the view:** put the flow's state machine, validation, mock data, state presets, and copy strings in one `<script id="app-state">` block; the rendering code only reads from it. Edits and Apply changes then touch one place, and the Hi-fi rebuild can carry the same behavior over.
- **Review controls (`<plugin>/shared/prototype-studio.md`, section 1):** do not hand-write a controls bar. Put the product UI in `<main id="product-canvas">`, make every scenario and state from `ux-flow.md` render from `data-db-scenario` / `data-db-state` (or the `db:change` event), give key controls a `data-db-id`, and write the `db-meta` block (jobs, states, scenarios with the same IDs as `ux-flow.md`). Then run `python3 "<plugin>/scripts/studio.py" inject "<folder>/prototype-lofi/index.html"`, fix any `db-meta` problem it reports, and re-run it after every later edit.
- **Use English interface copy** unless `personal/profile.md` says otherwise. Use the product user's language, not internal terminology.
- **Follow the Lo-fi quality rules** below.

### Lo-fi quality rules

These rules apply to `wireframes.html` and `prototype-lofi/index.html`. A broken rule is a blocking finding.

**Layout and information**

- **One level of framing.** Do not put a bordered, shadowed, or filled box inside another: no cards inside cards, no tinted panel holding cards. Form controls, chips, and floating layers (menus, popovers, dialogs) are not boxes for this rule. Group content with spacing and alignment instead of frames.
- **No extra dividers.** No line at the top or bottom edge of a group, no two lines next to each other, and no line where spacing already separates the groups. Row lines in a data table are fine.
- **No decorative text.** No taglines, no subtitles under headings, no small labels above headings, and no sentences that describe what a screen or section is for. Show hierarchy with type size, weight, alignment, and spacing, not with text that explains the interface.
- **Keep the explanation a decision needs.** Text that states a consequence, condition, eligibility rule, or the reason something failed stays, next to the control it concerns. Mark its element `data-db-explain` (for example `data-db-explain="consequence"`), and give error messages `role="alert"`. Data such as timestamps, counts, and status lines is content, not explanation, and needs no mark.

**Controls and desktop menus**

- **Show repeated secondary actions by intent.** A secondary action that repeats on every row or item of a list (remove, edit, more on each row) stays hidden until that row is hovered, holds keyboard focus (`:focus-within`), or is being acted on. Mark each one `data-db-secondary`. Hide it with `opacity: 0`, never `display: none` or `visibility: hidden`, so it keeps its space (nothing moves when it appears) and stays reachable with Tab. Primary actions and actions that appear once on the screen stay visible.
- **Multi-level menus need an open delay, a close delay, and a safe triangle.** Open a submenu about 100–150 ms after the pointer rests on its item, and close it about 150–300 ms after the pointer leaves. While submenu B is open, form a triangle from the pointer's previous position and B's near-side top and bottom corners. As long as each new pointer position falls inside that triangle, keep B open, ignore the items the pointer crosses on the way, and move the apex to the new position. If the pointer stops inside the triangle for about 300 ms without reaching B, switch to the item under it. Build this in script with pointer events; CSS `:hover` alone cannot do it. Use `role="menu"` on each menu, `role="menuitem"` on items, `aria-haspopup="menu"` on items that open a submenu, and place the submenu `[role=menu]` beside its item inside the same parent.

Check it in this order; reading code is not a substitute for any of it:

1. **Contract check:** run `python3 "<plugin>/scripts/proto-verify.py" --input "<folder>/prototype-lofi/index.html" --render`. It confirms the review controls are injected and current, and that every Must and Should job, Threat, and state ID in `ux-flow.md` is in `db-meta`. Fix every error (in the page or in `ux-flow.md`, whichever is wrong), re-run `studio.py inject`, and repeat until it passes. Judge each warning and say which ones you left.
2. **Self-check:** `--render` opens a copy of the page in headless Chrome at 1280px, runs the Self-check (`window.DesignBrainStudio.audit()`) in every scenario and state, and lists its findings under `[render]`. Fix every error it lists (sideways scrolling, elements outside the window, cut-off content, text spilling out of controls, empty views, script errors, and broken Lo-fi quality rules: nested boxes, extra dividers, wrapped control labels, covered text, hidden row actions that Tab cannot reach or reveal, and submenus without delays or a safe triangle), and build any state it warns looks exactly like the default. Judge each warning (subtitles, labels above headings, descriptive sentences, field hints, small misalignments, row actions always shown) against the Lo-fi quality rules: delete decorative text, mark text that explains a consequence or condition `data-db-explain`, and say which warnings you left and why. Repeat until it passes. If `proto-verify.py` warns that Chrome was not found, run the Self-check in the host's browser tool instead: open the page, resize the window to 1280px wide, keep the tab in front, and run `await window.DesignBrainStudio.audit()`. If neither can run, tell the user the self-check did not run.
3. **Look at the rendered page:** the rendered pixels decide, not the CSS values you wrote or computed. At 1280px wide, take a screenshot of every scenario and state, and zoom in where content is dense. Check alignment, unwanted line wrapping (control labels and navigation items above all), cramped or uneven spacing, and anything drawn over text. Also check the Lo-fi quality rules: nested boxes, extra dividers, decorative text, hidden-row actions, and menu behavior. Fix what you see and look again.
4. **Click through** every step and scenario in `ux-flow.md`. For each Must job, act as that user: start from the trigger and confirm each success criterion can be reached and the Threat is answered on screen. Confirm that every clickable control responds and no link or action is dead. Fix issues and repeat the affected path. Then review it with first-principles UX: walk the path, apply every principle, and run the separate checks in its Boundaries section. Fix every blocking finding before showing it; keep findings worth discussing for the user.

Done when `proto-verify.py` and the self-check report no errors, the rendered page shows no alignment, wrapping, spacing, or covering problem and breaks no Lo-fi quality rule, every step and scenario has been clicked through successfully, every Must job's success criteria can be reached in the prototype, and no blocking finding remains.

## Pause 2

Save a formal version first (`--stage lofi --trigger "milestone pause-2"`, [SKILL.md](SKILL.md) → Versions). Then give the user a path they can open directly. Briefly say which jobs, steps, and scenarios the prototype covers, any Should job left out, the `proto-verify.py` and self-check results in one line (or that the self-check could not run), and findings worth discussing. Then offer an independent review before deciding what comes next, and let the user pick either, both, or neither:

- **Design review:** `principle-grounded-design-review` judges the interface and flow.
- **Content review:** checks every visible string against the ZoomKit content guidelines. Offer it only when the interface copy is English. It reads a file from the ZoomKit plugin; if that plugin is missing, follow `<plugin>/shared/zoomkit.md`.

With no review chosen, ask whether to revise the prototype, build the high-fidelity version, or generate a critique walkthrough (`walkthrough.html`, following `<plugin>/skills/show-me/SKILL.md`, Critique walkthrough section).

### Review the prototype

Dispatch one background agent per chosen review at the same time (a general Agent). A fresh agent reads the prototype as a newcomer rather than its author. Give each agent its task, filling in the requirement folder, the language set in `personal/profile.md`, and for the content review the absolute path of `reference/content.md` in the installed ZoomKit plugin (see `<plugin>/shared/zoomkit.md`):

> **Design review.** Invoke `principle-grounded-design-review` and review `<folder>/prototype-lofi/index.html`, opened in the host's browser tool. Click through every step and scenario. The fixed status bar and scenario buttons are prototype scaffolding: use them to reach states, and leave them out of the review. Take the page goal, design intent, and product rules from `ux-flow.md` and `discovery.md` in the same folder; judge whether a user in each Must job's situation can reach its success criteria, and whether its Threat is answered; they stand in for the user's answers. Put any decision-changing question they leave open under To verify and finish the review without waiting. Skip the annotated HTML. Return the full review in <language>. Do not edit files.

> **Content review.** Read the ZoomKit content guidelines at `<content.md path>` in full, then review every user-facing string in `<folder>/prototype-lofi/index.html`, opened in the host's browser tool, across every step and scenario so state-dependent text is included. Skip the status bar and scenario buttons. Return a table with columns for location (step and element), current text, issue, rule ID (such as `$rule:sentence-case` or `$term:log-in`), and suggested text. Group it into Fix (must and must-not rules, banned and deprecated terms, branded forms) and Consider (should and should-not rules); leave out Voice guidance, which is direction only. End with a two-line summary. Write explanations in <language>; keep current and suggested text in the interface language. Do not edit files.

Wait for every agent to return. Add the returns verbatim to `review-lofi.md` in the requirement folder as a new round: a `## YYYY-MM-DD · Round N` heading placed above earlier rounds, with one section per review under it. Leave earlier rounds as they are. The file format is in `<plugin>/rules/formats.md`. Then, in the conversation, give the path, summarize the must-resolve findings, the content issues under Fix, and the To verify questions, note which overlap with your findings worth discussing, and ask whether to revise the prototype (and which items) or make a high-fidelity version.

Use `<plugin>/shared/review-feedback.md` to capture the actionable findings as `New` feedback on this requirement, with source type `AI review` and source `review-lofi.md#round-N` for the round just saved. Combine overlapping findings from the same round and check existing feedback before importing. Keep the full review in `review-lofi.md`.

When the user asks for revisions, first find where to re-enter (Revisions, below). For flow or interface changes, follow [apply-changes.md](apply-changes.md) when addressing tracked decisions or `FB-NNN` review feedback (so `ux-flow.md`, statuses, and reply drafts stay in sync); otherwise apply the requested edits, click through the affected paths again as in step 4, and return to Pause 2. A change that reaches Discovery or the direction waits for the designer's agreement first.

## 5. High fidelity, when requested

Check that the ZoomKit plugin is installed, as in `<plugin>/shared/zoomkit.md`. Then invoke `zoomkit:prototype` (Codex: the `prototype` skill from the `zoomkit` plugin) and follow its build loop, with these additions. `ux-flow.md` and the confirmed low-fidelity prototype are the specification: they decide what exists, and ZoomKit decides how it looks.

- **Where it goes.** Scaffold to `prototype-hifi/index.html` in this requirement folder, so its `zoomkit/` runtime and `assets/` folders sit beside it in `prototype-hifi/`.
- **Pick the shell.** Product pages inside the Zoom client use `desktop-app`; anything in a meeting uses `meeting`; a stand-alone dialog, form, or card uses `blank`. Take the platform from `personal/profile.md` or `discovery.md`, and ask the user if neither says. The shells are desktop client surfaces: for a mobile or web design, tell the user and ask whether to use `blank` or stay at low fidelity.
- **Confirm the component map first.** Before writing the page, show the user a compact table, one row per low-fidelity block: the block, the shell region it goes in, the ZoomKit element(s) it becomes (from `need-to-element.md` and `elements.md`), and "no element" where nothing fits, which means a `zk-allow-custom` part that `check.mjs` will list as a gap. Wait for the user to confirm or adjust it, then build to the confirmed map.
- **Map, don't redesign.** Replace each low-fidelity block with its ZoomKit shell region or element. Keep every step, state, scenario, explanation, and feedback message, so every job the low-fidelity prototype solved stays solved. Keep the copy, except strings that break a must or must-not rule in ZoomKit's content guidelines; fix those and list each change. Keep state in memory.
- **Carry the behavior over, rebuild only the view.** Copy the low-fidelity `<script id="app-state">` block and `db-meta` block unchanged. Rewrite only the rendering code with ZoomKit elements: switch views by toggling the `hidden` attribute on zk elements from `db:change` (the templates do the same), not with page CSS, which ZoomKit limits to the page frame; elements the script creates are zk elements with `$variables` too. Keep the same `data-db-id` values, the `data-db-explain` and `data-db-secondary` marks, and the menu timing and safe triangle.
- **Keep the review controls:** make the page frame the canvas. In `blank`, add `id="product-canvas"` to `<main class="stage">`; in `desktop-app` and `meeting`, change `<div class="app">` and its closing tag to `<main id="product-canvas" class="app">…</main>`. Change the frame's `100vh` (`.stage` `min-height`, `.app` `height`) to `calc(100vh - var(--db-studio-top, 0px))` so the 44px controls bar does not push the bottom of the shell off screen. Then run `studio.py inject` on `prototype-hifi/index.html` (`<plugin>/shared/prototype-studio.md`, section 1). The runtime already carries `data-proto-controls` and `zk-allow-custom`, so `check.mjs` ignores it. Do not rebuild the bar by hand.
- **Change flow or content only to fix a blocking finding** that appears once real elements are in place, and tell the user what changed and why.

Verify in four passes: run `proto-verify.py --input "<folder>/prototype-hifi/index.html" --render`, which also compares it with the low-fidelity prototype and reports any job, Threat, scenario, or state the Hi-fi lost, and runs the self-check, as in step 4; click through every step and scenario in a browser and check the console for errors; run ZoomKit's `check.mjs` until it prints `clean` and look at both screenshots; then review with first-principles UX as in step 4.

Done when `proto-verify.py` and the self-check report no errors, every step and scenario works, `check.mjs` is clean, and no blocking finding remains. Save a formal version (`--stage hifi --trigger "milestone hifi"`, [SKILL.md](SKILL.md) → Versions). Give the user the page and screenshots as clickable links, the `custom parts` gaps `check.mjs` reported (except the prototype controls), and findings worth discussing. Offer next steps when helpful: generate a critique walkthrough (`walkthrough.html`, `<plugin>/skills/show-me/SKILL.md`), export an engineering handoff spec or run a Figma Drift Check ([handoff.md](handoff.md)), bundle a self-contained HTML share file for Figma preview (below), or — if a reusable UI pattern was confirmed on this product — offer to record it in `product-packs/<slug>/ux-patterns.md` (`<plugin>/rules/formats.md`, only after the designer confirms the wording).

### Share via Figma HTML upload (optional)

When the designer wants to share the prototype for team preview and comments in Figma (no extra hosting needed):

1. Bundle `prototype-hifi/index.html` (or any multi-file prototype directory) into one zero-external-dependency HTML file:
   ```bash
   python3 "<plugin>/scripts/bundle-html.py" --root . --input "<folder>/prototype-hifi/index.html"
   ```
   Pass `--strip-controls` if the designer wants a clean stakeholder preview: it removes the review controls, and the page opens in its first scenario and state. Report any `missing` or `external` URL warnings returned by the script.
2. Give the designer the clickable path to `<folder>/prototype-hifi-share.html` and regenerate the dashboard (`build-dashboard.py`) so **Shareable HTML** appears in Design assets.
3. Tell the designer they can upload `prototype-hifi-share.html` directly to Figma for team preview and comments, then paste the Figma link back here so you can attach it (`workbench.py link`), sync Figma comments (`<plugin>/shared/figma.md`), and run Apply changes ([apply-changes.md](apply-changes.md)) to fold team feedback straight back into the prototype.

## Revisions: where to re-enter

A revision changes an existing design because of new information: a PM suggestion, an engineering limit, review feedback, a decision, a pending `New input: NI-…` the designer hands you, or the designer going back to an earlier version. Before editing, find the earliest layer the new information changes:

| The new information changes… | Re-enter at | Then |
|---|---|---|
| users, jobs, success criteria, threats, the problem | Discovery (update `discovery.md` and run [step 5](discovery.md#5-draw-the-requirement-map) for its map) | Pause 1 again, then `ux-flow.md`, low fidelity, Pause 2 |
| information architecture, entry points, the core path | direction (redraw the affected part of `wireframes.html`, settle it with the designer) | `ux-flow.md`, low fidelity, Pause 2 |
| steps, states, edge cases | flow (`ux-flow.md`) | low fidelity (and high fidelity if it exists), Pause 2 |
| only interface, copy, visuals | low fidelity, or high fidelity when only it changes | Pause 2 for low fidelity; none for high fidelity only |

- **Flow or interface only** (the last two rows): carry on as before, with no extra question: Apply changes when the revision addresses tracked decisions or `FB-NNN` feedback, otherwise apply the edits directly.
- **Discovery or direction** (the first two rows): redoing them takes longer and rewrites more files, so ask first. In one message say which new information reaches that layer and why, where you would re-enter, and which downstream files would be redone or checked; start only after the designer agrees. In Apply changes this goes into the impact preview and is confirmed with the scope, so it adds no extra stop. If the designer prefers a lighter change, do it at the layer they choose and note under Unconfirmed in `discovery.md` (or in the version summary) what no longer matches.
- When it is unclear which of two layers the change reaches and the two lead to different work, ask; otherwise decide yourself.
- **Redo from there down** with each stage's usual rules (blocking first-principles findings fixed first, prototypes clicked through by you). Skip a downstream stage only after checking it still holds.
- **Save the version** when the run ends, as [SKILL.md](SKILL.md) → Versions says, adding `--reentered <research|direction|flow|lofi|hifi>` for the layer you re-entered (`--trigger "new-input NI-003"` when a new input started it). Then, for each new input the revision took in, `workbench.py handle-input --root . --requirement <ID> --input NI-003 --outcome <the version>`.
