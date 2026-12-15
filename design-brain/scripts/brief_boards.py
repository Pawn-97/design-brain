"""Merge verified board reads while retaining every unverified board and its last successful time."""
import re
import os

import identity
from wb_index import parse_requirements
from wb_records import (
    ROOT, SOURCES, _cell, _now, _read, _set_field_text, _write, _ws_file,
    append_update, read_batch, workspace_lock,
)
from wb_roadmap import (
    _write_snapshot_locked, item_sources, parse_snapshot, roadmap_row_name, snapshot_read_at,
)


def _matches(row, names):
    if "assigned" in row:
        if not isinstance(row["assigned"], bool):
            raise ValueError("assigned must be true or false.")
        return row["assigned"]
    fields = row["columns"]
    if not names or "Designer" not in fields or "Design needed" not in fields:
        raise ValueError("Missing assignment fields. Supply assigned for a custom filter.")
    return fields["Design needed"].casefold() == "yes" and any(
        re.search(rf"(?<!\w){re.escape(name)}(?!\w)", fields["Designer"], re.I) for name in names)


def _input_rows(source, names):
    rows = source.get("rows")
    if not isinstance(rows, list):
        raise ValueError("Missing board rows.")
    out = {}
    for row in rows:
        cols = {_cell(k): _cell(v) for k, v in row["columns"].items()}
        name = cols.get("Name")
        if not name or name in out:
            raise ValueError("Missing or ambiguous board row name.")
        out[name] = (cols, _matches({**row, "columns": cols}, names))
    return out


def _apply(req, changes, stamp):
    path = _ws_file(req["folder"], "status.md")
    md = _read(path)
    for key, field in (("Owner", "Owner"), ("Month of Delivery", "Delivery month")):
        if key in changes:
            md, _ = _set_field_text(md, field, changes[key][1] or "—")
    summary = ", ".join(f"{k}: {a or '—'} → {b or '—'}" for k, (a, b) in changes.items()
                        if k in ("Owner", "Month of Delivery", "Designer", "Design needed", "Design Status"))
    if not summary:
        summary = "Changed fields: " + ", ".join(changes)
    line = f"- {stamp[:10]} · roadmap · {summary}"
    if line not in md.splitlines():
        md = append_update(md, line)
    if md != _read(path):
        _write(path, md)


def sync(data):
    from brief import digest, load, save
    with workspace_lock(), read_batch():
        state = load()
        meta = state.setdefault("boards", {})
        previous, _, _ = parse_snapshot()
        last = snapshot_read_at()
        stamp = _now()[1]
        names = [n for n in [identity.profile_name(ROOT)] + identity.profile_aliases(ROOT) if n]
        reqs = [r for r in parse_requirements(assets=False, archived=False) if r["folder"]]
        changes, gaps, reused, updates = [], [], [], []
        keep = [{"product_line": r["section"], "board": r["link"], "quarter": r["quarter"] or "Unscheduled",
                 "columns": r["columns"]} for r in previous]
        supplied = data["boards"]
        keys = [b["product"] for b in supplied]
        if not keys or len(set(keys)) != len(keys):
            raise ValueError("Provide one result per board product.")
        configured = {s["Product line"] for s in item_sources() if s.get("Board") not in ("—", "")}
        gaps.extend(sorted(configured - set(keys)))
        filters = digest([names, _read(SOURCES)])
        def signature(rows, product):
            return digest([filters, [[row["link"], row["quarter"], row["columns"]]
                                     for row in rows if row["section"] == product]])
        for source in supplied:
            product = _cell(source["product"])
            link = _cell(source.get("board", ""))
            prior = meta.get(product, {})
            version = _cell(source.get("version", ""))
            old = [row for row in keep if row["product_line"] == product]
            if source.get("status") == "unchanged":
                if (version and link and version == prior.get("version") and link == prior.get("board")
                        and prior.get("count") == len(old) and prior.get("digest") == signature(previous, product)):
                    prior["checked"] = stamp
                    reused.append(product)
                    continue
                gaps.append(product)
                continue
            if source.get("status") != "ok" or not link:
                gaps.append(product)
                continue
            try:
                parsed = _input_rows(source, names)
                if any(set(row["columns"]) - parsed[row["columns"]["Name"]][0].keys() - {"PRD", "Section"}
                       for row in old if row["columns"]["Name"] in parsed):
                    raise ValueError("Incomplete columns.")
            except (ValueError, KeyError, TypeError, AttributeError):
                gaps.append(product)
                continue
            before = {r["columns"]["Name"]: r["columns"] for r in old}
            keep = [row for row in keep if row["product_line"] != product]
            count = 0
            for name, (cols, mine) in parsed.items():
                if mine:
                    keep.append({"product_line": product, "board": link, "columns": cols})
                    count += 1
                matches = [r for r in reqs if (roadmap_row_name(r["roadmap"]) or r["name"]) == name
                           and (product == r["folder"].split(os.sep)[0] or link and link in r["roadmap"])]
                if name not in before:
                    if not mine:
                        continue
                    changes.append({"product": product, "name": name, "event": "assigned"})
                    if len(matches) == 1:
                        original = {"Month of Delivery": matches[0]["month"], "Owner": matches[0]["owner"]}
                        delta = {key: [v, cols[key]] for key, v in original.items() if cols.get(key) and v != cols[key]}
                        if delta:
                            updates.append((matches[0], delta))
                    continue
                diff = {k: [before[name].get(k, ""), v] for k, v in cols.items() if before[name].get(k, "") != v}
                if not diff and mine:
                    continue
                event = {"product": product, "name": name, "fields": diff, "event": "changed" if mine else "reassigned or no design"}
                if len(matches) == 1 and diff:
                    event["requirement"] = matches[0]["id"]
                    updates.append((matches[0], diff))
                changes.append(event)
            for missing in before.keys() - parsed.keys():
                changes.append({"product": product, "name": missing, "event": "missing, check assignment"})
            meta[product] = {"version": version, "board": link, "checked": stamp, "count": count}
        for req, diff in updates:
            _apply(req, diff, stamp)
        if len(set(keys) - set(gaps) - set(reused)):
            _write_snapshot_locked({"rows": keep}, (last or "—") if gaps else stamp,
                                   preserve_quarters=bool(gaps or reused))
            saved = parse_snapshot()[0]
            for product in set(keys) - set(gaps) - set(reused):
                meta[product]["digest"] = signature(saved, product)
        if meta:
            save(state)
        return {"changes": changes, "gaps": gaps, "reused": reused,
                "last_checked": {k: meta.get(k, {}).get("checked", last) for k in gaps}}
