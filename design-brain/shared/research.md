# Research execution record

Read the access context first. Write only execution evidence to the requirement's `research.md`. Put findings in Discovery or the existing decision, feedback or action records. Keep old exclusions and historical tracking logs intact.

    python3 "<plugin>/scripts/workbench.py" research-log --root . --requirement <ID> <<'JSON'
    {"checked_through": "2026-12-07 10:00",
     "status": [{"line": "B · Zoom assets", "source": "Chat", "status": "OK", "results": 14, "in_scope": 9, "tokens": 42000, "note": ""}]}
    JSON

Use the lines and statuses in `scripts/schema.py --json`. Include one row per source attempted or skipped and a brief reason for any gap. Count results from supplied or confirmed references as `in_scope`. Only record actual token usage, or label an estimate with `estimated: true`. Omit unknown numbers. Do not store raw content.

Supply `checked_through` in local time only for a complete Zoom search across all intended sources. Omit for a partial or narrower lookup. A failed source must be retried from the previous successful window. Other research lines do not advance Zoom coverage.
