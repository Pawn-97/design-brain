# Design workspace

This folder is a Design Brain workspace. The skills, rules, and dashboard scripts live in the Design Brain plugin; this folder holds only this designer's own data. The session-start note gives the plugin's location (`<plugin>`); in an AI tool without that note, the skills run `workspace.py check` to find it.

| Folder | What is in it |
|---|---|
| `personal/` | Who I am, my team, where to look for information, terms (`profile.md`, `team.md`, `sources.md`, `glossary.md`) |
| `memory/` | To-dos and waits (`open-items.md`), cross-requirement decisions, today's brief, preferences, archives |
| `records/` | Roadmap snapshot, requirements I watch, recurring meetings |
| `outputs/` | Meeting prep and message drafts |
| `product-packs/` | Technical Library maps of my products (built the first time I design for each product) |
| `workspaces/<product line>/` | One folder per requirement, optionally within a quarter folder. Each holds `status.md`, `decisions.md`, and design files. |

Rules for writing records: `<plugin>/rules/operating-principles.md`, `<plugin>/rules/record-keeping.md`, `<plugin>/rules/formats.md`.

The dashboard (`dashboard.html`) is generated; never edit it by hand. Add notes of your own below.
