# File formats

Fields and layout of every record file. The dashboard scripts (`<plugin>/scripts/workbench.py`, `board.py`) parse these formats: **change the scripts whenever you change a format.** When to write and what to write: `record-keeping.md`.

`<plugin>` is the plugin root. Paths without it are relative to the designer's workspace folder.

**Keys stay in English; prose follows the designer's language.** Field names (`Status:`), fixed values (`Open`, `In progress`), section headings that the dashboard reads (`## Current situation`, `## Updates`, `## Top items`), and markers (` (pending AI)`) are always exactly as written here. Titles, notes, and descriptions are written in the language set in `personal/profile.md`.

Write fixed field labels with the exact spelling and a standard colon, as in `- Status: Open`. If the dashboard finds an unrecognized label in a record's field area, its notice lists the file and line to check.

Data files hold data only. Each starts with one line pointing here.

---

## Workspace layout (format 1)

```
<workspace>/
├── CLAUDE.md
├── AGENTS.md                        workspace guidance (created during Codex onboarding)
├── .design-brain/workspace.json     format number, created by scripts/workspace.py
├── .design-brain/connectors.json    last connector checks, when recorded
├── .claude/launch.json              dashboard preview entry (Claude only), kept current by the session-start hook
├── dashboard.html                   generated
├── personal/   profile.md team.md sources.md glossary.md design-taste.md
├── memory/     open-items.md decisions.md today.md preferences.md dismissals.md archive/
├── records/    roadmap-snapshot.md watching.md meetings.md archive/
├── outputs/
├── product-packs/<slug>/index.md    (and optional ux-patterns.md)
└── workspaces/<product line>/
    ├── <requirement>/           status.md decisions.md review-feedback.md + design files
    └── <quarter>/<requirement>/ status.md decisions.md review-feedback.md + design files
```

**Migrations.** When a plugin release changes this layout, raise `FORMAT` in `scripts/workspace.py`, describe the change below as "Format N → N+1", and `workspace.py check` (printed by the Claude session-start hook, or run by the skills) will ask the AI to walk the designer through it. There are no migrations yet.

---

## Profile: `personal/profile.md`

```markdown
- Name: Full Name            ← real name; the dashboard greets with the first word and matches roadmap Designer cells
- Aliases: Wei, 王伟         ← other ways the roadmap and chats write this designer, comma-separated; `—` if none
- Role: …
- Timezone: Asia/Shanghai    ← IANA name; all times shown to the designer use it
- Location: …
```

Then sections: Products owned (table: Product, Slug, Map), Platform, Languages, Design options, Habits. `—` means not set. `scripts/workspace.py init` fills Name from the computer account's full name; onboarding asks the designer to confirm it and asks for Aliases. A roadmap row is theirs only when its Designer cell contains the full Name or an alias as a whole word, case-insensitive; a surname or first name on its own never matches, so an alias should be a form others use for this designer specifically.

The dashboard defaults to Simplified Chinese when Languages → Conversation and documents specifies Chinese (for example, `Chinese`, `中文`, or `zh-CN`). An unset or unsupported language defaults to English. The language switch overrides this default in the current browser and does not edit the profile.

## Requirement: `status.md` in a requirement folder

One per requirement and one card on the dashboard. A requirement folder can sit directly under its product line or inside a quarter folder. The dashboard scans every `status.md` under `workspaces/`, skipping folders whose name contains "archive" or starts with `.` or `_`. The `workbench.py new` command, **New requirement**, and the roadmap's **Start** all use the same code to create `status.md`. See `record-keeping.md` section 5.

```markdown
# Requirement name (the roadmap name when there is one)

> Where this requirement stands. Written for people and read by the dashboard: dragging the card changes Column and adds a line under Updates.
>
> Column is one of: Not started, In progress, Waiting, Delivered, Closed.

- ID: req-2611-01
- Column: Not started
- Delivery month: Jan
- Owner: Name
- Roadmap: [Which roadmap](link) · Section · Row: exact roadmap row name
- Discussion: where it is discussed (link)

## Current situation

One or two sentences: where it is stuck, who we wait for, what is next.

## Assets

- Figma: [File or frame name](https://www.figma.com/design/…)
- PRD: [PRD title](https://…)

## Updates

- YYYY-MM-DD · source · what happened
```

- Roadmap: `· Row:` holds the roadmap row's exact name, written when the card is created from the roadmap (or added by the backfill). Keep it when the card is renamed: it is how the dashboard knows the row already has a card. `—` when the requirement is not on the roadmap.
- ID: generated by `workbench.py` as `req-YYMM-NN` within the workspace. Keep it when the title, folder, or column changes. The morning brief backfills it on old status files.
- Column values: `Not started`, `In progress`, `Waiting`, `Delivered`, `Closed`.
- Delivery month: a month name (`Jan`, `January`), a number, or `YYYY-MM`.
- **Assets** (optional) holds links to design work kept outside the folder, one per line: `- Kind: [title](https://…)`. Kind is `Figma`, `PRD`, `Jira`, `Doc`, or `Link`; when it is left out, the dashboard infers Figma or Jira from the domain and shows anything else as `Link`. Add and remove lines only with `python3 "<plugin>/scripts/workbench.py" link --root . --requirement <ID> --url <link> [--title "<title>"] [--kind <Kind>] [--remove]` or the dashboard's **Add link**; neither adds an Updates line. The section sits between Current situation and Updates and is left out when empty.
- **Design files** are not listed in `status.md`. The dashboard finds them in the folder: `discovery.md`, `wireframes.html`, `ux-flow.md`, `prototype-lofi/index.html`, `review-lofi.md`, `prototype-hifi/index.html`, `prototype-hifi-share.html`, `walkthrough.html`, `handoff-spec.md`, then any other top-level `.html` or `.md` file except the records `status.md`, `decisions.md`, and `review-feedback.md`. The local server shows them read only (`GET /files/<path under workspaces/>`): HTML opens in a new tab, Markdown in the side panel. Cards show `Lo-fi` and `Hi-fi` for the two prototypes and `Figma` and `PRD` for those links.
- **Current situation** is the state right now: one or two sentences, about 80 words at most, no history. Rewrite it whenever things change.
- **Updates** holds the history: **one line per event**, appended in the order things happened (the dashboard shows them newest first). Never delete lines. Two events on one day are two lines.
- Each line: `- date · source · what happened`. The date is when it happened, not when it was recorded. Source is where it was seen: a meeting name, a chat or channel name, `workspace` (progress seen in the design files; the text starts with `Design progress:`, and the morning brief uses the last such line to know what it already scanned), `conversation` (the designer said it), `dashboard note`, `dashboard` (a dashboard button). Add a link at the end when there is one; keep item ids (R-006, W-007) as they are.
- **Bookkeeping lines** start with `Column:`, `Created`, `Delivery month:`, or `Owner:`. The dashboard shows them faded. Don't start a real progress line with these words.
- No design-stage field; Column is the status.
- Never archived: the file stays where it is after the requirement closes. The Closed column shows the last 30 days; older ones are in History.

## Decisions: a requirement's `decisions.md`, and `memory/decisions.md`

A requirement's decisions go in its folder; `memory/decisions.md` holds only cross-requirement and team-wide conventions. Newest first; same format in both (the Requirement line may be left out inside a requirement folder).

```
## YYYY-MM-DD · One-line decision
- Requirement: req-2611-01
- Decided by: people
- Source: [meeting / chat / doc](link)
- Points:
  - one point per line
- Impact: which design file changes, or what it affects
- Status: Not in design yet
- Last checked: YYYY-MM-DD HH:MM (morning brief; only while not in design)
- Update: YYYY-MM-DD · source · what was done
```

- Requirement: use the fixed ID when there is one. Old titles still work. The enclosing folder identifies the requirement for decisions stored there. For team-wide decisions without a requirement, omit the field or use `—`.
- Status values: `In design`, `Not in design yet`, `Unconfirmed`, `Overturned`. An overturned entry adds "(overturned by the YYYY-MM-DD decision)" after the value.
- Entries written by design-brain from Discovery use `design-brain discovery` as the source on their `Update:` line; Source links the meeting, chat, or doc where it was settled. Batch updates applied through `workbench.py pending-changes` use `apply-delta` as the source and include the prototype version when provided.
- A new requirement `decisions.md` starts with: `# Decisions: <requirement title>` and the line `Maintained by Chief of Staff (Design Brain plugin). Format: <plugin>/rules/formats.md.`

## Review feedback: `review-feedback.md` and the requirement's `decisions.md`

Create `review-feedback.md` on the first import and keep the intake entries. The requirement details show an entry as `To confirm` until the designer saves an outcome. Intake format:

```markdown
## Feedback · FB-001 · Clarify when the date becomes required
- Feedback key: figma:ABC123:3456
- Source type: Figma comment
- Source: https://www.figma.com/file/ABC123#3456
- First seen: YYYY-MM-DD
```

The outcome entry in the requirement's `decisions.md` repeats the heading and the four intake fields and adds:

```markdown
- Outcome: Won't change
- Detail: The current validation matches the confirmed rule.
- Update: YYYY-MM-DD · dashboard · Won't change · The current validation matches the confirmed rule.
```

- Source type is `Figma comment`, `Meeting`, `Chat`, `AI review`, or `Prototype pin`. Source is the direct HTTP(S) link, `review-lofi.md#round-N` for a saved AI review, or `prototype-lofi/index.html#pin-N` / `prototype-hifi/index.html#pin-N` for an inline prototype pin comment.
- The script generates `FB-` IDs within the requirement and a key for deduplication. A Figma key includes the attached file or branch key and the root comment ID. Leave IDs and keys unchanged.
- `Changed` requires the version of the prototype that contains the change. `Won't change` requires the reason. `To discuss` accepts an optional discussion note. Previous outcomes remain in the update lines. The dashboard shows these records under **Review feedback**. Ordinary decisions continue to use their date-headed entries.
- Write through `workbench.py feedback` or select the outcome from the requirement detail. See `<plugin>/shared/review-feedback.md` for input fields and commands.

## Prototype reviews: a requirement's `review-lofi.md`

Written by design-brain at Pause 2. One section per review round, newest first; earlier rounds are never edited or removed, so the designer can compare rounds.

```
# Reviews: <requirement title>

## YYYY-MM-DD · Round N

### Design review
(the review agent's return, verbatim)

### Content review
(the review agent's return, verbatim)
```

- Round N counts every round in the file, so two reviews on the same day stay apart. A new round goes directly under the `# Reviews:` line.
- Only the reviews chosen for that round appear under it.

## Items: `memory/open-items.md`

The only record of to-dos and waits. Skills and the dashboard both read and write it.

```
## R-001 · One line: who · what
- Type: To do / To reply / Waiting
- Status: Open
- Requirement: req-2611-01
- Source: [message / meeting / doc](link)
- First seen: YYYY-MM-DD (which skill)
- Note: the situation now; mark uncertain parts "(unsure)"
- Last checked: YYYY-MM-DD HH:MM (morning brief)
- Update: YYYY-MM-DD · source · what was done
- Supplement: YYYY-MM-DD · dashboard · what the designer wrote (pending AI)
```

- Ids: `R-` for things the designer must do or reply to, `W-` for waiting on others. Continue from the highest existing number, archives included. Never reuse or renumber.
- Status values: `To confirm`, `Open`, `Done`, `Not needed` (R); `To confirm`, `Open`, `Replied`, `Stopped waiting` (W).
- Requirement: the fixed ID from `status.md`. Use the exact title if the record has no ID yet, or `—` when the item has no requirement. The dashboard displays the current requirement title.
- Note: what the card shows. Rewrite it when things change.
- First seen: drives "waiting N workdays" on the dashboard. Never change it.
- Last checked: one line only, overwritten each time.
- Update: append only. Supplement: written by the dashboard; handling in `record-keeping.md` section 7. After handling, ` (pending AI)` becomes ` (processed)`.
- Append new entries at the end of the file.

## Dismissals: `memory/dismissals.md`

Created on the first dashboard discard of a To confirm finding. Append one line for each discard. The file stays in `memory/` when closed items move to the archive.

```markdown
# Dismissals
- 2026-11-25 · R-012/1 · Not relevant to me · Chat · Pending · Roadmap timing FYI
```

- The dismissal ID is the item ID plus its discard number. Reasons are `Not relevant to me`, `Already handled`, `Just casual chat`, or `No reason given`.
- Source type is inferred from the item's existing Source field: `Chat`, `Meeting`, `Document`, `Other`, or `Unknown`. Use the short item title as the summary. Do not copy its Source link or Note into the ledger.
- `workbench.py dismissals --root .` lists reasons with three or more distinct pending findings. Rows without a reason and `Processed` rows are excluded. The command reads this ledger regardless of the age or archive location of the items.
- After the designer approves a suggestion, `workbench.py dismissals --root . --accept <IDs> --preference "<approved rule>"` writes the rule and marks those rows `Processed`.

## Connector checks: `.design-brain/connectors.json`

Store one entry per checked connector (`technical-library`, `zoom`, `figma`).

    { "zoom": { "status": "ok", "checked_at": "2026-11-25T01:00:00Z" } }

Write through `workspace.py connectors --root . --set zoom=ok`, with status `ok` or `unavailable`. Repeat `--set` to save multiple results in one command. The check time is stored in UTC. Omitted connectors keep their previous checks. The dashboard shows an unchecked state if no check is on file.

## Today: `memory/today.md`

The "Today" block at the top of the dashboard. The morning brief overwrites it every workday.

```markdown
# Today · Tue, Nov 17
> Generated 2026-11-17 09:00 · looking back Nov 16 09:00 – Nov 17 09:00

## Top items

1. **One-line conclusion.** What was seen ([source](link)). Why it matters to you. Suggestion: …

## Today's meetings

| Time | Meeting | Prep |
|---|---|---|

## Not retrieved

(sources that could not be read and why; leave the section out when everything was read)

## Preference suggestions

- R-012/1 R-019/1 W-021/1 · A suggested rule and a question asking whether to save it.

## Coverage

- Checked: Calendar, 3 meetings, 2 watched channels, workspace
- Not covered: 1 meeting had no summary or notes
```

Keep the `Generated` marker, the `##` headings, and both Coverage field labels in English. Write the generation timestamp in the designer's timezone. The dashboard uses its date to tell whether the brief is current. Coverage uses one plain-text line per field. Use `—` for Not covered if there are no known gaps. Older briefs without this section still load.

`Preference suggestions` is optional. Each bullet starts with space-separated dismissal IDs for at least three different findings with the same reason, then ` · ` and the proposal in the designer's language. The dashboard shows the proposal while its evidence is pending.

## Preferences: `memory/preferences.md`

Newest first.

- General: `- **YYYY-MM-DD**: preference`
- Brief feedback: `- **YYYY-MM-DD** · brief feedback · which item · useful / noise · their words "…" · what to do from now on`
- Approved dismissal suggestions use the general format with a script-generated `<!-- dismissals: R-012/1 R-019/1 W-021/1 -->` marker at the end. It identifies processed evidence and keeps retries from saving a duplicate preference.

## Roadmap snapshot: `records/roadmap-snapshot.md`

The morning brief overwrites it after reading the roadmap. **Only rows assigned to the designer** (how to tell is in `personal/sources.md`). Copy Name exactly from the roadmap. The dashboard lists these as "Assigned to you on the roadmap, not started", and **Start** prefills the product line and quarter from the snapshot when available.

```markdown
- Source: [Roadmap name](link)
- Quarter: 2027-Q1
- Read at: YYYY-MM-DD HH:MM

| Name | Section | Month of Delivery | Owner | Designer | Design needed | Design Status |
|---|---|---|---|---|---|---|
```

- Section: the roadmap area, named like the product-line folder under `workspaces/`. `—` when unclear.
- The backlog excludes completed rows and rows that already have a card. A card matches by full title, ignoring tags like `[O421]` and punctuation, or when its Roadmap line's `Row:` names the row (this still holds after the card is renamed).

## Watching: `records/watching.md`

Requirements designed by someone else (or no one) that relate to the designer's work. Table only: Requirement, Owner, Relation, Note (date, source). No cards.

## Recurring meetings: `records/meetings.md`

Table: Meeting, What it covers, My role, Related requirements, Note (date, source). Times come from the calendar. One-off meetings are not recorded.

## Design taste & review pitfalls: `personal/design-taste.md`

Optional personal preferences and recurring review pitfalls confirmed by the designer. Loaded before drafting wireframes and prototypes.

- `workbench.py design-taste --root .` aggregates unprocessed review feedback across requirements and proposes themes only when at least 3 distinct feedback signals match the same theme.
- After the designer approves a rule, `workbench.py design-taste --root . --accept <EVIDENCE_IDs> --rule "<approved rule>"` saves it under `## Recurring review pitfalls` with an evidence receipt (`<!-- feedback: ... -->`) so the same signals are not proposed again.

## Product UX patterns: `product-packs/<slug>/ux-patterns.md`

Optional per-product memory of confirmed real UI patterns and team UX conventions (navigation layout, filter bar behavior, table/drawer structure, confirmation modals, copy conventions). Visual and interaction conventions only — product rules, permissions, and limits stay in Zoom Technical Library (`product-packs/<slug>/index.md`).

```markdown
# UX patterns: <Product name>

Confirmed UI patterns and team UX conventions. Product behavior and limits come from Zoom Technical Library.

## Navigation & layout
- **YYYY-MM-DD · Pattern name:** concise description of the pattern and when to use it. Source: req-2611-01 / Figma link.
```

Only add or update entries after the designer confirms them. Never store customer PII, secrets, or unverified product limits here.

## Outputs: `outputs/`

- File name: `YYYY-MM-DD-<skill>.md`; skills that produce several a day add a short name: `YYYY-MM-DD-meeting-prep-<meeting-short-name>.md`.
- First line `# Title`; the dashboard shows it.
- Rerunning a skill on the same day overwrites that day's file. Older files are not edited.
- Only meeting prep and message drafts. Deliverables for a requirement (diagrams, explainer pages, documents) go in that requirement's folder.

## Archives: `memory/archive/`, `records/archive/`

`<plugin>/scripts/archive.py` runs at the start of the morning brief:

| What | When | Where |
|---|---|---|
| Closed entries in `open-items.md` | closed more than 3 days ago (date of the last Update line) | `memory/archive/YYYY-MM-open-items.md` |
| Overturned decisions in `memory/decisions.md` | more than 3 days ago | `memory/archive/YYYY-MM-decisions.md` |

- Never move entries by hand and never edit archive files. The dashboard reads archives too (History); when the designer changes an archived entry there, the local server moves it back to the main file.
- `records/archive/` may hold requirements that ended without a folder (`## Name` blocks with `- Column:` and `- Update:` lines); read only.
- Skills read the main files; search archives only when looking for history.
