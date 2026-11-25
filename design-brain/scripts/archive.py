#!/usr/bin/env python3
"""Move entries closed for more than 3 days into monthly archive files, so the main files hold only live work.

What moves (end date = the date on the entry's last "Update:" line):
- memory/open-items.md   Done / Not needed / Replied / Stopped waiting, ended > 3 days ago → memory/archive/YYYY-MM-open-items.md
- memory/decisions.md    Overturned, > 3 days ago → memory/archive/YYYY-MM-decisions.md
YYYY-MM is the month the entry ended. To confirm, Open, and live decisions never move.
status.md / decisions.md inside requirement folders never move.

The dashboard reads the archives too (History); touching an archived entry on the dashboard moves it back.

Usage: python3 <plugin>/scripts/archive.py [--root <workspace>]            move
       python3 <plugin>/scripts/archive.py [--root <workspace>] --dry-run  list what would move
"""
import os
import sys
from datetime import date, timedelta

if "--root" in sys.argv:
    os.environ["DESIGN_BRAIN_WORKSPACE"] = os.path.abspath(sys.argv[sys.argv.index("--root") + 1])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import workbench as wb  # noqa: E402

LABELS = {"open-items": ("items", "memory/open-items.md"), "decisions": ("decisions", "memory/decisions.md")}


def _old(d, cutoff):
    return bool(d) and d < cutoff


def _collect_blocks(path, head, pick):
    md = wb._read(path)
    out = []
    for m, s, e in wb._blocks(md, head):
        f, extra = wb._fields(md[s:e])
        d = pick(m, f, extra)
        if d:
            out.append((s, e, d[:7], md[s:e].strip("\n"), m.group(0)[3:].strip()))
    return md, out


def _remove(md, spans):
    for s, e in sorted(spans, reverse=True):
        md = wb._cut_block(md, s, e)
    return md


def _append_archive(name, month, texts):
    path = os.path.join(wb.ARCHIVE_DIRS[name], f"{month}-{name}.md")
    label, src = LABELS[name]
    body = wb._read(path)
    if not body:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        body = f"# {month} archive: {label}\n\nMoved here automatically from `{src}`. Format: rules/formats.md in the plugin.\n\n---\n"
    wb._write(path, body.rstrip("\n") + "\n\n" + "\n\n".join(texts) + "\n")
    return os.path.relpath(path, wb.ROOT)


def run(dry=False, today=None):
    with wb.workspace_lock():
        return _run(dry, today)


def _run(dry, today):
    today = today or date.today()
    cutoff = (today - timedelta(days=wb.ARCHIVE_DAYS)).isoformat()
    plan = []

    def item_end(m, f, extra):
        st = f.get("Status", wb.OPEN)
        d = wb._last_date(extra["Update"])
        return d if st not in (wb.OPEN, wb.PROPOSED) and _old(d, cutoff) else None
    md, hits = _collect_blocks(wb.ITEMS, wb.ITEM_HEAD, item_end)
    plan.append(("open-items", wb.ITEMS, _remove(md, [(s, e) for s, e, *_ in hits]), [h[2:] for h in hits]))

    def dec_end(m, f, extra):
        d = wb._last_date(extra["Update"]) or m.group(1)
        return d if wb.OVERTURNED in f.get("Status", "") and _old(d, cutoff) else None
    md, hits = _collect_blocks(wb.DECISIONS, wb.DECISION_HEAD, dec_end)
    plan.append(("decisions", wb.DECISIONS, _remove(md, [(s, e) for s, e, *_ in hits]), [h[2:] for h in hits]))

    total = sum(len(p[3]) for p in plan)
    if not total:
        print(f"Nothing to archive: nothing in the main files ended before {cutoff}")
        return 0
    for name, main, new_text, moved in plan:
        if not moved:
            continue
        months = {}
        for month, text, label in moved:
            months.setdefault(month, []).append((text, label))
        for month, rows in sorted(months.items()):
            dest = os.path.relpath(os.path.join(wb.ARCHIVE_DIRS[name], f"{month}-{name}.md"), wb.ROOT)
            if not dry:
                dest = _append_archive(name, month, [t for t, _ in rows])
            print(f"{'Would move' if dry else 'Moved'} {len(rows)} {LABELS[name][0]} → {dest}: " + "; ".join(l for _, l in rows))
        if not dry:
            wb._write(main, new_text)
    return total


if __name__ == "__main__":
    run(dry="--dry-run" in sys.argv)
