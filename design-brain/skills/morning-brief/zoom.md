# Zoom reads

**Saved results:** `get_meeting_assets` returns the full transcript, and `get_file_content` on large tables (the roadmap) is big too; results often exceed the limit and are saved to a file. Never read a saved result whole. For a meeting, run `python3 "<plugin>/scripts/read-meeting-assets.py" "<saved result file>"` to read only the summary, My Notes, and their links; if the script can't read it, list that meeting under "Not retrieved". For a saved roadmap result, follow [boards.md](boards.md).

If the Zoom connector is unavailable in this session, say so under "Not retrieved" and in Coverage, tell the designer how to connect it, and continue with local progress and rechecks. If only some reads are blocked, finish the ones you can and record the missing coverage.

**a. Today's meetings:** `search` with datasource `calendar`, `schedule_start_time >= today 00:00` and `schedule_end_time <= tomorrow 00:00`. If empty, use `search_meetings` (from / to).
- Non-work calendar entries listed in `personal/sources.md`: list the time only, no analysis.
- For each meeting: which requirement does it relate to? What did the last meeting in the series leave unfinished?

**b. Meetings held in the look-back window:** `search` with datasource `zoom_meeting`, filtered by `meeting_start_time`.
- Call `get_meeting_assets` only for meetings related to the designer's work. Usually skip all-hands with hundreds of people, trainings, and office hours. Don't filter on `has_summary`: summaries are often unreadable for lack of permission while the designer has My Notes.
- Read the meeting summary `.meeting_summary.summary_markdown` (link `.meeting_summary.summary_doc_url`) and My Notes `.my_notes.content_markdown` (link `.my_notes.file_link`) together when both are available. When they conflict, record both and mark "(unsure)". Look at the transcript only when neither exists or both are unclear.
- Pick out R, W, decisions, and requirement changes per `record-keeping.md` → Classification, Placement & Creation, and Cross-Record Consistency. First seen: `morning brief`; Source: this meeting's own link.
- **Meetings already processed:** use `brief.py lookup --root . --query "<meeting link>"` with summary and My Notes links. If entries from `meeting follow-up` cite it, the designer already processed it: add only what that pass missed.
- If a working meeting the designer attended has neither summary nor My Notes, say in Today "xx has no record, so promises made there are not visible". Don't guess.
- Large cross-team meetings are often unrelated; skim the summary.

**c. Chat:** `ask` with datasources `zoom_chat_message` and `user_context.timezone` set to the designer's timezone. Ask about the look-back window:
- who @-mentioned the designer or asked them something they have not answered;
- whether the channels they follow (`personal/sources.md`) discussed design, requirement changes, or next-quarter planning.

Attach message links. Ask's "replied / not replied" is often wrong: for each one, pull the surrounding conversation and confirm the designer didn't handle it in the same chat, another chat, or a meeting. Checked, unanswered, and clearly asking them → R `Open`; can't confirm → R `To confirm`.

**d. Docs and roadmap:** `search` with datasource `zoom_canvas`, `doc_view` `recent`, for docs changed in the window; watch for the roadmap, requirement docs, and next-quarter docs.
