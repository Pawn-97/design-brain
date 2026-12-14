---
name: design-brain
description: Start or continue a product design requirement — whether a full new feature, a quick localized tweak, an existing Figma/screenshot/PRD to diagnose and iterate on, or applying pending decisions and review feedback into an existing prototype — from clarifying the problem to a clickable prototype. Use when the user brings a feature, flow, screen, Figma link, screenshot, or PRD to design, critique and iterate, apply pending changes (Apply changes, formerly Apply Delta), or continue. Not for editing Design Brain skills, scripts, tests, or packaging.
---

# Design Brain

Guide the designer from a raw requirement to a clickable prototype. The designer states the need and makes decisions; you carry the work forward.

If no session-start note appeared, run `python3 "<plugin>/scripts/workspace.py" check --root .` first.

Before starting, read `personal/profile.md`. Its products, platform, language, design-option preferences, and habits override this skill's defaults.

## Requirement folder

Use one folder per requirement. With a known quarter, use `workspaces/<product line>/<quarter>/<requirement>/`. Without a quarter, use `workspaces/<product line>/<requirement>/`. Reuse an existing folder under `workspaces/` when one fits. Use the roadmap quarter when the requirement is in `records/roadmap-snapshot.md`; otherwise ask the designer which quarter it ships in, and use the current quarter if they don't know. Leave the quarter out only when the designer says the requirement has none. Product facts come from the product maps (`product-packs/<slug>/index.md`) listed in `personal/profile.md`. Keep only files a person would open:

| File | Produced during |
| --- | --- |
| `discovery.md` | Discovery |
| `requirement-map.html` | Discovery, visual summary (`show-me`) |
| `wireframes.html` | Design, comparing options |
| `ux-flow.md` | Design |
| `prototype-lofi/index.html` | Design, low fidelity |
| `review-lofi.md` | Optional reviews at Pause 2, one round per review, newest first |
| `prototype-hifi/` | Optional high fidelity |
| `prototype-hifi-share.html` | Optional self-contained single-file HTML bundle for Figma upload (`bundle-html.py`) |
| `walkthrough.html` | Optional critique walkthrough deck (`show-me`) |
| `handoff-spec.md` | Optional engineering handoff spec (`handoff.md`) |
| `questionnaire-<topic>.md` | Optional `to-questionnaire` |

Existing files show progress; do not create separate state files. The dashboard lists these files on the requirement automatically.

When the designer shares a link to this requirement's Figma file, PRD, Jira ticket, or spec doc, record it with `python3 "<plugin>/scripts/workbench.py" link --root . --requirement <ID from status.md> --url "<link>" --title "<document title>"`. The command takes the kind from the domain; add `--kind PRD` or `--kind Doc` when the domain doesn't show it. Add `--stage lofi|hifi|flow|direction|research|review` when the link clearly belongs to one design stage (a Figma file of the lo-fi prototype → `lofi`); leave it out for source material (PRD, Jira, spec), which files it under Input. Besides `workbench.py scope` and `workbench.py capability` (Capabilities and scope below), this is the only change design-brain makes to `status.md` after creating it.

## Route

- **Map only:** to draw, redraw, translate to the current document language or upgrade an existing requirement map, locate the existing requirement and follow the Requirement map section of `<plugin>/skills/show-me/SKILL.md` directly. Skip intake, new discussions, track selection and design changes. Opening a map alone does not regenerate it.
- **Keep Discovery and its map together:** whenever you write or revise `discovery.md`, including agreed discussion updates and Apply changes, run [Discovery step 5](discovery.md#5-draw-the-requirement-map) once after the final edit and before the next handoff or snapshot. Respect requests to edit only specific files and the explicit restore scope in Versions. If the map is excluded, leave it alone and flag any mismatch.

- **Before creating a folder:** search `workspaces/` for an existing folder whose `status.md` title matches this requirement. Chief of Staff creates such folders with only `status.md` inside. If one exists, work in it instead of creating a second folder, and read its `status.md` first for background (owner, roadmap link, current situation).
- **Create the folder** with `python3 "<plugin>/scripts/workbench.py" new --root . --name "<requirement name>" --product "<product line>"`. Use the exact roadmap title when available. Add `--quarter <YYYY-QN>` with the quarter from the snapshot or the designer (see Requirement folder; `--quarter ""` only when they say it has none) and `--slug <short-name>` for a specific folder name. The command creates `status.md` (Column `In progress`) so the card appears on the dashboard. To add status to an older folder, pass its product line and folder name as `--slug`, and its quarter or `--quarter ""` if it sits directly under the product line. Use the command for every new `status.md`. If the command says a card already exists, use its folder. If it fails for another reason, tell the designer why and continue the design work.
- **Record shared links right away:** whenever the designer includes a Figma, PRD, Jira, or spec link, attach it to the requirement with `workbench.py link` (see Requirement folder) before starting the track.
- **Choose the track for a new requirement (or one with no design files yet):** pick the lightest track that fits the request, state the track in one sentence, and let the designer switch tracks at any time ("full discovery", "quick prototype", or "review this first"):
  - **Quick ([quick.md](quick.md)):** a small, well-bounded change on one surface (a toggle, modal, copy/state tweak, or localized interaction) where the direction is already clear. One short clarification round + optional Current UI baseline → concise `ux-flow.md` → clickable `prototype-lofi/index.html` (skips `discovery.md` and `wireframes.html`).
  - **Critique-First ([critique-first.md](critique-first.md)):** the designer brings an existing Figma link, screenshot(s), prototype, or draft PRD/spec to evaluate and iterate on. Inspects the artifact first, runs a fast fact/discussion/edge-state diagnosis, confirms which gaps to fix, and goes straight to `ux-flow.md` and revised prototype (or `wireframes.html` if the core flow needs rethinking).
  - **Standard ([discovery.md](discovery.md)):** a new feature, cross-screen flow, or ambiguous problem where framing the jobs and comparing directions matters. Runs full JTBD Discovery → `wireframes.html` → `ux-flow.md` → `prototype-lofi/index.html` → optional review and Hi-fi.
  - **User explicitly asks to go straight to Design:** create or reuse the folder and read [design.md](design.md), skipping Discovery.
- **Continue a requirement:** first run `python3 "<plugin>/scripts/workbench.py" pending-changes --root . --requirement <ID>` to check for open decisions (`Not in design yet` / `Unconfirmed`) and unresolved review feedback (`New` / `To discuss`).
  - If the user asked to apply pending decisions/feedback ("apply changes", "apply delta", "sync changes into the prototype", "address review comments") — or if `pending-changes` returns pending items and the user wants to apply them now — follow [apply-changes.md](apply-changes.md).
  - If the user brings new information that changes the design (a PM suggestion, an engineering limit, feedback), judge where to re-enter as in [design.md](design.md) → Revisions before editing.
  - If the user asked to go back to an earlier version or to see what changed between versions, follow Versions below.
  - If the user asked for a critique walkthrough (`walkthrough.html`), follow `<plugin>/skills/show-me/SKILL.md` (Critique walkthrough section).
  - If the user asked to export an engineering handoff spec (`handoff-spec.md`) or run a Figma Drift Check before handoff, follow [handoff.md](handoff.md).
  - After the command has created `status.md`, do not edit `status.md` except through `workbench.py link`, `workbench.py scope`, and `workbench.py capability`, and edit `decisions.md` only through `workbench.py pending-changes` / `workbench.py feedback` or to record settled constraints from Discovery or Critique-First (after user confirmation, or after a new-discussion check below); Chief of Staff (the `morning-brief`, `meeting-followup`, and dashboard parts of this plugin) maintains both and notices the design change on its next check.
  - **Pending new input:** if the requirement has `New input: NI-…` lines under Updates in `status.md` without a matching `Handled:`, list them in one sentence and offer to handle them now. Handling one is a revision ([design.md](design.md) → Revisions); ignoring one is `workbench.py handle-input --root . --requirement <ID> --input NI-003 --outcome ignored`, only when the designer says so.
  - **New discussions:** first run `python3 "<plugin>/scripts/workbench.py" scope list --root . --requirement <ID>` (capabilities and scope; it also records this conversation's requirement). If `discovery.md` exists, the Zoom assets capability is On, and the Zoom tools are available, ask once: "Check Zoom for new discussions since <date>?" (`Checked through` in `research.md`, else the `Internal discussion checked through` line in `discovery.md`, else the file's modified date). If yes, run line B of [discovery.md](discovery.md) step 2 from that date with the scope, then record it in `research.md` and update the scope as in that step, including its feedback intake. Show what is new in the conversation, grouped as in `discovery.md`. With the designer's agreement, add it to the Internal discussion section, update the checked-through date, and ask before writing new settled constraints to `decisions.md` as in Pause 1. If a new point changes something already designed, say which file it affects. If nothing is new, say so in one sentence.
  - Then inspect the files from latest to earliest, tell the user in one or two sentences where the work stopped, and continue:
    - `prototype-lofi/index.html` exists: ask whether to review it, revise it, or build the high-fidelity version. A review follows Pause 2 in [design.md](design.md).
    - `ux-flow.md` exists, but the low-fidelity prototype does not: the low-fidelity part of [design.md](design.md) (step 4).
    - `discovery.md` exists, but `ux-flow.md` does not: [design.md](design.md). If `wireframes.html` exists and the conversation does not show which candidate was selected, ask, then continue grilling the selected option.
    - None of the above exists yet: choose the track above (`Quick`, `Critique-First`, or `Standard`).

## Pauses

Pause for user confirmation at most twice:

1. **Standard:** after writing `discovery.md` and attempting its map ([Discovery](discovery.md) → Pause 1). **Critique-First:** after presenting the gap & edge-state diagnosis. **Quick:** no Pause 1 (only one brief clarification round if needed, then straight to the prototype).
2. After clicking through the low-fidelity prototype yourself.

At each pause, say what you produced and what comes next. Continue directly between pauses.

Between pauses, ask the user only when the answer would change the result; otherwise record the assumption under the file's unconfirmed or open-questions section and keep going.

If a previously confirmed file changes, explain the change in the conversation, whether it affects later files, and whether renewed confirmation is needed.

## Versions

Version history keeps every state of the requirement folder so earlier designs can be read or brought back (`<plugin>/rules/formats.md`, Version history). It runs in the background; never mention version numbers unless the designer asks about versions. Without git it is off: say so once if the designer asks to go back, and carry on.

- **Autosave.** In Claude the prompt hook saves changed requirement folders when each message arrives. Codex has no such hook: before you edit files in a requirement folder, run `python3 "<plugin>/scripts/workbench.py" history autosave --root .` (harmless in Claude too).
- **Formal version** at these moments, after the files are written: Pause 1 (`--stage research`, or `flow` for Critique-First), Pause 2 (`--stage lofi`), high fidelity done (`--stage hifi --trigger "milestone hifi"`), and the end of [apply-changes.md](apply-changes.md):

      python3 "<plugin>/scripts/workbench.py" history snapshot --root . --requirement <ID> --stage <research|direction|flow|lofi|review|hifi> --trigger "<milestone pause-1|milestone pause-2|milestone hifi|feedback FB-003|decision YYYY-MM-DD|new-input NI-003|designer>" --summary "<one line: what changed and why>" [--affects <files changed>] [--reentered <stage>]

  It prints the version (`v3`) or `no changes`. It does not replace the prototype labels (`Lo-fi v2`, `Hi-fi v2`) used in Apply changes; both stay. If it fails, tell the designer why in one sentence and continue. A requirement without `- ID:` in `status.md` has no history; run `workbench.py backfill-requirement-ids` first.
- **Going back to an earlier version** ("go back to v2", "回到 v2"): run `history list --requirement <ID>` to find it, then `history diff --requirement <ID> --from v2 --to current` and show the designer, in plain words, which files differ and how. Restore nothing until they confirm which files to bring back. Then write each confirmed file from `history show --requirement <ID> --version v2 --path <file in the folder>`, record a dated decision in `decisions.md` saying why (from the designer's words), click through any restored prototype as in [design.md](design.md) step 4, and save a formal version with `--trigger "revert v2"`. If the restored files no longer match later stages (for example an old `discovery.md` with the current prototype), judge where to re-enter as in [design.md](design.md) → Revisions. Records (`status.md`, `decisions.md`, `review-feedback.md`) are never rolled back.

## Capabilities and scope

A requirement's capabilities (`Zoom assets`, `Online data`, `Continuous tracking`, `Requirement board`) default to On, except Continuous tracking, which defaults to Off; the designer turns one off for all requirements in `personal/profile.md` or for one requirement, by asking you: `workbench.py capability --root . --scope workspace|requirement [--requirement <ID>] --name "<capability>" --value On|Off`. Continuous tracking makes the morning brief (or `/track`) search this requirement's confirmed scope and keywords for new discussions and record them as New input; turn it on when the designer asks to keep an eye on a requirement. Requirement board makes the morning brief record a change to the requirement's board row as New input (the board is read either way). When Zoom assets is Off, never search Zoom for that requirement by any route; when Online data is Off, never run a data tool for it (`<plugin>/shared/online-data.md`). In Claude a hook blocks those tools in a conversation that has run `scope list` for the requirement; when you move on to other work in the same conversation (a morning brief, another requirement), run `workbench.py active --root . --clear` or `scope list` for the other requirement. The scope (`## Scope` in `status.md`, people, channels, meetings, docs, keywords) only changes through `workbench.py scope`; how research ran goes to `research.md` (`<plugin>/shared/research.md`).

## Product facts and Current UI baseline

Attach a Zoom Technical Library source link to each product fact (`<plugin>/shared/technical-library.md`). Put facts you cannot verify under the unconfirmed section. Keep sourced facts and assumptions visibly distinct; general knowledge is not a substitute for a source. What colleagues said in Zoom meetings, chats, or docs is internal discussion, not a product fact (`<plugin>/shared/zoom-discussions.md`): product behavior seen only there stays unconfirmed until a Technical Library page supports it.

Screenshots and Figma frames of the current product provide a **Current UI baseline** (existing layout, entry points, controls, and visible labels) so wireframes and prototypes fit the real Zoom surface. They do not verify backend behavior, permissions, or product limits — check those in the Technical Library.
