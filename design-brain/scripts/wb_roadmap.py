"""Read and write roadmap snapshots and board sources."""
import os
import re
from datetime import datetime
from urllib.parse import urlsplit
from schema import ITEM_SOURCE_COLUMNS, ROADMAP_ROW, SECTION_START, SNAPSHOT_QUARTERS, UNSCHEDULED
from wb_index import _clean_url
from wb_records import (
    SNAPSHOT, SOURCES, _cell, _clean, _read, _section, _strip_fences, _table_cells, _write,
    workspace_lock,
)


def _snapshot_row(cells, quarter, section, link):
    """One board row: the fields the dashboard uses, plus every column as written on the board."""
    return {"name": cells.get("Name", ""), "section": section or cells.get("Section", "") or "—",
            "month": cells.get("Month of Delivery", ""), "owner": cells.get("Owner", ""),
            "designer": cells.get("Designer", ""), "status": cells.get("Design Status", ""),
            "design_needed": cells.get("Design needed", ""), "prd": cells.get("PRD", ""),
            "quarter": quarter, "link": link, "columns": cells}


def parse_snapshot():
    """records/roadmap-snapshot.md → rows, quarter, source link.

    The single-roadmap layout (one - Source: and - Quarter: line, one table with a Section column) returns its
    quarter and link. The several-boards layout written by snapshot-write (## <quarter>, ### <product line> · <board
    link>) returns "" for both; each row then carries its own "quarter" and "link"."""
    md = _strip_fences(_read(SNAPSHOT))
    q = re.search(r"^- Quarter: ?(\d{4}-Q[1-4])", md, re.M)
    src = re.search(r"^- Source: ?(.+)$", md, re.M)
    legacy_quarter = q.group(1) if q else ""
    legacy_link = src.group(1).strip() if src else ""
    quarter, section, link = legacy_quarter, "", legacy_link
    rows, head = [], None
    for line in md.splitlines():
        group = re.match(r"^## (\d{4}-Q[1-4]|Unscheduled)\s*$", line)
        if group:
            quarter, section, link, head = ("" if group.group(1) == UNSCHEDULED else group.group(1)), "", "", None
            continue
        board = re.match(r"^### (.+?)(?: · (.+))?\s*$", line)
        if board:
            section, link, head = board.group(1).strip(), (board.group(2) or "").strip(), None
            continue
        if not line.startswith("|"):
            if line.strip():
                head = None
            continue
        if re.match(r"^\|[\s|:-]+\|$", line):
            continue
        cells = _table_cells(line)
        if head is None:
            head = cells
            continue
        row = dict(zip(head, cells))
        if row.get("Name"):
            rows.append(_snapshot_row(row, quarter, section, link if link not in ("", "—") else ""))
    return rows, legacy_quarter, legacy_link


def snapshot_read_at():
    m = re.search(r"^- Read at: ?(\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2})?)", _read(SNAPSHOT), re.M)
    return m.group(1) if m else ""


MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                      "dec"), 1)}


def _row_quarter(columns, today):
    """Quarter column, else Month of Delivery (a month name or number in the nearest year ahead, or YYYY-MM)."""
    q = (columns.get("Quarter") or "").strip()
    m = re.search(r"(\d{4})\s*-?\s*Q([1-4])", q, re.I)
    if m:
        return f"{m.group(1)}-Q{m.group(2)}"
    month = (columns.get("Month of Delivery") or "").strip().lower()
    ym = re.match(r"(\d{4})-(\d{1,2})$", month)
    if ym:
        year, number = int(ym.group(1)), int(ym.group(2))
    else:
        number = MONTHS.get(month[:3]) or (int(month) if month.isdigit() and 1 <= int(month) <= 12 else None)
        if not number:
            return UNSCHEDULED
        year = today.year + (1 if number < today.month - 3 else 0)
    if not 1 <= number <= 12:
        return UNSCHEDULED
    return f"{year}-Q{(number - 1) // 3 + 1}"


def write_snapshot(data, read_at=None):
    with workspace_lock():
        return _write_snapshot_locked(data, read_at)


def _write_snapshot_locked(data, read_at=None, *, preserve_quarters=False):
    """Overwrite the snapshot in the several-boards layout. Skills parse the boards; only this writes the file.

    data: {"rows": [{"product_line": "...", "board": "[Name](link)", "quarter": "2027-Q1" (optional),
                     "prd": "https://..." (optional), "columns": {"Name": ..., ...}}]}
    Returns {"rows": count, "quarters": [...]}."""
    if not isinstance(data, dict) or not isinstance(data.get("rows"), list):
        raise ValueError('Expected {"rows": [...]}.')
    groups = {}
    today = datetime.now().date()
    for raw in data["rows"]:
        if not isinstance(raw, dict) or not isinstance(raw.get("columns"), dict):
            raise ValueError("Each row needs a columns object.")
        columns = {_cell(k): _cell(v) for k, v in raw["columns"].items() if _cell(k)}
        if not columns.get("Name"):
            continue
        if raw.get("prd"):
            columns["PRD"] = _cell(raw["prd"])
        quarter = _cell(raw.get("quarter")) or _row_quarter(columns, today)
        if quarter != UNSCHEDULED and not re.fullmatch(r"\d{4}-Q[1-4]", quarter):
            raise ValueError(f"Invalid quarter: {quarter}")
        product = _cell(raw.get("product_line")) or "—"
        board = _cell(raw.get("board")) or "—"
        groups.setdefault(quarter, {}).setdefault((product, board), []).append(columns)
    dated = sorted((q for q in groups if q != UNSCHEDULED), reverse=True)
    if not preserve_quarters:
        dated = dated[:SNAPSHOT_QUARTERS]
    keep = dated + ([UNSCHEDULED] if UNSCHEDULED in groups else [])
    stamp = _cell(read_at) or datetime.now().strftime("%Y-%m-%d %H:%M")
    out = ["# Roadmap snapshot", "",
           "Rows on my requirement boards assigned to me, grouped by quarter. Written by `workbench.py snapshot-write`; "
           "do not edit by hand. Format: `<plugin>/rules/formats.md`.", "", f"- Read at: {stamp}", ""]
    count = 0
    for quarter in keep:
        out += [f"## {quarter}", ""]
        for (product, board), rows in groups[quarter].items():
            head = []
            for row in rows:
                head += [k for k in row if k not in head and k != "PRD"]
            if any("PRD" in row for row in rows):
                head.append("PRD")
            out += [f"### {product} · {board}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
            out += ["| " + " | ".join(row.get(k, "") for k in head) + " |" for row in rows]
            out.append("")
            count += len(rows)
    os.makedirs(os.path.dirname(SNAPSHOT), exist_ok=True)
    _write(SNAPSHOT, "\n".join(out).rstrip("\n") + "\n")
    return {"rows": count, "quarters": keep}


def board_row(req, rows=None):
    """The snapshot row this requirement is bound to (Roadmap "· Row: <name>"), or None."""
    name = roadmap_row_name(req.get("roadmap", ""))
    if not name:
        return None
    if rows is None:
        rows, _, _ = parse_snapshot()
    matches = [r for r in rows if r["name"] == name]
    if len(matches) > 1:
        matches = [r for r in matches if r["link"] and r["link"] in req["roadmap"]]
    return matches[0] if len(matches) == 1 else None


def item_sources(text=None):
    """Rows of the ## Item sources table, as dicts keyed by ITEM_SOURCE_COLUMNS. [] when the table is absent."""
    rows, head = [], None
    for line in _section(_read(SOURCES) if text is None else text, "Item sources").splitlines():
        if not line.startswith("|") or re.match(r"^\|[\s|:-]+\|$", line):
            continue
        cells = _table_cells(line)
        if head is None:
            head = cells
            continue
        row = dict(zip(head, cells))
        if row.get("Product line"):
            rows.append({k: row.get(k, "") or "—" for k in ITEM_SOURCE_COLUMNS})
    return rows


def _write_item_sources(md, rows):
    table = ["| " + " | ".join(ITEM_SOURCE_COLUMNS) + " |", "|" + "---|" * len(ITEM_SOURCE_COLUMNS)]
    table += ["| " + " | ".join(_cell(r.get(c)) or "—" for c in ITEM_SOURCE_COLUMNS) + " |" for r in rows]
    m = re.search(r"^## Item sources[ \t]*\n", md, re.M)
    if not m:
        return md.rstrip("\n") + "\n\n## Item sources\n\n" + "\n".join(table) + "\n"
    nxt = SECTION_START.search(md, m.end())
    end = nxt.start() if nxt else len(md)
    lines = md[m.end():end].split("\n")
    first = next((i for i, l in enumerate(lines) if l.startswith("|")), None)
    if first is None:
        body = "\n".join(lines).rstrip("\n") + "\n\n" + "\n".join(table) + "\n\n"
    else:
        last = first
        while last + 1 < len(lines) and lines[last + 1].startswith("|"):
            last += 1
        lines[first:last + 1] = table
        body = "\n".join(lines)
    return md[:m.end()] + body + md[end:]


def change_item_source(action, product, board="", slug="", file_id=""):
    """Add, edit (board link, slug, fileId), or remove one row of the Item sources table. Returns the rows."""
    if action not in ("add", "set", "remove"):
        raise ValueError("Unknown action.")
    product = _clean(product, 60)
    if not PRODUCT_NAME.fullmatch(product or ""):
        raise ValueError("Product line: letters, numbers, spaces, and - & + . only.")
    if board:
        board = _clean_url(board)
        host = (urlsplit(board).hostname or "").lower()
        if urlsplit(board).scheme != "https" or not (host == "zoom.us" or host.endswith(".zoom.us")):
            raise ValueError("A requirement board is a Zoom Doc: give its https://docs.zoom.us/... link.")
    if slug and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,59}|pending", slug):
        raise ValueError("Slug: lowercase letters, numbers, and hyphens only.")
    if file_id and not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", file_id):
        raise ValueError("fileId: letters, numbers, - and _ only.")
    with workspace_lock():
        md = _read(SOURCES)
        if not md:
            raise ValueError("personal/sources.md is missing; run onboarding first.")
        rows = item_sources(md)
        found = next((r for r in rows if r["Product line"].lower() == product.lower()), None)
        if action == "add":
            if found:
                raise ValueError("This product line is already in the table.")
            rows.append({"Product line": product, "Slug": slug or "pending",
                         "Board": f"[{product} board]({board})" if board else "—", "fileId": file_id or "—",
                         "Folder": product, "Filter": "default"})
        elif not found:
            raise ValueError("Can't find this product line in the Item sources table.")
        elif action == "remove":
            rows.remove(found)
        else:
            if board:
                found["Board"], found["fileId"] = f"[{product} board]({board})", "—"
            if slug:
                found["Slug"] = slug
            if file_id:
                found["fileId"] = file_id
        _write(SOURCES, _write_item_sources(md, rows).rstrip("\n") + "\n")
        return rows


def roadmap_row_name(roadmap):
    """The roadmap row a card was created from: the "· Row: <name>" part of its Roadmap line, else ""."""
    m = ROADMAP_ROW.search(roadmap or "")
    return m.group(1) if m else ""


def _roadmap_value(row, link):
    """Roadmap line for a card made from a snapshot row. The row name stays even if the card is renamed."""
    section = f" · {row['section']}" if row.get("section") not in (None, "", "—") else ""
    return f"{link or '—'}{section} · Row: {row['name']}"


def norm_name(name):
    """For comparing requirement names: drop [O421]-style tags and punctuation."""
    s = re.sub(r"\[[^\]]*\]", " ", name).lower()
    return re.sub(r"[^a-z0-9一-鿿]+", "", s)


PRODUCT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 &+.-]{0,59}")


def _roadmap_row(name):
    """The roadmap snapshot row for this requirement name (exact, else same normalized name), the quarter, the link."""
    rows, quarter, link = parse_snapshot()
    row = next((r for r in rows if r["name"] == name), None) \
        or next((r for r in rows if norm_name(r["name"]) and norm_name(r["name"]) == norm_name(name)), None)
    if row:   # the several-boards layout keeps quarter and link per row
        quarter, link = row["quarter"] or quarter, row["link"] or link
    return row, quarter, link
