---
name: message-draft
description: Find the Zoom chat messages the designer really hasn't answered, understand the context, and draft replies in their voice for them to send. Use when the user says "what messages haven't I answered", "help me reply to xx", "draft a reply", or "message drafts". Never sends anything.
---

# Message drafts

Goal: the designer opens the draft, changes a word or two, and sends it. Every fact in it has been checked; it makes no promises for them.

**Never send a message for the designer.** Drafts only.

If no session-start note appeared, run `python3 "<plugin>/scripts/workspace.py" check --root .` first.

Read first:

- `<plugin>/rules/operating-principles.md` and `<plugin>/rules/record-keeping.md`
- `personal/profile.md` (timezone, language), `personal/team.md` (who the person is, their timezone, which language they use)
  `team.md` starts empty; onboarding doesn't ask about the team. When a person who matters here isn't in it, look them up in Zoom first; if their role, timezone, or language is still unclear and it changes the result, ask the designer, then add what they confirm to the main table.
- requirement records and decision records: requirements and settled matters the reply touches
- `memory/preferences.md` (including notes on the designer's writing voice)
- `memory/open-items.md`: `Open` R entries are candidates too; closed ones need no draft

**Handle dashboard notes first** (`record-keeping.md` → Pending Dashboard Notes).

If the Zoom tools are not available in this session, say so and tell the designer to connect the Zoom connector in their AI tool's settings; they can paste the message instead.

## 1. Find messages to answer

- For a supplied message use the provided context first. Look up a specific conversation only within authorized scope when needed. Do not scan for unanswered messages on a direct writing request.
- "What haven't I answered": `ask` (datasource `zoom_chat_message`, `user_context.timezone` = the designer's timezone) for the last week's @-mentions, direct questions, and channel posts clearly waiting for them.

**Ask's "unanswered" is unreliable; check every one.** For each candidate, use `ask` again to pull the conversation before and after it in order, and see whether the designer:

- already replied in the same chat;
- handled it elsewhere (another chat, a meeting, e.g. posted an updated Figma);
- was only cc'd, or it is a notice or poll that needs no reply.

No draft for these; say in one line why each was skipped.

## 2. Work out what to say

For each message that needs a reply:

- What the person actually wants: an answer, a design, a date, or a meeting.
- Check the facts: how far the related requirement has come (read only), settled decisions in the decision records, product facts via `zoom-technical-library` with a link.
- Facts you can't confirm stay out of the draft; flag them next to it as "for you to confirm".

## 3. Write the draft

**In the designer's voice.** Learn it from `memory/preferences.md` and from their own recent messages in the same chats:

- Use the language the other person uses with them (`personal/team.md`); match the designer's usual length, tone, and mix of terms.
- Give concrete values and links when suggesting changes.
- @-mention the person; cc others when needed.
- No long pleasantries or filler openings.

**No promises for them:** delivery dates, whether to take something on, which option to pick are theirs to decide. Use placeholders like `[date]`, `[pick A / B]` and say next to the draft what they need to decide.

Two versions are fine, e.g. "take it on" and "clarify scope first".

## 4. Output

For one reply, lead with copyable text in chat. Put uncertainties outside it. Say it was not saved and stop unless filing was requested. No record or dashboard writes for chat-only drafts.

For batches or requested filing, save `outputs/YYYY-MM-DD-message-draft.md` or a fresh `outputs/YYYY-MM-DD-message-draft-<slug>.md`. Never overwrite an existing batch without an explicit replacement request. Link the actual saved file. Example:

```markdown
# Message drafts · Nov 12
> Generated 16:00 · checked N candidates, M need a reply

## 1. Name · chat "…" · Nov 10 05:02 (R-005)
**What they want:** one line
**Background:** two or three lines, with the [message link](…) and related workspace files
**For you to decide:** …

> Draft text (ready to copy)

## Skipped
- who · where · why no reply is needed
```

In the conversation, list each draft's recipient and gist in one line, and link the file.

## 5. Finish

- Send nothing. Leave Zoom untouched. Apply only the in-scope record updates below.
- **Sync `memory/open-items.md`** (per `record-keeping.md`): each draft has an R (add via `workbench.py item add --kind reply --type "To reply" --via "message draft"` if missing), and the draft's heading carries the id. If checking shows the designer already replied, mark it `Done` via `workbench.py item update --status Done --via "message draft"` with the evidence and link in `--note`/`--summary`. A written draft is not a reply: keep it `Open` until they send it and close it on the dashboard.
- New waits or requirement changes found along the way: same rules.
- If the designer edits a draft's tone or says "that doesn't sound like me", ask before saving it via `python3 "<plugin>/scripts/workbench.py" preference add --root . --section voice --text "<their preference>"`.
- **Regenerate the dashboard:** `python3 "<plugin>/scripts/build-dashboard.py" --root .`.
