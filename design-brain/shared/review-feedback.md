# Review Feedback

Capture unresolved design concerns/suggestions per requirement in the designer's language with direct source links. Exclude raw transcripts, customer PII, settled decisions, and committed action items.

1. Inspect existing feedback & attached Figma files:
   `python3 "<plugin>/scripts/workbench.py" feedback --root . --requirement <ID>`
2. Deduplicate against existing summaries/links, then batch-import new items (they show as `New`) via stdin JSON array:
   `python3 "<plugin>/scripts/workbench.py" feedback --root . --requirement <ID> --import`
   Row shape: `{"source_type": "Figma comment|Meeting|Chat|AI review|Prototype pin", "source": "<url or review-lofi.md#round-N or prototype-*/index.html#pin-N… as exported by the review controls>", "summary": "<short paraphrase>"}` (include `"thread_id"` for Figma comments).
3. **Only the designer sets outcomes.** After explicit confirmation:
   `python3 "<plugin>/scripts/workbench.py" feedback --root . --requirement <ID> --resolve FB-001 --outcome "Changed|Won't change|To discuss" --detail "<version or reason>"`
   (`Changed` requires prototype version; `Won't change` requires reason.)
4. For batch-applying decisions + feedback into a prototype, use `workbench.py pending-changes`. Rebuild with `build-dashboard.py` after writes.
