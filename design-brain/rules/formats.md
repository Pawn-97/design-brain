# File Formats (Conventions)

Machine-readable schemas, field sets, and enums live in `<plugin>/scripts/schema.py` (`python3 "<plugin>/scripts/schema.py" --json`) and are enforced by `lint.py --workspace .`. Keys and fixed values stay in English; prose follows `personal/profile.md`.

## Canonical Values (synced with `schema.py`)
- **Columns:** `Not started`, `In progress`, `Waiting`, `Delivered`, `Closed`
- **Feedback sources:** `Figma comment`, `Meeting`, `Chat`, `AI review`, `Prototype pin`
- **Link kinds:** `Figma`, `PRD`, `Jira`, `Doc`, `Link`
- **Design files (auto-detected):** `discovery.md`, `requirement-map.html`, `wireframes.html`, `ux-flow.md`, `prototype-lofi/index.html`, `review-lofi.md`, `prototype-hifi/index.html`, `prototype-hifi-share.html`, `walkthrough.html`, `handoff-spec.md`

## Requirement records

- **`status.md`:** An optional `Quarter` (YYYY-QN) records a later scheduling update via `workbench.py set-quarter`, independent of the folder and `Delivery month`. `## Current situation` is 1–2 sentences (≤ 80 words) of current state only, rewritten on change. `## Updates` is append-only (`- YYYY-MM-DD · source · what happened`), one event per line; never start real progress lines with bookkeeping prefixes (`Column:`, `Created`, `Delivery month:`, `Quarter:`, `Owner:`). Manage `## Assets` links only via `workbench.py link` (`- Kind: [title](url)`, plus ` · Stage: <research|direction|flow|lofi|review|hifi>` when filed under a design stage; no suffix means Input). Never archive `status.md`.
- **`decisions.md`** — Use `workbench.py decision` for additions, revisions and overturns. Keep newest first and preserve history. File local decisions with the requirement and shared decisions in `memory/decisions.md`. Legacy entries without IDs remain valid.
- **`review-feedback.md`:** written only via `workbench.py feedback --import` (shows as `New` until resolved via `--resolve` or dashboard).

## Shared memory and outputs

- **`memory/open-items.md`:** append new entries at the end (`## R-NNN · who · what` or `## W-NNN · who · what`). Never change `First seen` or reuse IDs.
- **`memory/today.md`:** overwritten daily (via `workbench.py today-write`); keep `> Generated YYYY-MM-DD HH:MM`, `## Top items` (0–3, or 4 independent priorities with `## Why today` giving the date and reason), `## Today's meetings`, optional `## Not retrieved` / `## Preference suggestions`, and `## Coverage` (`- Checked:` / `- Not covered:`).
- **`memory/preferences.md`:** optional sections `## Morning brief`, `## Writing voice`, `## Schedule`, `## General` (newest first in each; legacy unsectioned top-level bullets stay valid as General). Manage via `workbench.py preference` (or `workbench.py dismissals --accept` for dismissal-based brief rules).
- **`outputs/`:** lowercase hyphenated `YYYY-MM-DD-<skill>[-<short-name>].md`, starting with `# Title`.
- **`personal/design-taste.md` & `product-packs/<slug>/ux-patterns.md`:** confirmed UX preferences/patterns only (never Technical Library facts or PII). Manage taste rules via `workbench.py design-taste`.

## Version history

Only `history.py` writes `.design-brain/history.git`. Each commit belongs to one requirement ID. Autosaves are untagged. Formal tags `<ID>/v<N>` and prototype labels are separate. Never roll back status, decisions or feedback, even when reverting the design. Without Git report history as unavailable. See `workbench.py history --help` for operations.

For Apply changes, `pending-changes --auto-version lofi|hifi` assigns the next label per requirement and stage, starting with v2 for a revision of an unlabeled existing page. Pass both stages for one joint revision. Labels are saved in decision updates and feedback details. Pass the returned text to `history snapshot --prototype-label` so `history list` exposes it separately as `prototype_label`. Older summaries and recorded changes still count toward the highest known label. A bare history number never advances a prototype label.

## Research, access and boards

- **Source permissions.** Read via `workbench.py context`, write explicit access instructions with `workbench.py capability`. Preserve legacy Capabilities, Scope, excluded sources and input lines in place. Old inputs and version triggers are read-only. Inspect affected requirements via `upgrade-report`.
- **Research.** Use `workbench.py research-log` for source execution and coverage. Keep the previous checked date after failures. See `<plugin>/shared/research.md`.
- **Boards.** Use `workbench.py sources` for Item sources in `personal/sources.md`. A configured table replaces the single Roadmap link. `records/roadmap-snapshot.md` contains the designer's rows. Preserve unverified boards on failure. The dashboard accepts the old single table and grouped quarters.
- **Conversation links.** `context` selects a Claude requirement for the access guard. `active --clear` ends the selection without deleting past links. Session IDs and active state stay out of designer Git.
- **`data-report.md`** (requirement folder): line C results per `<plugin>/shared/online-data.md`, aggregates only (no account or user identifiers). **`product-packs/<slug>/data.md`:** the product's confirmed metrics, dashboards, definitions, and pitfalls, appended after line C runs.

## Prototype checks

Use `behavior-checks.json` for selected observable interactions or tracked display checks and `proto-verify.py --render --behavior … --record-behavior` for versioned `behavior-results.json`. Use synthetic data. Retain underlying decisions and sources in the original records. See `<plugin>/shared/behavior-checks.md`.
