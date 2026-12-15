# Recheck open records

Use the returned recheck list. Add records about people, meetings and requirements active in new evidence through `brief.py lookup --root . --query "<topic, ID or link>"`. Include fresh activity even on a recently checked item. Keep only open or To confirm items and unconfirmed or unapplied decisions. Deduplicate by ID. Prefer `D-NNN` for decisions.

- **What to look for,** from Last checked (else First seen) to now:
  - **R:** did the designer reply or send something in the related chats (`ask` by person and topic)? Did the related workspace files change? Did the other person follow up, or say it's no longer needed?
  - **W:** did they reply? Was the related meeting held, and what was decided? Was the promised doc updated?
  - **Decision:** search the requirement folder for relevant terms to see whether the design reflects it. Did a later meeting or discussion overturn it?
  - Always read the surrounding context, not just Ask's one-line conclusion.
- **Then:** update per `record-keeping.md` → Cross-Record Consistency (`workbench.py item update` / `decision update` for progress or settled status; evidence on `--summary`). Unsure whether it is settled → don't change status; say in Note what you saw, marked "(unsure)". No activity → don't touch Note.
- Set `- Last checked:` to now on each fully checked entry via `workbench.py item check --root . --ids <IDs> --via "morning brief"` (and `workbench.py decision update --root . --id "<id>" --checked --via "morning brief"` for checked decisions).
- Entries stuck a long time (flagged red, waiting 5+ workdays) with no activity: consider a line in Today, e.g. suggest a nudge.
