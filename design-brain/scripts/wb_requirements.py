"""Create, move, link, export and repair requirements."""
import os
from contextlib import suppress
import re
import zipfile
from urllib.parse import unquote, urlsplit
from review_files import package_reviews
from schema import (
    ASSETS_HEAD, ASSET_LINK, CLOSED, COLUMNS, DECISION_HEAD, FIELD, IN_PROGRESS, ITEM_HEAD, LINK_KINDS,
    LINK_STAGES, REQUIREMENT_FIELD, REQUIREMENT_ID, SECTION_START,
)
from wb_index import (
    _clean_url, _decision_files, _folder_requirement, link_kind, parse_decisions, parse_requirements,
    resolve_requirement,
)
from wb_records import (
    ITEMS, ROOT, WORKSPACE, _blocks, _clean, _now, _read, _set_field_text, _skip_dir, _strip_fences,
    _write, _ws_file, append_update, archives, workspace_folder_path, workspace_lock,
)
from wb_roadmap import PRODUCT_NAME, _roadmap_row, _roadmap_value, parse_snapshot, roadmap_row_name


def move(req_id, column):
    """Drag a requirement card to another column: change Column and add an Updates line."""
    if column not in COLUMNS:
        raise ValueError("Unknown column.")
    today, _ = _now()
    with workspace_lock():
        matches = [r for r in parse_requirements()
                   if r["id"] == req_id or (r["folder"] and "ws:" + r["folder"] == req_id)]
        if len(matches) != 1:
            raise ValueError("Can't find this requirement. The file may have just changed; refresh and try again.")
        req = matches[0]
        if req["column"] == column:
            return
        if not req["folder"]:
            raise ValueError("This requirement is archived and has no folder; it can't be moved.")
        path = _ws_file(req["folder"], "status.md")
        md = _read(path)
        md, old = _set_field_text(md, "Column", column)
        line = f"- {today} · dashboard · Column: {old} → {column}"
        _write(path, append_update(md, line))


def set_quarter(requirement, quarter):
    """Update the card in place. The folder is an address, not a scheduling field."""
    if not isinstance(quarter, str) or not re.fullmatch(r"[0-9]{4}-Q[1-4]", quarter):
        raise ValueError("Write the quarter like 2027-Q1.")
    with workspace_lock():
        req = _folder_requirement(requirement)
        if req["quarter"] != quarter:
            path = _ws_file(req["folder"], "status.md")
            md, _ = _set_field_text(_read(path), "Quarter", quarter)
            today, _ = _now()
            update = f"- {today} · conversation · Quarter: {req['quarter'] or '—'} → {quarter}"
            _write(path, append_update(md, update))
        return req["folder"]


def _product_of(folder):
    if not folder:
        return ""
    return folder.replace("\\", "/").split("/", 1)[0]


def sibling_requirements(requirement=None, product=None):
    """List other active (non-Closed) requirements under the same product line."""
    with workspace_lock():
        requirements = parse_requirements()
        decisions = parse_decisions(requirements)
        exclude_id = None
        if requirement:
            req = _folder_requirement(requirement, requirements)
            exclude_id = req["id"]
            product = product or _product_of(req["folder"])
        product = _clean(product or "", 60)
        if not product:
            raise ValueError("Pass --requirement or --product to list sibling requirements.")
        siblings = []
        for r in requirements:
            if not r["folder"] or r["column"] == CLOSED or r["id"] == exclude_id:
                continue
            if _product_of(r["folder"]).casefold() != product.casefold():
                continue
            open_dec_count = sum(
                1 for d in decisions
                if d["open"] and (
                    d["src"] == r["folder"]
                    or (d["src"] == "memory" and (resolve_requirement(d["requirement"], requirements, legacy_decision=True) or {}).get("id") == r["id"])
                )
            )
            siblings.append({
                "id": r["id"],
                "name": r["name"],
                "column": r["column"],
                "month": r["month"],
                "folder": f"workspaces/{r['folder']}",
                "situation": r["situation"],
                "files": [f["label"] or f["path"].rsplit("/", 1)[-1] for f in r["files"]],
                "links": [{"kind": l["kind"], "title": l["title"], "url": l["url"]} for l in r["links"]],
                "open_decisions": open_dec_count,
            })
        return {"product": product, "requirement": exclude_id, "siblings": siblings}


def export_requirement(requirement, output_path=""):
    """Export one requirement folder as a clean offline handover zip (no personal/memory/records files)."""
    with workspace_lock():
        req = _folder_requirement(requirement)
        folder = workspace_folder_path(req["folder"])
        slug = os.path.basename(folder)
        today, _ = _now()
        if output_path:
            out = os.path.abspath(output_path) if os.path.isabs(output_path) else os.path.abspath(os.path.join(ROOT, output_path))
        else:
            out = os.path.join(ROOT, "outputs", f"{today}-export-{slug}.zip")
        if not out.lower().endswith(".zip"):
            out += ".zip"

        included = []
        for dirpath, dirnames, filenames in os.walk(folder):
            dirnames[:] = sorted(d for d in dirnames if not _skip_dir(d) and d != "__pycache__")
            for fn in sorted(filenames):
                if fn.startswith(".") or fn.endswith((".pyc", ".tmp")):
                    continue
                full = os.path.join(dirpath, fn)
                if os.path.islink(full) or not os.path.isfile(full):
                    continue
                rel = os.path.relpath(full, folder).replace(os.sep, "/")
                included.append((full, rel))

        extras, rewrites = package_reviews(ROOT, folder, included)
        included.extend(extras)
        links_md = "\n".join(f"- {l['kind']}: [{l['title']}]({l['url']})" for l in req["links"]) or "- None recorded"
        files_md = "\n".join(f"- `{rel}`" for _, rel in included) or "- (no files)"
        readme = (
            f"# Handover: {req['name']}\n\n"
            f"- Exported: {today}\n"
            f"- Requirement ID: {req['record_id'] or req['id']}\n"
            f"- Column: {req['column']}\n"
            f"- Delivery month: {req['month'] or '—'}\n"
            f"- Owner: {req['owner'] or '—'}\n\n"
            "## External links\n\n"
            f"{links_md}\n\n"
            "## Included files\n\n"
            f"{files_md}\n\n"
            "---\n"
            "Generated by Design Brain (`workbench.py export`). Personal workspace folders (`personal/`, `memory/`, `records/`) are excluded.\n"
        )

        os.makedirs(os.path.dirname(out), exist_ok=True)
        tmp = out + ".tmp"
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"{slug}/HANDOVER-README.md", readme.encode("utf-8"))
            for full, rel in included:
                if rel in rewrites:
                    zf.writestr(f"{slug}/{rel}", rewrites[rel].encode("utf-8"))
                else:
                    zf.write(full, arcname=f"{slug}/{rel}")
        os.replace(tmp, out)
        return {
            "requirement": req["id"],
            "name": req["name"],
            "output": out,
            "files": ["HANDOVER-README.md"] + [rel for _, rel in included],
            "bytes": os.path.getsize(out),
        }


def _assets_span(md):
    """(heading match, end of the ## Assets section) or (None, None)."""
    m = ASSETS_HEAD.search(_strip_fences(md))
    if not m:
        return None, None
    nxt = SECTION_START.search(md, m.end())
    return m, nxt.start() if nxt else len(md)


def add_link(requirement, url, title="", kind="", stage=""):
    """Add a link under ## Assets in a requirement's status.md, filed under a design-flow stage. Returns the saved link."""
    url = _clean_url(url)
    kind = kind or link_kind(url)
    if kind not in LINK_KINDS:
        raise ValueError("Unknown link type.")
    stage = stage or "input"
    if stage not in LINK_STAGES:
        raise ValueError("Pick the design stage this link belongs to.")
    title = re.sub(r"[\[\]]", "", _clean(title, 120)).strip()
    if not title:
        parts = urlsplit(url)
        segments = [s for s in parts.path.split("/") if s]
        title = (unquote(segments[2]).replace("-", " ") if kind == "Figma" and len(segments) >= 3 else parts.hostname)
        title = re.sub(r"[\[\]]", "", _clean(title, 120))
    line = f"- {kind}: [{title}]({url})" + ("" if stage == "input" else f" · Stage: {stage}")
    with workspace_lock():
        req = _folder_requirement(requirement)
        if any(link["url"] == url for link in req["links"]):
            raise ValueError("This link is already on the requirement.")
        path = _ws_file(req["folder"], "status.md")
        md = _read(path)
        m, end = _assets_span(md)
        if m:
            body = md[m.end():end].strip()
            section = f"{m.group(0)}\n{body + chr(10) if body else ''}{line}\n" + ("\n" if md[end:] else "")
            md = md[:m.start()] + section + md[end:]
        else:
            updates = re.search(r"^## Updates", _strip_fences(md), re.M)
            section = f"## Assets\n\n{line}\n"
            md = (md[:updates.start()] + section + "\n" + md[updates.start():] if updates
                  else md.rstrip("\n") + "\n\n" + section)
        _write(path, md.rstrip("\n") + "\n")
    return {"kind": kind, "title": title, "url": url, "stage": stage}


def remove_link(requirement, url):
    """Remove a link from ## Assets; drop the section when it is empty."""
    if not isinstance(url, str) or not url:
        raise ValueError("Can't find this link. The file may have just changed; refresh and try again.")
    url = url.strip().replace("(", "%28").replace(")", "%29")
    with workspace_lock():
        req = _folder_requirement(requirement)
        path = _ws_file(req["folder"], "status.md")
        md = _read(path)
        m, end = _assets_span(md)
        lines = md[m.end():end].strip().splitlines() if m else []
        keep = [l for l in lines if not ((found := ASSET_LINK.match(l.strip())) and found.group(3) == url)]
        if len(keep) == len(lines):
            raise ValueError("Can't find this link. The file may have just changed; refresh and try again.")
        body = "\n".join(keep).strip()
        section = f"{m.group(0)}\n{body}\n" + ("\n" if md[end:] else "") if body else ""
        _write(path, (md[:m.start()] + section + md[end:]).rstrip("\n") + "\n")


def _requirement_ids(requirements, today):
    prefix = f"req-{today[2:4]}{today[5:7]}-"
    known = {r["record_id"] for r in requirements}
    # A link to a removed card still reserves its ID.
    paths = [ITEMS] + archives("open-items") + [path for _, path, _ in _decision_files(requirements)]
    for path in paths:
        known.update(REQUIREMENT_FIELD.findall(_strip_fences(_read(path))))
    for path in archives("requirements"):
        known.update(value.strip() for key, value in FIELD.findall(_strip_fences(_read(path))) if key == "ID")
    used = [int(record_id[len(prefix):]) for record_id in known
            if record_id.startswith(prefix) and REQUIREMENT_ID.fullmatch(record_id)]
    number = max(used, default=0)
    while True:
        number += 1
        yield f"{prefix}{number:02d}"


def _backfill_links(path, head, requirements, owner=None):
    """Replace only existing Requirement values and report links that need review."""
    md = _read(path)
    clean = _strip_fences(md)
    replacements = []
    unresolved = []
    for _, start, end in _blocks(md, head):
        field = REQUIREMENT_FIELD.search(clean, start, end)
        if not field:
            continue
        value = field.group(1)
        if value in ("", "—"):
            continue
        if owner and not REQUIREMENT_ID.fullmatch(value):
            req = owner
        else:
            req = resolve_requirement(value, requirements, legacy_decision=head == DECISION_HEAD)
        if not req or (owner and req is not owner):
            line = md.count("\n", 0, field.start()) + 1
            unresolved.append(f"{os.path.relpath(path, ROOT)}:{line}")
        elif req["record_id"] and value != req["record_id"]:
            replacements.append((*field.span(1), req["record_id"]))
    if replacements:
        if not os.path.realpath(path).startswith(ROOT + os.sep):
            raise ValueError(f"Can't update a record outside the workspace: {os.path.relpath(path, ROOT)}")
        for start, end, record_id in reversed(replacements):
            md = md[:start] + record_id + md[end:]
        _write(path, md)
    return len(replacements), unresolved


def backfill_requirement_ids():
    """Add IDs to old status files before converting any existing references."""
    added = updated = linked = 0
    unresolved = []
    with workspace_lock():
        requirements = parse_requirements()
        existing = [r["record_id"] for r in requirements if r["record_id"]]
        if len(existing) != len(set(existing)):
            raise ValueError("Duplicate requirement IDs found. Resolve them before backfilling.")
        ids = _requirement_ids(requirements, _now()[0])
        for req in requirements:
            if not req["folder"] or req["record_id"]:
                continue
            path = _ws_file(req["folder"], "status.md")
            if not path.startswith(ROOT + os.sep):
                raise ValueError(f"Can't update a record outside the workspace: {req['source']}")
            record_id = next(ids)
            md, _ = _set_field_text(_read(path), "ID", record_id)
            _write(path, md)
            req["id"] = req["record_id"] = record_id
            added += 1

        for req in requirements:
            if not req["folder"] or roadmap_row_name(req["roadmap"]):
                continue
            row, _, link = _roadmap_row(req["name"])
            if not row:
                continue
            path = _ws_file(req["folder"], "status.md")
            old = req["roadmap"] if req["roadmap"] not in ("", "—") else ""
            value = f"{old} · Row: {row['name']}" if old else _roadmap_value(row, link)
            md, _ = _set_field_text(_read(path), "Roadmap", value)
            _write(path, md)
            req["roadmap"] = value
            linked += 1

        files = [(path, ITEM_HEAD, None) for path in [ITEMS] + archives("open-items")]
        files += [(path, DECISION_HEAD, owner) for _, path, owner in _decision_files(requirements)]
        for path, head, owner in files:
            count, review = _backfill_links(path, head, requirements, owner)
            updated += count
            unresolved.extend(review)
    return added, updated, linked, unresolved


def slugify(name):
    s = re.sub(r"\[[^\]]*\]|（[^）]*）|\([^)]*\)", " ", name).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60]
    if not slug or _skip_dir(slug) or re.fullmatch(r"\d{4}-q[1-4]", slug):
        return "new-requirement"
    return slug


def products():
    """Product-line folders under workspaces/."""
    if not os.path.isdir(WORKSPACE):
        return []
    return sorted(d for d in os.listdir(WORKSPACE)
                  if os.path.isdir(os.path.join(WORKSPACE, d)) and not _skip_dir(d))


def new_requirement(name, product, quarter=None, slug="", column=IN_PROGRESS, source="conversation",
                    via="design-brain", *, reuse_folder=True, exploration=""):
    """Create a requirement folder and status.md. A None quarter uses the roadmap default; empty skips the level.

    Roadmap matches supply Delivery month, Owner, and Roadmap. An explicit slug can reuse a folder
    without status.md when reuse_folder is enabled. Returns the path relative to workspaces/.
    """
    name = _clean(name, 200)
    if not name:
        raise ValueError("Give the requirement a name.")
    if name.startswith("#"):
        raise ValueError("The name can't start with #.")
    row, snap_quarter, link = _roadmap_row(name)
    if quarter is None:
        quarter = snap_quarter if row else ""
    if not isinstance(quarter, str):
        raise ValueError("Write the quarter like 2027-Q1 or leave it blank.")
    quarter = quarter.strip()
    product = _clean(product, 60)
    slug = (slug or "").strip()
    if not PRODUCT_NAME.fullmatch(product or "") or _skip_dir(product):
        raise ValueError("Product line: letters, numbers, spaces, and - & + . only.")
    if quarter and not re.fullmatch(r"\d{4}-Q[1-4]", quarter):
        raise ValueError("Write the quarter like 2027-Q1 or leave it blank.")
    if slug and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,59}", slug):
        raise ValueError("Folder name: lowercase letters, numbers, and hyphens only.")
    if slug and (_skip_dir(slug) or (not quarter and re.fullmatch(r"\d{4}-q[1-4]", slug))):
        raise ValueError("This folder name is reserved. Pick another folder name.")
    if column not in COLUMNS[:3]:
        raise ValueError("Only Not started, In progress, or Waiting.")
    source, via = _clean(source, 60) or "conversation", _clean(via, 60) or "design-brain"
    parent = os.path.join(product, quarter) if quarter else product
    workspace_path = os.path.realpath(WORKSPACE)
    parent_path = os.path.realpath(os.path.join(WORKSPACE, parent))
    if not parent_path.startswith(workspace_path + os.sep):
        raise ValueError("This folder is outside workspaces/.")
    roadmap = _roadmap_value(row, link) if row else "—"
    row = row or {}
    with workspace_lock():
        requirements = parse_requirements()
        existing = next((r for r in requirements if r["name"] == name
                         or roadmap_row_name(r["roadmap"]) == name), None)
        if existing:
            where = f"workspaces/{existing['folder']}" if existing["folder"] else existing["source"]
            raise ValueError(f"This requirement already has a card: {where}. Use it instead of creating another.")
        if os.path.exists(parent_path) and not os.path.isdir(parent_path):
            raise ValueError("A file already uses the product line or quarter path.")
        base = slug or slugify(name)
        folder = base
        number = 2
        while not slug and os.path.lexists(os.path.join(parent_path, folder)):
            suffix = f"-{number}"
            folder = base[:60 - len(suffix)].rstrip("-") + suffix
            number += 1
        rel = os.path.join(parent, folder)
        path = os.path.realpath(os.path.join(parent_path, folder))
        if not path.startswith(workspace_path + os.sep):
            raise ValueError("This folder is outside workspaces/.")
        if os.path.exists(os.path.join(path, "status.md")):
            raise ValueError("This folder already has a status.md; pick another folder name.")
        if os.path.exists(path) and not os.path.isdir(path):
            raise ValueError("A file with this name already exists; pick another folder name.")
        if not reuse_folder and os.path.isdir(path):
            raise ValueError("This folder already exists; pick another name.")
        today, _ = _now()
        record_id = next(_requirement_ids(requirements, today))
        body = (f"# {name}\n\n"
                "> Where this requirement stands. Written for people and read by the dashboard: dragging the card changes Column and adds a line under Updates.\n>\n"
                f"> Column is one of: {', '.join(COLUMNS)}.\n\n"
                f"- ID: {record_id}\n- Column: {column}\n"
                f"- Delivery month: {row.get('month') or '—'}\n- Owner: {row.get('owner') or '—'}\n"
                f"- Roadmap: {roadmap}\n- Discussion: —\n\n"
                "## Current situation\n\n—\n\n## Updates\n\n"
                f"- {today} · {source} · Created ({via}), column \"{column}\"\n")
        reference = None
        if exploration:
            import draft
            page = draft.content(draft.path_for(exploration))
            reference = os.path.join(path, f"exploration-{exploration}.html")
            if os.path.lexists(path):
                raise ValueError("Choose a new requirement folder for this exploration.")
        os.makedirs(path, exist_ok=True)
        try:
            if reference:
                _write(reference, page)
            _write(os.path.join(path, "status.md"), body)
        except OSError:
            if reference:
                with suppress(FileNotFoundError):
                    os.unlink(reference)
                with suppress(OSError):
                    os.rmdir(path)  # Never remove a directory with other files.
            raise
    return rel


def start(name, product, quarter, slug, column=IN_PROGRESS):
    """Start on the dashboard: create a not-yet-started roadmap requirement. Returns the relative path."""
    rows, _, _ = parse_snapshot()
    if not any(r["name"] == name for r in rows):
        raise ValueError("This requirement is not in the roadmap snapshot.")
    return new_requirement(name, product, quarter or None, slug, column, source="dashboard",
                           via="Start on the dashboard", reuse_folder=False)
