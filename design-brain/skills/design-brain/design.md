# Design

Goal: choose a design with the user by comparing wireframes, write `ux-flow.md`, build a clickable grayscale prototype that follows the flow, and, when requested, rebuild it with ZoomKit.

Read `<plugin>/shared/methods/first-principles-ux.md` before step 2. It is the binding rule set for this whole stage: the candidate options, the wireframes, `ux-flow.md`, and both prototypes. Its Classify findings section defines two classes, referred to here as blocking findings (the first class) and findings worth discussing (the second). Blocking findings are fixed before the user sees anything, at every step. Also read `personal/design-taste.md` if it exists so candidate options, `ux-flow.md`, and prototypes respect the designer's confirmed personal taste and avoid recurring review pitfalls from draft 1.

## 1. Prepare the input

Use `discovery.md` when it exists; its jobs to be done (J1, J2, …) are what this stage must solve. Must jobs set the scope. Should jobs and Delight are extras, never pursued at the cost of a Must job. Each Threat is something the design must answer, and each success criterion is something the prototype must let a user reach. If `discovery.md` contains a **Current UI baseline** (or the designer supplied a screenshot or Figma link of the existing surface), read it first and anchor the wireframes, `ux-flow.md`, and low-fidelity prototype into that real surrounding layout, entry point, and visible terminology instead of inventing an unrelated screen. If the user skipped Discovery, start from their description and write down, in one line each, the job or jobs you are designing for; confirm them with the user in the first grilling question. For product facts the design depends on, dispatch Technical Library agents as described in [discovery.md](discovery.md), step 2, line A (skip line B, internal discussions, unless the user asks for it). Wait for all those searches, check the source links, and mark unverified facts as unconfirmed before entering step 2 below.

## 2. Choose the direction, then grill the details

1. **Settle the direction.** Invoke `grilling` for the direction-level questions, starting from the Must jobs: where the flow starts, what the core task is, and what result the user ends with. Converge on 2–3 candidates that differ in flow or information architecture, rather than only layout or wording. Every candidate solves every Must job. Follow any option-count preference in `personal/profile.md`. When the space is narrow, explain why, offer one option, and skip the wireframes.
2. **Draw the candidates.** Write `wireframes.html` in the requirement folder:
   - One file, opened directly: inline HTML and CSS, grayscale, outlines, and system fonts, the same style as the low-fidelity prototype.
   - One labeled frame per candidate, side by side. Each frame shows the candidate's key screens in order (entry, core step, result) with real interface copy.
   - Under each frame: a one-sentence summary, which jobs it solves (Must and Should), how it answers each Threat, its trade-off judged by first-principles UX, and the likely wrong conclusion a first-time user could draw.
   - **Interactive decision bar (`<plugin>/shared/prototype-studio.md`, section 2):** include per-option selection controls, mix-and-match part checkboxes, quick note inputs, and a sticky bottom bar with a one-click **Copy decision** button so the designer can click their choice (or mix) and paste it straight back into the conversation.
   - Walk each candidate's path as a static artifact under first-principles UX and fix its blocking findings before showing it.

   Open the page with the current host's browser tool and confirm every frame renders. Give the user the path and ask, as a `grilling` question, which candidate to take forward; record any mix they ask for.
3. **Grill the selected option.** Continue `grilling` on that option: what the user does at each step, how the system responds, and how empty, error, and edge states work.

Done when the `grilling` frontier is empty and one option is selected. Record the outcome in `ux-flow.md`; do not add a separate confirmation round.

## 3. Write ux-flow.md

Write in the language set in `personal/profile.md`. Include these sections and translate their headings into the output language:

- **Jobs:** the job numbers and one-line job stories this design solves, with their priority, copied from `discovery.md` (or defined in Quick / Critique-First).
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
- **Prototype Review Studio controls (`<plugin>/shared/prototype-studio.md`, section 1):** add a visually distinct scaffolding bar (`data-proto-controls`) outside the product interface with: (1) current step and scenario buttons, (2) data/edge-state presets (`Normal`, `Empty`, `Dense`, `No permission`, `Error` as applicable), (3) a collapsible **JTBD self-check drawer** listing Must/Should jobs, success criteria, and Threats, (4) **Inline Pin Comments** mode that drops numbered pins on the canvas and exports JSON directly compatible with `workbench.py feedback --import` (`source_type: "Prototype pin"`), and (5) a **Hide controls** toggle (`H`) for clean presenting.
- **Use English interface copy** unless `personal/profile.md` says otherwise. Use the product user's language, not internal terminology.

Open the page with the current host's browser tool and click through every step and scenario in `ux-flow.md`; reading code is not a substitute. For each Must job, act as that user: start from the trigger and confirm each success criterion can be reached and the Threat is answered on screen. Confirm that every clickable control responds and no link or action is dead. Fix issues and repeat the affected path. Then review it with first-principles UX: walk the path, apply every principle, and run the separate checks in its Boundaries section. Fix every blocking finding before showing it; keep findings worth discussing for the user.

Done when every step and scenario has been clicked through successfully, every Must job's success criteria can be reached in the prototype, and no blocking finding remains.

## Pause 2

Give the user a path they can open directly. Briefly say which jobs, steps, and scenarios the prototype covers, any Should job left out, and findings worth discussing. Then offer an independent review before deciding what comes next, and let the user pick either, both, or neither:

- **Design review:** `principle-grounded-design-review` judges the interface and flow.
- **Content review:** checks every visible string against the ZoomKit content guidelines. Offer it only when the interface copy is English. It reads a file from the ZoomKit plugin; if that plugin is missing, follow `<plugin>/shared/zoomkit.md`.

With no review chosen, ask whether to revise the prototype, build the high-fidelity version, or generate a critique walkthrough (`walkthrough.html`, following `<plugin>/skills/show-me/SKILL.md`, Critique walkthrough section).

### Review the prototype

Dispatch one background agent per chosen review at the same time (a general Agent). A fresh agent reads the prototype as a newcomer rather than its author. Give each agent its task, filling in the requirement folder, the language set in `personal/profile.md`, and for the content review the absolute path of `reference/content.md` in the installed ZoomKit plugin (see `<plugin>/shared/zoomkit.md`):

> **Design review.** Invoke `principle-grounded-design-review` and review `<folder>/prototype-lofi/index.html`, opened in the host's browser tool. Click through every step and scenario. The fixed status bar and scenario buttons are prototype scaffolding: use them to reach states, and leave them out of the review. Take the page goal, design intent, and product rules from `ux-flow.md` and `discovery.md` in the same folder; judge whether a user in each Must job's situation can reach its success criteria, and whether its Threat is answered; they stand in for the user's answers. Put any decision-changing question they leave open under To verify and finish the review without waiting. Skip the annotated HTML. Return the full review in <language>. Do not edit files.

> **Content review.** Read the ZoomKit content guidelines at `<content.md path>` in full, then review every user-facing string in `<folder>/prototype-lofi/index.html`, opened in the host's browser tool, across every step and scenario so state-dependent text is included. Skip the status bar and scenario buttons. Return a table with columns for location (step and element), current text, issue, rule ID (such as `$rule:sentence-case` or `$term:log-in`), and suggested text. Group it into Fix (must and must-not rules, banned and deprecated terms, branded forms) and Consider (should and should-not rules); leave out Voice guidance, which is direction only. End with a two-line summary. Write explanations in <language>; keep current and suggested text in the interface language. Do not edit files.

Wait for every agent to return. Add the returns verbatim to `review-lofi.md` in the requirement folder as a new round: a `## YYYY-MM-DD · Round N` heading placed above earlier rounds, with one section per review under it. Leave earlier rounds as they are. The file format is in `<plugin>/rules/formats.md`. Then, in the conversation, give the path, summarize the must-resolve findings, the content issues under Fix, and the To verify questions, note which overlap with your findings worth discussing, and ask whether to revise the prototype (and which items) or make a high-fidelity version.

Use `<plugin>/shared/review-feedback.md` to capture the actionable findings as `To confirm` on this requirement, with source type `AI review` and source `review-lofi.md#round-N` for the round just saved. Combine overlapping findings from the same round and check existing feedback before importing. Keep the full review in `review-lofi.md`.

When the user asks for revisions, follow [apply-delta.md](apply-delta.md) when addressing tracked decisions or `FB-NNN` review feedback (so `ux-flow.md`, statuses, and reply drafts stay in sync); otherwise apply the requested edits, click through the affected paths again as in step 4, and return to Pause 2.

## 5. High fidelity, when requested

Check that the ZoomKit plugin is installed, as in `<plugin>/shared/zoomkit.md`. Then invoke `zoomkit:prototype` (Codex: the `prototype` skill from the `zoomkit` plugin) and follow its build loop, with these additions. `ux-flow.md` and the confirmed low-fidelity prototype are the specification: they decide what exists, and ZoomKit decides how it looks.

- **Where it goes.** Scaffold to `prototype-hifi/index.html` in this requirement folder, so its `zoomkit/` runtime and `assets/` folders sit beside it in `prototype-hifi/`.
- **Pick the shell.** Product pages inside the Zoom client use `desktop-app`; anything in a meeting uses `meeting`; a stand-alone dialog, form, or card uses `blank`. Take the platform from `personal/profile.md` or `discovery.md`, and ask the user if neither says. The shells are desktop client surfaces: for a mobile or web design, tell the user and ask whether to use `blank` or stay at low fidelity.
- **Map, don't redesign.** Replace each low-fidelity block with its ZoomKit shell region or element. Keep every step, state, scenario, explanation, and feedback message, so every job the low-fidelity prototype solved stays solved. Keep the copy, except strings that break a must or must-not rule in ZoomKit's content guidelines; fix those and list each change. Keep state in memory.
- **Keep the Prototype Review Studio controls:** rebuild the studio bar (`<plugin>/shared/prototype-studio.md`, section 1 — step/scenario switcher, data/edge-state presets, JTBD self-check drawer, inline pin comments exporting `source: "prototype-hifi/index.html#pin-N"`, and hide toggle) in one container outside the product interface with `data-proto-controls` and `zk-allow-custom="prototype controls: scaffolding, not product UI"` so `check.mjs` does not flag it as a rebuilt banner.
- **Change flow or content only to fix a blocking finding** that appears once real elements are in place, and tell the user what changed and why.

Verify in three passes: click through every step and scenario in a browser and check the console for errors; run ZoomKit's `check.mjs` until it prints `clean` and look at both screenshots; then review with first-principles UX as in step 4.

Done when every step and scenario works, `check.mjs` is clean, and no blocking finding remains. Give the user the page and screenshots as clickable links, the `custom parts` gaps `check.mjs` reported (except the prototype controls), and findings worth discussing. Offer next steps when helpful: generate a critique walkthrough (`walkthrough.html`, `<plugin>/skills/show-me/SKILL.md`), export an engineering handoff spec or run a Figma Drift Check ([handoff.md](handoff.md)), bundle a self-contained HTML share file for Figma preview (below), or — if a reusable UI pattern was confirmed on this product — offer to record it in `product-packs/<slug>/ux-patterns.md` (`<plugin>/rules/formats.md`, only after the designer confirms the wording).

### Share via Figma HTML upload (optional)

When the designer wants to share the prototype for team preview and comments in Figma (no extra hosting needed):

1. Bundle `prototype-hifi/index.html` (or any multi-file prototype directory) into one zero-external-dependency HTML file:
   ```bash
   python3 "<plugin>/scripts/bundle-html.py" --root . --input "<folder>/prototype-hifi/index.html"
   ```
   Pass `--strip-controls` if the designer wants to hide the Prototype Review Studio controls bar for a clean stakeholder preview. Report any `missing` or `external` URL warnings returned by the script.
2. Give the designer the clickable path to `<folder>/prototype-hifi-share.html` and regenerate the dashboard (`build-dashboard.py`) so **Shareable HTML** appears in Design assets.
3. Tell the designer they can upload `prototype-hifi-share.html` directly to Figma for team preview and comments, then paste the Figma link back here so you can attach it (`workbench.py link`), sync Figma comments (`<plugin>/shared/figma.md`), and run Apply Delta ([apply-delta.md](apply-delta.md)) to fold team feedback straight back into the prototype.
