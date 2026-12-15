---
name: dashboard
description: Open, refresh, or explain the designer's Chief of Staff dashboard (Today, My items, the requirement board, Explorations, History), process notes, and save approved preference suggestions. Also use when the designer asks to check or sync a requirement's Figma comments, see its review feedback, or record a feedback outcome.
---

# Dashboard

If no session-start note appeared, run `python3 "<plugin>/scripts/workspace.py" check --root .` first.

## Open it

- **In the Claude app with dashboard preview:** make sure the dashboard entry is current with `python3 "<plugin>/scripts/workspace.py" launch --root .`, then start the `dashboard` preview from `.claude/launch.json`. It serves `http://localhost:8765` and writes the designer's clicks back to the files.
- **In Codex or a terminal session:** run `python3 "<plugin>/scripts/dashboard-server.py" --root .` in the background and open `http://localhost:8765` in the system browser, or give the designer the link if you cannot open it. If the port is already in use, confirm the existing server is for this workspace before reusing it. For another workspace, pass a free port with `--port` and use that URL.

Opening `dashboard.html` as a file shows the data but can't save changes.

The greeting uses the designer's real name: `Name` in `personal/profile.md`, or, if that is empty, the computer account's full name. If it shows the wrong name, fix `Name` in the profile.

## Refresh it

`python3 "<plugin>/scripts/build-dashboard.py" --root .` regenerates `dashboard.html`; the page's Refresh button does the same. The page stores no data: to change what it shows, change the source files (`<plugin>/rules/formats.md`). Never edit `dashboard.html`.

## Process the designer's notes

Notes typed under "Add a note" are saved as `- Supplement: … (pending AI)`. Handle them per `<plugin>/rules/record-keeping.md` → Pending Dashboard Notes, then refresh.

## Save an approved preference suggestion

When the designer explicitly asks to save a dismissal-based suggestion, find the accepted line in `memory/today.md` under `## Preference suggestions`. If there is more than one possible match, ask which one. Use the exact IDs on that line and the agreed rule as a statement in the designer's language:

```bash
python3 "<plugin>/scripts/workbench.py" dismissals --root . --accept R-012/1 R-019/1 W-021/1 --preference "Leave out roadmap FYIs that have no request for me."
```

The command saves the preference and marks only those dismissals `Processed`. Then refresh the dashboard. The suggestion disappears and its evidence is excluded from later proposals. Leave other records pending.

## Sync Figma comments on request

Use this when the designer says “check this requirement's Figma comments” or similar. Identify the requirement from the conversation or its ID or title. If there is no unique match, ask which requirement. Follow `<plugin>/shared/review-feedback.md` to list the requirement's Figma assets. If there are no supported Figma file links, say which link is missing or unsupported and direct the designer to **Add link** in the requirement details.

Read unresolved root threads with the bundled remote connector per `<plugin>/shared/figma.md`. Summarize each thread in one line and import the returned roots per `<plugin>/shared/review-feedback.md`. Regenerate the dashboard and report how many new feedback entries were saved, which linked files could not be read, and the `New` entries with their links. An empty successful read means no unresolved comments were found in that file. Do this only on request. The morning brief leaves Figma comments alone.

If the designer confirms an outcome in conversation, use the acceptance command in `<plugin>/shared/review-feedback.md`. Otherwise, they can confirm or edit the outcome in the requirement's **Review feedback** section.

## What the designer sees

- **Today:** the 1–3 things that matter most and today's meetings (`memory/today.md`, written by `morning-brief`).
- **My items:** To do and Waiting on others. AI findings marked To confirm sit at the top of each column with Confirm / Discard. Discard offers an optional reason. Waits show workdays waited; 5 or more turn red.
- **Requirement board:** Not started → In progress → Waiting → Delivered → Closed. Dragging a card changes Column in `status.md`. Under Not started, a collapsed list shows roadmap requirements assigned to them; Start creates the folder and `status.md`. Closed shows the last 30 days.
- **Review feedback:** in requirement details, pending and confirmed review feedback with its source and outcome. Saving an outcome adds it to the requirement's `decisions.md`.
- **Explorations:** find drafts with search or ⌘K, preview, rename, delete, create a requirement or link a copy. Requirement pages show saved copies under Design explorations. Unlink removes only that copy. For conversational lookup and editing, follow `<plugin>/skills/design-brain/explore.md`. Local thumbnails require Chrome or Chromium and the dashboard server.
- **History:** closed items, closed requirements, settled decisions by month; filter, search, restore.
- Buttons write files directly. The assistant handles notes and saves approved preferences.
