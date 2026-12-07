# File Formats (Conventions)

Machine-readable schemas, field sets, and enums live in `<plugin>/scripts/schema.py` (`python3 "<plugin>/scripts/schema.py" --json`) and are enforced by `lint.py --workspace .`. Keys and fixed values stay in English; prose follows `personal/profile.md`.

## Canonical Values (synced with `schema.py`)
- **Columns:** `Not started`, `In progress`, `Waiting`, `Delivered`, `Closed`
- **Feedback sources:** `Figma comment`, `Meeting`, `Chat`, `AI review`, `Prototype pin`
- **Link kinds:** `Figma`, `PRD`, `Jira`, `Doc`, `Link`
- **Design files (auto-detected):** `discovery.md`, `wireframes.html`, `ux-flow.md`, `prototype-lofi/index.html`, `review-lofi.md`, `prototype-hifi/index.html`, `prototype-hifi-share.html`, `walkthrough.html`, `handoff-spec.md`

## Semantic Conventions Not Enforced by Schema Alone
- **`status.md`:** `## Current situation` is 1–2 sentences (≤ 80 words) of current state only, rewritten on change. `## Updates` is append-only (`- YYYY-MM-DD · source · what happened`), one event per line; never start real progress lines with bookkeeping prefixes (`Column:`, `Created`, `Delivery month:`, `Owner:`). Manage `## Assets` links only via `workbench.py link`. Never archive `status.md`.
- **`decisions.md`:** newest first (`## YYYY-MM-DD · Title`), with `- Requirement:`, `- Decided by:`, `- Source:`, `- Points:`, `- Impact:`, `- Status:`, `- Update:`. Requirement-specific decisions live in `<req-folder>/decisions.md`.
- **`review-feedback.md`:** written only via `workbench.py feedback --import` (stays `To confirm` until resolved via `--resolve` or dashboard).
- **`memory/open-items.md`:** append new entries at the end (`## R-NNN · who · what` or `## W-NNN · who · what`). Never change `First seen` or reuse IDs.
- **`memory/today.md`:** overwritten daily; keep `> Generated YYYY-MM-DD HH:MM`, `## Top items`, `## Today's meetings`, optional `## Not retrieved` / `## Preference suggestions`, and `## Coverage` (`- Checked:` / `- Not covered:`).
- **`outputs/`:** lowercase hyphenated `YYYY-MM-DD-<skill>[-<short-name>].md`, starting with `# Title`.
- **`personal/design-taste.md` & `product-packs/<slug>/ux-patterns.md`:** confirmed UX preferences/patterns only (never Technical Library facts or PII). Manage taste rules via `workbench.py design-taste`.
