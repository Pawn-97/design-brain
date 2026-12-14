---
name: meeting-followup
description: After a meeting (or a chat discussion), put everything that involves the designer onto the dashboard at once - items, unsettled design review feedback, settled decisions, and requirement changes - then regenerate the dashboard. Use when the user says "log the xx meeting", "the xx meeting is over, update the dashboard", "meeting follow-up", "record the decisions from xx", or "what did we decide".
---

# Meeting Follow-up

Process ONLY the named meeting or discussion (do not scan unrelated meetings or overwrite `memory/today.md`).

Read `<plugin>/rules/operating-principles.md`, `<plugin>/rules/record-keeping.md`, `personal/profile.md`, `memory/open-items.md`, and relevant requirement `status.md`/`decisions.md`. **Process pending dashboard notes first** (`workspace.py pending-notes --root .`).

## 1. Read the Source
- For Zoom meetings, find via `search` (`zoom_meeting`) + `get_meeting_assets`; never read saved transcript files whole — extract summary & My Notes with `python3 "<plugin>/scripts/read-meeting-assets.py" "<file>"`. On conflict between summary and My Notes, report both and mark `(unsure)`. Cite summary/notes links so `morning-brief` detects processed meetings.
- If a meeting just ended without summary/notes yet, wait rather than guessing. If Zoom is unavailable, use user-supplied notes/dictation.

## 2. Record & Sync
Apply `<plugin>/rules/record-keeping.md` and `<plugin>/rules/formats.md`:
- Classify settled decisions (`workbench.py decision add --via "meeting follow-up"`, `Not in design yet` unless already in design), unsettled design review feedback (`workbench.py feedback --import` with `Source type: Meeting` or `Chat`), explicit commitments (`workbench.py item add --status Open --via "meeting follow-up"`), and uncertain waits/findings (`--status "To confirm"`).
- Leave tentative suggestions out of `decisions.md` (note them as unsettled in the report). Mark Zoom-only product claims `Unconfirmed`. Never change `Column` in `status.md`; append one `Updates` line per event and rewrite `Current situation`.
- Strip customer PII, raw transcripts, and secrets. Draft requested messages without sending.
- Set `First seen: YYYY-MM-DD (meeting follow-up)` on new items; omit `Last checked`.

## 3. Verify & Report
Run `python3 "<plugin>/scripts/build-dashboard.py" --root .` and `python3 "<plugin>/scripts/lint.py" --workspace .`. Report concisely: source used, new items (`Open` vs `To confirm`), imported feedback, settled decisions (and any not in design or overturned), unsettled topics, and suggested card moves.
