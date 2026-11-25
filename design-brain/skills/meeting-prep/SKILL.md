---
name: meeting-prep
description: Prepare the designer for a meeting - where the last meeting in the series left off, what was left undone, which requirement it relates to, how far that requirement's design has come, and what to bring. Use when the user says "prep the xx meeting", "what do I need for tomorrow's meetings", "meeting prep", or "prep".
---

# Meeting prep

Goal: one minute before the meeting, the designer knows how it relates to them, where things stopped last time, and what to bring.

`<plugin>` is this plugin's root: two levels above this skill's base directory (also printed in the session-start note). If this session has no Design Brain session-start note (for example, an AI tool without hooks), first run `python3 "<plugin>/scripts/workspace.py" check --root .` and follow what it prints. Work from the workspace root; if the current folder is not a workspace, stop and offer the `onboarding` skill.

Read first:

- `<plugin>/rules/operating-principles.md` and `<plugin>/rules/record-keeping.md` (for writing records at the end)
- `personal/profile.md` (timezone, language), `personal/team.md` (who attends, their timezones), `personal/sources.md`
  `team.md` starts empty; onboarding doesn't ask about the team. When a person who matters here isn't in it, look them up in Zoom first; if their role, timezone, or language is still unclear and it changes the result, ask the designer, then add what they confirm to the main table.
- `records/meetings.md`: what this series usually covers and the designer's role
- requirement records and decision records
- `memory/open-items.md`: items and waits related to this meeting and these people

**Handle dashboard notes first** (`record-keeping.md` section 7), then start.

## 1. Which meeting

- If the designer named it or gave a time, find it with `search` (datasource `calendar`); if empty, use `search_meetings`. Use their timezone; convert to UTC for the tools.
- "Today's meetings" or "tomorrow's meetings": list that day's working meetings (skip non-work entries listed in `personal/sources.md`) and prepare each, but first judge whether each is worth preparing (step 3).
- Note the start time, organizer, attendees, and the agenda and doc links in the calendar description.

If the Zoom tools are not available in this session, say so, tell the designer to connect the Zoom connector in their AI tool's settings, and prepare from the workspace files only, saying what is missing.

## 2. Gather

In parallel; take only what you need.

**a. Where it stopped last time**
- Recurring meeting: `search` (datasource `zoom_meeting`) by name for the last 1–2 in the series, then call `get_meeting_assets`. For a saved result, run `python3 "<plugin>/scripts/read-meeting-assets.py" "<saved result file>"` to read the summary, My Notes, and their links. A saved meeting result holds the full transcript and can be very large: never read the whole file. If the script can't read it, treat that meeting's record as not retrieved and say so.
  - Read `.meeting_summary.summary_markdown` and `.my_notes.content_markdown` for decisions, open questions, and action items. Summaries are often empty for lack of permission. My Notes exist only when the designer turned on AI notes. Read them together when both are available. When they conflict, record both and mark "(unsure)". Cite `.meeting_summary.summary_doc_url` for the summary and `.my_notes.file_link` for My Notes when you use them. Read the transcript only if neither exists.
- One-off meeting: find the most recent related meeting or chat by attendees and topic. If none, write "no earlier discussion found".
- For each action item assigned to the designer, check whether it was done: workspace file modified times, whether it was sent in chat. If unsure, write "unsure".

**b. Which requirement, and how far along**
- Match it in the requirement records; if nothing matches, search `workspaces/` for keywords from the meeting name, agenda, or summary.
- See which stage the requirement folder has reached (file list; stages in the `morning-brief` skill, step 2e) and when it last changed.
- Check the decision records for related decisions not yet in the design.

**c. What happened since**
- New chat discussion or questions on this topic since the last meeting (`ask`, datasource `zoom_chat_message`).
- Docs in the agenda or calendar description: read them for anything the designer should read or fill in before the meeting.

**d. Product facts:** only to judge whether a claim is right, use `zoom-technical-library` and cite the page.

## 3. Judge

- **Worth preparing?** Large cross-team meetings, all-hands, and trainings whose agenda doesn't include the designer's requirements get one line, "No special prep needed", and why. Less is better.
- **Their role in the meeting:** leading, presenting, being asked, or listening. That sets the focus.
- Tell "decided last time" from "someone mentioned it last time".
- Questions to raise: only those that need alignment face to face, at most 3; ones a one-line chat message can settle should be asked before the meeting.

## 4. Write the prep

Write `outputs/YYYY-MM-DD-meeting-prep-<meeting-short-name>.md`: the meeting date, and a short lowercase hyphenated name such as `insights-sync`. Re-preparing the same meeting overwrites it with "Updated" noted at the top. Several meetings → one file each. Write in the designer's language:

```markdown
# Meeting prep · Insights weekly sync
> Fri, Nov 13 10:00–10:30 · organizer Name · generated Nov 12 15:00

**In one line:** how this meeting relates to you, and the one thing to bring.

## Where it stopped last time
(date and [summary / My Notes link]; what was decided, what wasn't, action items for you and their status)

## Related requirements
| Requirement | Folder | Stage | Blocker |
|---|---|---|---|

## Since then
(chat and doc changes since the last meeting; leave out if none)

## Bring with you
1. questions to raise / things to show / decisions to get
```

- Keep people, product, and meeting names as they are. Local time, 24-hour.
- One screen. A source link on every piece of information.
- Mark what you are unsure of.

## 5. Finish

- In the conversation, say in one or two sentences the one thing to bring, and link the file.
- Send no messages; don't change the calendar, the agenda doc, or the workspace. A question worth asking before the meeting can be drafted in the prep file for the designer to send.
- **Update records** (per `record-keeping.md`):
  - decisions clearly made last time but missing from the decision records: add them;
  - action items from last time still undone: there should be an R (or a W if the designer waits on an attendee). If missing, add it (First seen: `meeting prep`); if it has progress, rewrite Note; if done, change status with evidence on the `Update:` line;
  - requirement status changed: append an Updates line in `status.md` and rewrite Current situation (`formats.md`); meeting-to-requirement relations changed: update `records/meetings.md`.
- **Regenerate the dashboard:** `python3 "<plugin>/scripts/build-dashboard.py" --root .`.
