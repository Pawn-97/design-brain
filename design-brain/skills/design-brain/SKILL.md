---
name: design-brain
description: Start or continue a product design requirement, from clarifying the problem to a clickable prototype. Use when the user brings a feature, flow, or screen to design, or asks to continue one. Not for editing Design Brain skills, scripts, tests, or packaging.
---

# Design Brain

Guide the designer from a raw requirement to a clickable prototype. The designer states the need and makes decisions; you carry the work forward.

`<plugin>` is this plugin's root: two levels above this skill's base directory (also printed in the session-start note). If this session has no Design Brain session-start note (for example, an AI tool without hooks), first run `python3 "<plugin>/scripts/workspace.py" check --root .` and follow what it prints. Other paths are relative to the designer's workspace folder; if it has no `personal/profile.md`, run the `onboarding` skill first and then come back.

Before starting, read `personal/profile.md`. Its products, platform, language, design-option preferences, and habits override this skill's defaults.

## Requirement folder

Use one folder per requirement. With a known quarter, use `workspaces/<product line>/<quarter>/<requirement>/`. Without a quarter, use `workspaces/<product line>/<requirement>/`. Reuse an existing folder under `workspaces/` when one fits. Use the roadmap quarter when the requirement is in `records/roadmap-snapshot.md`; otherwise ask the designer which quarter it ships in, and use the current quarter if they don't know. Leave the quarter out only when the designer says the requirement has none. Product facts come from the product maps (`product-packs/<slug>/index.md`) listed in `personal/profile.md`. Keep only files a person would open:

| File | Produced during |
| --- | --- |
| `discovery.md` | Discovery |
| `wireframes.html` | Design, comparing options |
| `ux-flow.md` | Design |
| `prototype-lofi/index.html` | Design, low fidelity |
| `review-lofi.md` | Optional reviews at Pause 2, one round per review, newest first |
| `prototype-hifi/` | Optional high fidelity |
| `questionnaire-<topic>.md` | Optional `to-questionnaire` |

Existing files show progress; do not create separate state files. The dashboard lists these files on the requirement automatically.

When the designer shares a link to this requirement's Figma file, PRD, Jira ticket, or spec doc, record it with `python3 "<plugin>/scripts/workbench.py" link --root . --requirement <ID from status.md> --url "<link>" --title "<document title>"`. The command takes the kind from the domain; add `--kind PRD` or `--kind Doc` when the domain doesn't show it. This is the one change design-brain makes to `status.md` after creating it.

## Route

- **Before creating a folder:** search `workspaces/` for an existing folder whose `status.md` title matches this requirement. Chief of Staff creates such folders with only `status.md` inside. If one exists, work in it instead of creating a second folder, and read its `status.md` first for background (owner, roadmap link, current situation).
- **Create the folder** with `python3 "<plugin>/scripts/workbench.py" new --root . --name "<requirement name>" --product "<product line>"`. Use the exact roadmap title when available. Add `--quarter <YYYY-QN>` with the quarter from the snapshot or the designer (see Requirement folder; `--quarter ""` only when they say it has none) and `--slug <short-name>` for a specific folder name. The command creates `status.md` (Column `In progress`) so the card appears on the dashboard. To add status to an older folder, pass its product line and folder name as `--slug`, and its quarter or `--quarter ""` if it sits directly under the product line. Use the command for every new `status.md`. If the command says a card already exists, use its folder. If it fails for another reason, tell the designer why and continue the design work.
- **New requirement:** create the folder (or use the existing one above) and read [discovery.md](discovery.md).
- **User asks to go straight to Design:** create the folder (or use the existing one above) and read [design.md](design.md), skipping Discovery.
- **Continue a requirement:** if the folder has `decisions.md`, read it first. List the decisions whose status is `Not in design yet` or `Unconfirmed`, and ask the user whether to apply them to the design now; apply the ones they confirm in the files they affect. After the command has created `status.md`, do not edit `status.md` except through `workbench.py link`, and edit `decisions.md` only to record settled constraints from Discovery (after Pause 1, or after a new-discussion check below); Chief of Staff (the `morning-brief`, `meeting-followup`, and dashboard parts of this plugin) maintains both and notices the design change on its next check.
  - **New discussions:** if `discovery.md` exists and the Zoom tools are available, ask once: "Check Zoom for new discussions since <date>?" (the date in its `Internal discussion checked through` line, or the file's modified date if there is none). If yes, run line B of [discovery.md](discovery.md) step 2 from that date, including its feedback intake. Show what is new in the conversation, grouped as in `discovery.md`. With the designer's agreement, add it to the Internal discussion section, update the checked-through date, and ask before writing new settled constraints to `decisions.md` as in Pause 1. If a new point changes something already designed, say which file it affects. If nothing is new, say so in one sentence.
  - Then inspect the files, tell the user in one or two sentences where the work stopped, and continue:
    - No `discovery.md`: Discovery.
    - `discovery.md` exists, but `ux-flow.md` does not: Design. If `wireframes.html` exists and the conversation does not show which candidate was selected, ask, then continue grilling the selected option.
    - `ux-flow.md` exists, but the low-fidelity prototype does not: the low-fidelity part of Design.
    - The low-fidelity prototype exists: ask whether to review it, revise it, or build the high-fidelity version. A review follows Pause 2 in [design.md](design.md).

## Pauses

Pause for user confirmation only twice:

1. After writing `discovery.md`.
2. After clicking through the low-fidelity prototype yourself.

At each pause, say what you produced and what comes next. Continue directly between pauses.

Between pauses, ask the user only when the answer would change the result; otherwise record the assumption under the file's unconfirmed or open-questions section and keep going.

If a previously confirmed file changes, explain the change in the conversation, whether it affects later files, and whether renewed confirmation is needed.

## Product facts

Attach a Zoom Technical Library source link to each product fact (`<plugin>/shared/technical-library.md`). Put facts you cannot verify under the unconfirmed section. Keep sourced facts and assumptions visibly distinct; general knowledge is not a substitute for a source. What colleagues said in Zoom meetings, chats, or docs is internal discussion, not a product fact (`<plugin>/shared/zoom-discussions.md`): product behavior seen only there stays unconfirmed until a Technical Library page supports it.
