---
name: design-brain
description: Start or continue a product design requirement, explore or link drafts, critique a Figma file, screenshot or PRD, revise a screen, build a prototype, apply tracked feedback or decisions (Apply changes, formerly Apply Delta), or prepare engineering handoff. Use for full features and small changes. Not for editing Design Brain skills, scripts, tests, or packaging.
---

# Design Brain

Guide the designer from a raw requirement to a clickable prototype. The designer states the need and makes decisions; you carry the work forward.

If no session-start note appeared, run `python3 "<plugin>/scripts/workspace.py" check --root .` first.

Before starting, read `personal/profile.md`. Its products, platform, language, design-option preferences, and habits override this skill's defaults.

## Decide how to resolve uncertainty

Reuse prior answers, sources, choices and remaining questions when switching methods. Look up facts within scope. Try a reversible sketch first when seeing or using it will answer the question. Return to research when the trial reveals a gap. Keep open permissions, risks and provisional assumptions visible. Never promote them or unaccepted advice to decisions. For consequential choices about users, scope, permissions, outcomes or direction, explain alternatives, effects and a recommendation. Ask only what remains undecided before committing that part. Continue independent work.

On an explicit request for deep questioning, invoke the full `grilling` skill and follow its dependencies. Ordinary conversation needs no interview format or exhaustive decision tree. Use the applicable First-principles UX checks in either mode.

**Review requests** take precedence over new design intake. For a requirement prototype, follow [Design → Review](design.md#review-the-prototype) with only the selected reviews. For standalone strings, screenshots, Figma frames or prototypes, return the requested review in chat without creating records. Use [Prism content review](../prism-content-design/SKILL.md) for wording and terminology, [design review](../principle-grounded-design-review/SKILL.md) for a formal UX assessment, or both when requested. Keep their conclusions separate.

**Focused critique** of a control or interaction goes straight to [focused feedback](critique-first.md#focused-feedback), before writes or intake. Answer a focused wording question with Prism on that string alone.

## Compare three options first

Give the designer something to explore before anything is settled. For every new design, on any track and at any size, show three options and wait for their choice. A new design is a new surface, flow or feature, or an addition to an existing one whose way of working is still open. When unsure whether it is new, compare.

- **A control named in the request is a suggestion.** "Add a dialog for…" or a PRD sketch shows what someone pictured. Make it one of the three and offer two other ways. It is settled only when the designer says so ("it has to be a dialog", "已经定了", "就用弹窗") or an active decision does.
- **Skip the comparison only when** the designer says to build directly ("just build it", "直接做"), has chosen the direction, names one specific idea to try, or asks for a local edit, a fix or tracked changes. A small request, a tight deadline, a familiar pattern or your own clear favorite is not a reason.
- **Show fewer than three only when** a confirmed constraint rules the others out. Before drawing, name the constraint and what it ruled out.
- **Keep small ones light.** For a small need, draw only the affected area in its surroundings. Say in one sentence that you are comparing first and that "just build it" skips this.
- **Count.** A number the designer asks for or wrote in their profile wins. The line "Offer 2–3 structurally different options when the design space is open; offer one with an explanation when it is narrow." (or a translation of it) is old starter text, not their preference. Ignore it.

## Discovery only

When the designer explicitly requests only `discovery.md`, follow [Discovery](discovery.md) through step 4, including for an existing design. Use the requested path or the matching requirement folder. For a new requirement, use the usual folder location without creating a status record. Keep the source access checks and exclusions below. Use workspace context for a new requirement without a record. If existing requirement permissions cannot be verified, skip restricted sources.

This file scope takes precedence over normal intake, recording and follow-up writes throughout the workflow. Write only `discovery.md`. Use existing materials and read-only research, report coverage gaps in the response and leave other files alone, including profiles, product packs, links, research logs, feedback, decisions, maps and dashboards. Skip snapshots. Link the document, flag any older map that may now differ, and stop. Confirmation alone does not expand the requested scope.

## Explicit exploration

When the designer asks to explore a design (“探索一下”, “先试一下”, “先别建需求”, “just explore”), retrieve or continue an earlier trial, or manage an exploration, follow [explore.md](explore.md) before folder creation, link intake or versions. Save trials automatically in Explorations and stop there unless explicitly asked to link or create a requirement. Explicit formal delivery follows the normal route.

## Requirement folder

Reuse the matching requirement wherever it lives. For a new folder use `workspaces/<product line>/<quarter>/<requirement>/` with a confirmed quarter or a unique roadmap match that supplies it. Otherwise use `workspaces/<product line>/<requirement>/` immediately. Never ask for a quarter just to start or infer one from today's date. Keep unknown delivery dates unset.

When the designer later supplies or corrects a quarter, update the existing card with `python3 "<plugin>/scripts/workbench.py" set-quarter --root . --requirement <ID> --quarter YYYY-QN`. Do not recreate the card, move its folder or invent a month. Respect read-only requests. Resolve ambiguous matches or conflicting dates before changing a record.

Use the product maps (`product-packs/<slug>/index.md`) listed in `personal/profile.md` to find Technical Library pages. Keep only files a person would open:

| File | Produced during |
| --- | --- |
| `exploration-<slug>.html` | Optional exploration snapshot, reference only |
| `discovery.md` | Discovery |
| `requirement-map.html` | Discovery, optional map of roles, branches or states (`show-me`) |
| `show-me-<topic>.html` | Discovery, optional annotated page (`show-me`) |
| `wireframes.html` | Design, comparing options |
| `ux-flow.md` | Design |
| `prototype-lofi/index.html` | Design, low fidelity |
| `review-lofi.md` | Optional Lo-fi or Hi-fi reviews, one round per request, newest first |
| `prototype-hifi/` | Optional high fidelity |
| `prototype-hifi-share.html` | Optional self-contained single-file HTML bundle for Figma upload (`bundle-html.py`) |
| `walkthrough.html` | Optional critique walkthrough deck (`show-me`) |
| `handoff-spec.md` | Optional engineering handoff spec (`handoff.md`) |
| `questionnaire-<topic>.md` | Optional `to-questionnaire` |

Existing files show progress; do not create separate state files. The dashboard lists these files on the requirement automatically.

When the designer shares a link to this requirement's Figma file, PRD, Jira ticket, or spec doc, record it when writes are in scope with `python3 "<plugin>/scripts/workbench.py" link --root . --requirement <ID from status.md> --url "<link>" --title "<document title>"`. The command takes the kind from the domain; add `--kind PRD` or `--kind Doc` when the domain doesn't show it. Add `--stage lofi|hifi|flow|direction|research|review` when the link clearly belongs to one design stage (a Figma file of the lo-fi prototype → `lofi`); leave it out for source material (PRD, Jira, spec), which files it under Input.

## Route

- **Map only:** to draw, redraw, translate to the current document language or upgrade an existing requirement map, locate the existing requirement and follow the Requirement map section of `<plugin>/skills/show-me/SKILL.md` directly. Skip intake, new discussions, track selection and design changes. Opening a map alone does not regenerate it.
- **Discovery with a visual when useful:** outside Discovery-only requests, when writing or revising `discovery.md`, including agreed updates and Apply changes, use [Discovery writing guidance](discovery.md#4-write-discoverymd). Follow [Discovery step 5](discovery.md#5-choose-a-visual) once after the final edit and before the next handoff or snapshot. Respect requests to edit only specific files and the explicit restore scope in Versions. If an existing map is excluded, leave it alone and flag any mismatch.

### Continue a requirement

Use the request, conversation and records to identify the requirement, task and target. If several match, ask only what distinguishes them before acting. Follow [Source access](#source-access) when opening or switching. Respect file limits and read-only requests throughout, including link capture, versions and dashboard writes.

- To apply or preview tracked feedback or decisions (“apply changes”, “apply delta”), go directly to [apply-changes.md](apply-changes.md). A preview is read-only.
- Otherwise check current decisions and open feedback with `python3 "<plugin>/scripts/workbench.py" pending-changes --root . --requirement <ID>`. Reuse the result. Surface only relevant conflicts or gaps. Leave unselected items alone.
- Before continuing a prototype or preparing delivery, run `python3 "<plugin>/scripts/asset_health.py" --root . --requirement <ID>`. Compare relevant sources, actual pages and checks. Keep applicable approvals, quality checks and [Versions](#versions). Reuse current checks across steps.

**Follow the requested outcome.** Reuse settled choices and enter the relevant step directly. Skip the resume menu and unrelated intake.

- **Revise** a single screen via [Quick](quick.md) when the direction is clear. For broader changes use [Design → Revisions](design.md#revisions-where-to-re-enter). Check behavior before changing copy that promises an outcome.
- **Review** the specified prototype via [Design → Review](design.md#review-the-prototype). For a critique walkthrough follow the Critique walkthrough section of `<plugin>/skills/show-me/SKILL.md`.
- **Build Hi-fi** from the agreed design via [Design step 5](design.md#5-high-fidelity-when-requested). Identify any missing input or outstanding approval there.
- **Prepare delivery**, export a spec or check Figma drift via [handoff.md](handoff.md). Keep a readiness check read-only.
- **Compare or restore versions** via [Versions](#versions).
- **Compare related designs, assess a rule change or review post-launch evidence** via [related decisions](../../shared/decision-evidence.md). Start read-only. Retain opposing observations and any changed conditions.
- **Check recent discussions** on request via the one-time lookup below. When resuming [Discovery](discovery.md) with Zoom available and allowed, offer once to check since the last successful search unless already requested. Show changes and affected files. Ask before changing Discovery or recording newly settled constraints as in Pause 1.

**For “continue” without a specific task**, briefly identify where work stopped. Resume a clear agreed next step. Otherwise recommend one from the evidence and ask only about consequential choices. A file's presence alone does not authorize a review, edits or a new stage. When continuing [Design](design.md), reuse a recorded choice in step 2, resolve any open selection before developing it, or build Lo-fi from an agreed flow in step 4. For a card with no design work yet, use the tracks below.

Maintain `status.md` only through `workbench.py link`, `set-quarter` and `capability`. Update `decisions.md` only through `workbench.py pending-changes` / `workbench.py feedback` or to record confirmed Discovery or Critique-First constraints.

### Start a requirement

- **Find first.** Check existing IDs, roadmap references and titles across quarter and product folders, including cards with only `status.md`. Read the matching card. Ask only if its identity is unclear.
- **Create a missing card** with `python3 "<plugin>/scripts/workbench.py" new --root . --name "<requirement name>" --product "<product line>"`. Use the exact roadmap title when available. Pass `--quarter YYYY-QN` for an explicit quarter, omit it for automatic lookup or use `--quarter ""` for no quarter. To register an existing folder without `status.md`, pass its exact product, `--slug` and existing quarter level (empty for a direct child), then record any later quarter separately. Never hand-write a card. Reuse an existing match on duplicate errors. Report other failures and continue independent work.
- **Reuse relevant evidence.** When a prior choice could affect this work, check [related decisions](../../shared/decision-evidence.md) by topic or shared rule. Show the useful comparison and open conflicts early. Do not copy a past solution by default.
- **Record shared links right away:** follow Requirement folder above when writes are in scope.
- **Choose the track for new design work:** pick the lightest track that fits the request, state the track in one sentence, and let the designer switch tracks at any time ("full discovery", "quick prototype", or "review this first"):
  - **Quick ([quick.md](quick.md)):** one focused surface. Reuse what is known, ask only about consequential gaps and verify the result. Skip Discovery. A new design still [compares three options](#compare-three-options-first).
  - **Critique-First ([critique-first.md](critique-first.md)):** the designer brings an existing Figma link, screenshot(s), prototype, or draft PRD/spec to evaluate and iterate on. Inspects the artifact first, runs a fast fact/discussion/edge-state diagnosis, confirms which gaps to fix, and goes straight to `ux-flow.md` and revised prototype (or `wireframes.html` if the core flow needs rethinking).
  - **Standard ([discovery.md](discovery.md)):** a new feature, cross-screen flow, or ambiguous problem where understanding the problem and comparing directions matters. Use the designer's chosen approach or select one that fits the question. Combine research, exploration, comparison, flow, prototypes and review as needed. Preserve applicable approvals and verification.
  - **User explicitly asks to go straight to Design:** create or reuse the folder and read [design.md](design.md), skipping Discovery.

## Pauses

Pause for the designer at these points:

1. **Pause 1.** **Standard:** after writing `discovery.md` and any useful visual ([Discovery](discovery.md) → Pause 1). **Critique-First:** after presenting the gap & edge-state diagnosis. **Quick:** no Pause 1.
2. **Direction choice.** After showing alternatives, wait for the designer to pick or mix. Skip this only as [Compare three options first](#compare-three-options-first) allows.
3. **Pause 2.** After building or revising Lo-fi and clicking through it yourself.

At each pause, say what you produced and what comes next. Continue directly between pauses.

Between pauses, ask the user only when the answer would change the result; otherwise mark the assumption as unconfirmed where it affects the work and keep going.

If a previously confirmed file changes, explain the change in the conversation, whether it affects later files, and whether renewed confirmation is needed.

## Versions

Version history keeps earlier states of the requirement folder (`<plugin>/rules/formats.md`, Version history). Keep history numbers in the background unless requested. In Apply changes, show the prototype label returned by the tool. Without Git, history is off. Prototype labels still use local records.

- **Autosave.** In Claude the prompt hook saves changed requirement folders when each message arrives. Codex has no such hook: before you edit files in a requirement folder, run `python3 "<plugin>/scripts/workbench.py" history autosave --root .` (harmless in Claude too).
- **Formal version** at these moments, after the files are written: Pause 1 (`--stage research`, or `flow` for Critique-First), Pause 2 (`--stage lofi`), high fidelity done (`--stage hifi --trigger "milestone hifi"`), and the end of [apply-changes.md](apply-changes.md):

      python3 "<plugin>/scripts/workbench.py" history snapshot --root . --requirement <ID> --stage <research|direction|flow|lofi|review|hifi> --trigger "<milestone pause-1|milestone pause-2|milestone hifi|feedback FB-003|decision YYYY-MM-DD|designer>" --summary "<one line: what changed and why>" [--affects <files changed>] [--reentered <stage>]

  For Apply changes, add `--prototype-label "<returned version>"` when a label was recorded. The snapshot returns its separate history version (`v3`) or `no changes`. If it fails, tell the designer why in one sentence and continue. A requirement without `- ID:` in `status.md` has no history; run `workbench.py backfill-requirement-ids` first.
- **Going back to an earlier version** ("go back to v2", "回到 v2"): run `history list --requirement <ID>` to find it, then `history diff --requirement <ID> --from v2 --to current` and show the designer, in plain words, which files differ and how. Restore nothing until they confirm which files to bring back. Then write each confirmed file from `history show --requirement <ID> --version v2 --path <file in the folder>`, record a dated decision in `decisions.md` saying why (from the designer's words), click through any restored prototype as in [design.md](design.md) step 4, and save a formal version with `--trigger "revert v2"`. If the restored files no longer match later stages (for example an old `discovery.md` with the current prototype), judge where to re-enter as in [design.md](design.md) → Revisions. Records (`status.md`, `decisions.md`, `review-feedback.md`) are never rolled back.

## Source access

Run `python3 "<plugin>/scripts/workbench.py" context --root . --requirement <ID>` when opening or switching requirements, before any external research. Reuse its result for this task. It links the conversation in Claude. Leave with `workbench.py active --root . --clear` when switching to unrelated work. For workspace-only work read `context` without a requirement.

For any research, follow [Research by question](../../shared/research.md). Respect both Zoom assets and Online data permissions, excluded references and any narrower instruction, including in delegated tasks. If context fails, skip those sources. Report permission, tool availability, actual coverage and gaps separately. Claude additionally blocks restricted tools. Codex follows these instructions. For explicit persistent permission changes only, use `workbench.py capability --root . --scope workspace|requirement [--requirement <ID>] --name "Zoom assets|Online data" --value On|Off`. A one-time restriction does not change saved access.

**One-time lookup.** For "check new discussions", "track <requirement>" or 查一下最近的讨论, use [internal discussions](../../shared/zoom-discussions.md) once with the allowed references, requested window or last successful check. When writes are in scope, log coverage and capture unsettled meeting and chat review points as `New` via [review feedback](../../shared/review-feedback.md). Report evidence, dates, coverage gaps and design impact. Reuse existing decisions, feedback and items by source. Preserve conflicting evidence for a designer decision. Never enable polling or mark older inputs handled. On upgrade use `workbench.py upgrade-report --root .` to identify old tracked requirements, exclusions, disabled sources and outstanding read-only inputs. Explain the loss of special alerts and how to request a lookup.

## Product facts and Current UI baseline

Attach a Zoom Technical Library source link to each product fact (`<plugin>/shared/technical-library.md`). Mark unsupported product claims `Unconfirmed` wherever they appear. Keep sourced facts and assumptions visibly distinct; general knowledge is not a substitute for a source. What colleagues said in Zoom meetings, chats, or docs is internal discussion, not a product fact (`<plugin>/shared/zoom-discussions.md`): product behavior seen only there stays unconfirmed until a Technical Library page supports it.

Screenshots and Figma frames of the current product provide a **Current UI baseline** (existing layout, entry points, controls, and visible labels) so wireframes and prototypes fit the real Zoom surface. They do not verify backend behavior, permissions, or product limits — check those in the Technical Library.
