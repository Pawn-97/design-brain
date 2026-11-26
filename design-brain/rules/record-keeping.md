# Record-keeping rules

Every skill that writes items (`memory/open-items.md`), decisions (a requirement's `decisions.md`, `memory/decisions.md`), or requirement status (a requirement's `status.md`) decides by these rules. Fields and layout: `formats.md`.

"The designer" is the person in `personal/profile.md`.

## 1. Who decides

- **The designer decides status.** What they do on the dashboard (change a status, confirm / discard, drag a card, Start, add an item) is written straight to the files by the local server, with `- Update: date · dashboard · …`. That is final; the AI never reverts it. When evidence contradicts it, say so in the conversation.
- The AI changes a status only with evidence, and puts the evidence (link or file path) on that entry's `Update:` line.
- **The designer drags requirement cards.** The AI sets Column only when it creates a requirement. When evidence says a card should move (the person replied, the design was handed off), suggest it in the conversation or in Today.
- **Treat Delivered and Closed requirements as done**, even if the files in the folder stop at low fidelity (the designer often finishes in Figma). Don't suggest moving them back because files are few or discussion is newer than the files. Only a new, explicit request (someone changes the requirement, asks for a design change) gets a `To confirm` item on that requirement.

## 2. Count only what you are sure of

- **Sure → `Open`:** someone clearly @-mentioned or asked the designer, and the context confirms they have not answered; a meeting summary lists it as the designer's action item and the transcript agrees; someone clearly said "I'll send it to <designer> / to design" (W); the transcript shows it was handed to the designer and they agreed.
- **Everything else → `To confirm`:** conclusions from Zoom's Ask, AI notes saying the designer "will do it", waits you infer, discussions that may have moved. Say in Note what you are unsure about. `To confirm` items appear in My items on the dashboard, where the designer confirms or discards them.
- If you later find evidence for a `To confirm` item, don't confirm it for them: add the evidence to Note and leave it for them.

## 3. What counts as what

Record only what involves the designer: requirements they design, things they need to help with, or design conventions the whole team follows. Other designers' work in their own areas is not recorded. Keep only what is needed; don't copy meeting notes.

- **R (to do):** what the designer agreed to do ("I'll… / I'll tell him / let me look", action items assigned to them), and things someone is clearly waiting for them to answer.
- **W (waiting):** someone promised the designer something (a doc, a conclusion, data, a confirmation) that their design depends on. Say who, what, and when they said they would deliver (leave out if not said).
- **Decision:** only what is **settled**: the summary or notes say decided / agreed / confirmed, or someone with authority decided and nobody objected. "Suggest", "could consider", "discuss next time" are not decisions: if they affect the design, list them in the conversation as "not settled"; if someone asked the designer to follow up, write an R. If you can't tell whether it is settled, ask.
- **Review feedback:** an unresolved review suggestion or concern about a specific requirement. Meeting follow-up, Discovery's discussion check, prototype review, and on-demand Figma sync record it as `To confirm` with `<plugin>/shared/review-feedback.md`. The designer confirms the outcome. A confirmed feedback outcome has its own entry format in the requirement's `decisions.md`.
- **Requirement change:** scope changed, delivery date changed, owner changed, a blocker cleared or appeared.

## 4. Which requirement it belongs to

- **Requirement records** = every `status.md` under `workspaces/` (skipping archive folders). Match by the fixed ID or the exact title when reading an older link. Use the ID in `Requirement` whenever the record has one. Leave the ID unchanged when editing `status.md`.
- For an item without a unique match, write `—` (a loose item) and mark Note "(unsure)".
- A decision that belongs to a requirement goes in that folder's `decisions.md` (create it with the header in `formats.md` if missing). The folder establishes the link even when `Requirement` is omitted. Cross-requirement or team-wide conventions go in `memory/decisions.md`.
- **design-brain also writes a requirement's `decisions.md`** for settled constraints it found in Zoom during Discovery, and only after the designer confirms `discovery.md` (Pause 1) or agrees after a new-discussion check. It uses the section 3 test for a decision and the section 6 checks, with `design-brain discovery` as the source on the `Update:` line. Unsettled review feedback goes through the feedback import command.
- A full morning brief runs the backfill command to assign missing IDs and convert existing links it can match. Keep older links that need review until the designer clarifies them.

## 5. When to create a requirement folder

- A requirement newly assigned on the roadmap only updates the roadmap snapshot; no folder. The dashboard lists it under "Assigned to you on the roadmap, not started".
- **When a skill creates a card based on the roadmap**, check that the roadmap assigns it to the designer and marks design as needed (see `personal/sources.md`). The designer can also start a requirement directly in the conversation or through **New requirement** on the dashboard.
- For qualifying roadmap work, create the folder when any of these happens:
  - the first item or decision attached to it appears;
  - there is a status worth recording (the PM stated scope or a date);
  - the designer says in the conversation that they are starting it. (Start on the dashboard creates it directly; no AI needed.)
- **Look for an existing folder first** under `workspaces/` (folder name, `INPUT.md`, `discovery.md`). If one matches, add `status.md` there; if unsure, ask.
- **Where** depends on the quarter. Use `workspaces/<product line>/<quarter>/<short-name>/` with a quarter or `workspaces/<product line>/<short-name>/` without one. For roadmap work, use the snapshot title and use its Section and Quarter when available.
- **How** to create a folder from a skill. Run `python3 "<plugin>/scripts/workbench.py" new --root . --name "<requirement name>" --product "<product line>"`. Optional flags include `--quarter <YYYY-QN>`, `--slug <short-name>`, `--column`, `--source`, and `--via`. The command writes the fixed ID and fills Delivery month, Owner, and Roadmap when the title matches the snapshot. **New requirement** and **Start** use the same creation code, which refuses a second card for the same title. Add `decisions.md` when there is a decision.
- When the designer starts a requirement in the conversation, design-brain creates the card in `In progress`; off the roadmap, it asks for the quarter first (current quarter if they don't know). The dashboard's **New requirement** leaves the quarter optional. When the morning brief finds an older folder without `status.md`, match it to the snapshot and run the command with the existing product line and folder name as `--slug`. Pass its quarter, or `--quarter ""` if the folder sits directly under the product line. If the match is unclear or a requirement has two folders, ask in Today before changing them.

## 6. Check before writing

- **One thing, one entry.** Search `open-items.md` (and `memory/archive/` if it may be older). If it exists, don't add another: rewrite Note to the latest situation and append `- Update:`. If the same meeting or message link is already in a Source, it was already processed; add only what is new.
- **Change one entry, update the related ones, keep the dashboard consistent.** After any new information lands on one entry (including what the designer says in the conversation), search for the people, meeting, requirement, and IDs in `memory/today.md` (IDs and wording it quotes), other entries in `open-items.md`, and the requirement's `status.md` and `decisions.md`. Update them all to the latest, each with an `Update:` line. Don't wait to be reminded.
- **Does the new information close an existing item?** Look at `Open` and `To confirm` entries on the same requirement or whose Note mentions the same meeting or people.
  - Clearly settled: R → `Done` or `Not needed`; W → `Replied`; `Update:` line with the link. If the reply asks the designer for something new, add a new R.
  - Progress but not settled: rewrite Note, append `- Update:`.
- **Is the decision in the design yet?** Search `ux-flow.md` and the prototypes in the requirement folder for relevant terms, then read the matching sections. Record "In design / Not in design yet / Unconfirmed".
- **Does the decision answer a waiting question?** Check `questionnaire-*.md` in the folder; if the decision answers an empty question, say which one in Impact and remind the designer to fill it in.
- **Overturning:** compare with older decisions on the same requirement. Set the old entry's Status to `Overturned (overturned by the YYYY-MM-DD decision)`. Never delete it.
- **Duplicate decision:** don't add it again; add new details to the original entry with a date.
- **Requirement changed:** first append a line under Updates in `status.md` (one event per line, see `formats.md`), then rewrite Current situation as one or two sentences about now. Don't change Column (section 1).
- **A link to the requirement's design work** (its Figma file, PRD, Jira ticket, or spec doc) seen in a message, meeting, or the conversation: if the requirement's Assets section doesn't have it, add it with `workbench.py link` (`formats.md`, Assets). Use the document's own title. Only links that are clearly this requirement's; ask when unsure.

## 7. Notes the designer wrote on the dashboard

Dashboard notes are stored on the entry: `- Supplement: date · dashboard · text (pending AI)`. **Every skill handles them first**; also when the designer says "process the dashboard notes".

1. Run this from the workspace root to list each matching line and its file path and line number.

   ```bash
   python3 "<plugin>/scripts/workspace.py" pending-notes --root .
   ```

2. Understand what they added and sync it to the related records: that entry's Note (rewrite, don't just append) or status, the requirement's Current situation, decisions; new waits or to-dos in the note become new entries per section 3. Date every change; the source is "dashboard note".
3. What they wrote is their account; don't verify it in Zoom. If it contradicts what you saw in Zoom, record both, mark "(unsure)", and ask in the conversation.
4. If you can't understand it or don't know where it goes, leave ` (pending AI)` and ask.
5. When done: change ` (pending AI)` to ` (processed)` and append `- Update: date · dashboard note · what was done`. Tell the designer in one or two sentences what changed.

## 8. After writing

- Mark uncertain relations "(unsure)"; never write them as fact.
- Every change carries a date and a source.
- When all records are written, regenerate the dashboard: `python3 "<plugin>/scripts/build-dashboard.py" --root "<workspace>"`. If it fails, say why in the conversation.
- If the command lists unrecognized field names, change each listed line to the English field name from `formats.md` (keep the text after it), then run it again. You are done only when it lists none in the files you wrote.
