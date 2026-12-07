# Requirement review feedback

Record a short paraphrase of each design concern, suggestion, or unresolved choice, in the designer's language and with its source. Leave out raw transcripts, customer personal information, and duplicated feedback. Keep settled team decisions in the normal decision format and action items in the items list. In a meeting or chat, a request for a design change that still needs review belongs here; a commitment already assigned to the designer follows the normal item rules.

Find the unique requirement by its ID or exact title. List the attached Figma files and existing feedback from the workspace root:

```bash
python3 "<plugin>/scripts/workbench.py" feedback --root . --requirement req-2611-01
```

Compare new feedback with the displayed existing summaries and source links. For the same point, reuse the existing entry rather than paraphrasing it into a second entry. Batch new rows through the same command with `--import`, passing a JSON array on stdin. Use a quoted here-document or redirect from a temporary JSON file so comment text stays data. Example row shapes:

```json
[
  {"source_type":"Figma comment","source":"https://www.figma.com/file/ABC123#3456","thread_id":"3456","summary":"Clarify when the date becomes required."},
  {"source_type":"Meeting","source":"https://example.com/meeting-summary","summary":"Should the review view start with the queue filter collapsed?"},
  {"source_type":"Chat","source":"https://example.com/message","summary":"Consider showing the sampling percentage next to the rule name."},
  {"source_type":"AI review","source":"review-lofi.md#round-2","summary":"The confirmation view does not show what will change."},
  {"source_type":"Prototype pin","source":"prototype-lofi/index.html#pin-1","summary":"[Empty state] Add a shortcut to import sample rules."}
]
```

Figma sync uses the root comment's `id` as `thread_id` and its returned `url` as `source`. The linked file and thread ID deduplicate repeated syncs. For meetings, chats, AI reviews, and prototype pins, use the original source and reuse the summary for exact repeats. AI review sources refer to the saved round in `review-lofi.md`; prototype pin sources use `prototype-lofi/index.html#pin-N` or `prototype-hifi/index.html#pin-N`. Import makes feedback visible as `To confirm`. It leaves any existing local outcome in place, including when a Figma thread is still open elsewhere.

Only the designer decides the outcome. In conversation, after explicit confirmation, use `--resolve FB-001 --outcome "Won't change" --detail "<their reason>"` on the feedback command. The same outcomes are available in the requirement details. `Changed` requires the prototype version containing the change, `Won't change` requires the reason, and `To discuss` accepts an optional note. Never infer an outcome merely because a prototype was edited or a source thread was resolved. When applying confirmed feedback together with `Not in design yet` decisions into a prototype, use `python3 "<plugin>/scripts/workbench.py" pending-changes --root . --requirement <ID>` to preview all pending items and `--apply-decisions` / `--apply-feedback` with `--version "<prototype version>"` to settle them in batch. Regenerate with `python3 "<plugin>/scripts/build-dashboard.py" --root .` after changes.
