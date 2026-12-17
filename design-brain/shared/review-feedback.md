# Review Feedback

Capture unresolved design concerns/suggestions per requirement in the designer's language with direct source links. Exclude raw transcripts, customer PII, settled decisions, and committed action items.

1. Inspect existing feedback & attached Figma files:
   `python3 "<plugin>/scripts/workbench.py" feedback --root . --requirement <ID>`
2. Deduplicate against existing summaries/links, then batch-import new items (they show as `New`) via stdin JSON array:
   `python3 "<plugin>/scripts/workbench.py" feedback --root . --requirement <ID> --import`
   Row shape: `{"source_type": "Figma comment|Meeting|Chat|AI review|Prototype pin", "source": "<url or review-lofi.md#round-N or prototype-*/index.html#pin-N… as exported by the review controls>", "summary": "<short paraphrase>"}` (include `"thread_id"` for Figma comments).
3. **Only the designer sets outcomes.** After explicit confirmation:
   `python3 "<plugin>/scripts/workbench.py" feedback --root . --requirement <ID> --resolve FB-001 --outcome "Changed|Won't change|To discuss" --detail "<version or reason>"`
   `Changed` requires a prototype label and [current linked verification](behavior-checks.md#closing-a-tracked-change) on that stage. Use Apply changes for automatic labels or custom labels with explicit stages. `Won't change` requires a reason.
4. For batch-applying decisions + feedback into a prototype, use `workbench.py pending-changes`. Rebuild with `build-dashboard.py` after writes.

## Optional evidence for personal preferences

Only when the designer has already explained a final choice and its reason, attach that evidence to resolved feedback. Never ask extra questions solely to collect preferences. Keep the record brief and omit sensitive content. Send JSON to `workbench.py feedback --root . --requirement <ID> --evidence FB-001` on stdin.

    {"kind":"personal","topic":"Confirmation","context":"Permanent deletion","choice":"Keep confirmation","reason":"Prevent loss","event":"decision-link-or-stable-event-key"}

Use the actual retained direction. When a proposal was rejected, use the confirmed reason and what the designer chose to keep. Reuse one event key across meeting, chat and feedback references to the same choice. Preserve different situations, directions and reasons. Reuse normalized wording only when the meaning is clear. Team rules and one-off exceptions use `team` or `exception`. Omit uncertain cases. Never treat a version label alone as a reason.

Only suggest a rule from `workbench.py design-taste --root .` results. Show its context, reasoning and supporting examples across requirements. Ask once before saving the exact approved wording with `design-taste --accept <IDs> --rule "<approved rule>"`. Nothing is saved to personal taste on silence or disagreement.
