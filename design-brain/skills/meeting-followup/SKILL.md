---
name: meeting-followup
description: After a meeting (or a chat discussion), put everything that involves the designer onto the dashboard at once - items, unsettled design review feedback, settled decisions, and requirement changes - then regenerate the dashboard. Use when the user says "log the xx meeting", "the xx meeting is over, update the dashboard", "meeting follow-up", "record the decisions from xx", or "what did we decide".
---

# Meeting follow-up

Goal: right after a meeting, without waiting for tomorrow's brief, the designer sees its new items, decisions, and requirement changes on the dashboard.

Handle only the meeting (or discussion) they named. Don't scan other meetings or other chat messages, and don't touch Today (the morning brief writes it). The morning brief uses the same rules (`record-keeping.md`) when it processes meetings.

`<plugin>` is this plugin's root: two levels above this skill's base directory (also printed in the session-start note). If this session has no Design Brain session-start note (for example, an AI tool without hooks), first run `python3 "<plugin>/scripts/workspace.py" check --root .` and follow what it prints. Work from the workspace root; if the current folder is not a workspace, stop and offer the `onboarding` skill.

Read first:

- `<plugin>/rules/operating-principles.md` and `<plugin>/rules/record-keeping.md`
- `memory/open-items.md`, decision records, requirement records: to spot duplicates, the right requirement, and entries this meeting settles
- `records/meetings.md`, `personal/team.md`, `personal/profile.md` (timezone, language)

Then handle dashboard notes (`record-keeping.md` section 7) before the steps below.

## 1. Find the source

- Named or timed meeting: find it with `search` (datasource `zoom_meeting`) and call `get_meeting_assets`. Use the designer's timezone and convert to UTC for the tools. If they didn't say which, take their most recently ended working meeting today and say which you took. For a saved result, run `python3 "<plugin>/scripts/read-meeting-assets.py" "<saved result file>"` to read both sources and their links. A saved meeting result holds the full transcript and can be very large: never read the whole file. If the script can't read it, treat that meeting's record as not retrieved and say so.
  - **Summary:** `.meeting_summary.summary_markdown`, link `.meeting_summary.summary_doc_url`. Often empty for lack of permission.
  - **My Notes:** `.my_notes.content_markdown`, link `.my_notes.file_link`. Present only when the designer turned on AI notes.
- A meeting that just ended may not have its summary or notes yet (usually minutes to a quarter hour). If neither exists yet, ask them to try again later; don't guess from the title or transcript fragments.
- Both exist: read together; on conflict, record both, mark "(unsure)", and ask. Only one: use it and say so.
- When AI notes are vague on something that decides whether it counts (did they actually agree?), check the transcript around it and put the timestamp in Note.
- A chat discussion: find it with `ask` (datasource `zoom_chat_message`) and attach the message link.
- Neither summary nor notes (the meeting didn't record): say so and ask whether to read the transcript or have them dictate.
- If the Zoom tools are not available in this session, say so and tell the designer to connect the Zoom connector in their AI tool's settings, or dictate the outcome.

**Source links:** every item and decision cites this meeting's own link (summary `summary_doc_url`, My Notes `file_link`; both if both were used). The morning brief uses the link to recognize processed meetings.

## 2. Pick out, compare, write

Per `<plugin>/rules/record-keeping.md`:

- section 3 to pick out R, W, decisions, and requirement changes; section 2 for `Open` vs `To confirm`;
- section 4 for which requirement; a requirement with no folder that gets its first item or decision → create it per section 5;
- section 6 to compare with what exists: duplicates, items this settles, whether decisions are in the design, answered questionnaires, overturned decisions;
- formats in `<plugin>/rules/formats.md`.

For unsettled design review comments that clearly belong to a requirement, use `<plugin>/shared/review-feedback.md` to import them as `To confirm` with source type `Meeting` or `Chat`. Use the meeting summary or My Notes link, or the original chat message link. Keep a settled decision or an assigned task in its normal record. If the requirement cannot be matched, mention the comment in the conversation without filing it on a guess.

Entries written by this skill:

- First seen: `YYYY-MM-DD (meeting follow-up)`;
- no Last checked line (the morning brief adds it);
- requirement changed: one Updates line per event, `- meeting date · meeting name · what happened ([meeting](link))`, then rewrite Current situation in one or two sentences;
- meeting-to-requirement relations changed: update `records/meetings.md` with date and source.

## 3. Finish

- `python3 "<plugin>/scripts/build-dashboard.py" --root .`. If it fails, say why. If it lists unrecognized field names, fix those lines and run it again (`record-keeping.md` section 8).
- Report briefly, in this order:
  - which meeting, summary or My Notes;
  - what is new on the dashboard: how many items (how many Open, how many To confirm), how much review feedback, how many decisions;
  - existing items whose status or progress changed because of this meeting;
  - decisions not yet in the design, and which section of which file to change;
  - what was raised but not settled;
  - decisions that overturn earlier ones, called out separately;
  - cards that should move.
- Other designers' work in their own areas: one line at most.
- Nothing new that involves the designer: say so; don't pad.
- Send no messages and don't change Zoom Docs or the calendar. In a requirement folder, update only `status.md`, `decisions.md`, and `review-feedback.md` through the applicable workflow.
