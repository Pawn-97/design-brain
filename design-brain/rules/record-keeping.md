# Record-Keeping Rules

Applies to all writes to `memory/open-items.md`, `decisions.md`, `review-feedback.md`, and `status.md`. Authoritative field names & enums: `python3 "<plugin>/scripts/schema.py" --json`; validate with `lint.py --workspace .`.

## 1. Ownership & Agency
- **The designer owns status and board columns.** Dashboard edits (`Update: ... · dashboard · ...`) are final — never revert them. If new evidence contradicts them, mention it in conversation.
- **Never change `Column` in `status.md` after creation.** Suggest card moves in conversation or Today instead.
- **New input is a flag, not a change.** A new discussion found by continuous tracking that may change the design is written as `New input: NI-NNN` under Updates (`formats.md`). It never changes Column or the design by itself; the designer decides whether to hand it to the AI or ignore it.
- **Treat `Delivered` and `Closed` requirements as done** even if local files stop at lo-fi. Only an explicit new change request adds a `To confirm` item.

## 2. Certainty Bar: `Open` vs `To confirm`
- **`Open`:** someone explicitly @-mentioned/asked the designer (confirmed unanswered), an agreed action item verified by summary/transcript, or an explicit promise to deliver to the designer.
- **`To confirm`:** everything uncertain — inferred waits, unverified Zoom Ask conclusions, tentative discussions. State what is unsure in `Note`. Never auto-confirm a `To confirm` item; append new evidence to `Note` and let the designer confirm.

## 3. Classification
Record only work involving the designer (skip other designers' areas):
- **`R-` (To do / To reply):** commitments the designer agreed to or direct unanswered questions.
- **`W-` (Waiting):** explicit promise from someone else that the designer's work depends on (who, what, promised date if stated).
- **Decision (settled only):** summary/notes state decided/agreed/confirmed, or an authority decided with no objection. Tentative ideas ("suggest", "could consider", "discuss next time") are NOT decisions — list them as unsettled in conversation/summary.
- **Review feedback:** unresolved design review concern/suggestion on a requirement. Import via `workbench.py feedback --import` (it shows as `New`) (`<plugin>/shared/review-feedback.md`); only the designer sets outcomes (`Changed`, `Won't change`, `To discuss`).

## 4. Placement & Creation
- Requirement decisions go in `<req-folder>/decisions.md`; cross-requirement conventions go in `memory/decisions.md`. Match requirements by `ID` (`req-YYMM-NN`); use `—` for loose items.
- Write `memory/open-items.md` and `decisions.md` through `workbench.py item add|update|check` and `workbench.py decision add|update|overturn` (locked, schema-validated, auto-numbered).
- Create new requirement folders ONLY via `workbench.py new` (never hand-write `status.md`). Look for an existing folder first.

## 5. Cross-Record Consistency
- **One thing, one entry:** search `open-items.md` (and `memory/archive/`) before adding; use `workbench.py item update` instead of duplicating. Never reuse IDs.
- **Propagate updates:** when one record changes, update related items (`workbench.py item update`), `status.md` (`Updates` + rewrite `Current situation`), and `decisions.md` (`workbench.py decision update` / `overturn` — never delete an overturned decision).
- Attach external links (Figma/PRD/Jira/Doc) only via `workbench.py link`.

## 6. Pending Dashboard Notes (`(pending AI)`)
Handle these first in every Chief of Staff skill:
1. Run `python3 "<plugin>/scripts/workspace.py" pending-notes --root .`.
2. Sync each note into the entry's `Note`/status (`workbench.py item update` / `decision update`) and related `status.md`/`decisions.md` (source: `dashboard note`). Trust the designer's account; if unsure, leave `(pending AI)` and ask.
3. Resolve each handled note atomically with `python3 "<plugin>/scripts/workbench.py" note resolve --root . --path "<path>" --line <N> --summary "<what changed>"` (marks `(processed)` and appends the `dashboard note` Update line together).

## 7. After Writing
Regenerate the dashboard (`python3 "<plugin>/scripts/build-dashboard.py" --root .`) and verify zero schema/PII errors (`python3 "<plugin>/scripts/lint.py" --workspace .`).
