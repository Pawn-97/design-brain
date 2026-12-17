"""Research records and source access."""
import os
import re
import shutil
from datetime import datetime
from schema import (
    CAPABILITIES, CAPABILITY_VALUES, DATA_TOOLS, RESEARCH_FILE, RESEARCH_LINES, RESEARCH_STATUSES,
    RESEARCH_STATUS_HEADER,
)
from wb_index import _folder_requirement, parse_requirements
from wb_records import (
    PROFILE, ROOT, WORKSPACE, _append_section, _cell, _now, _read, _section, _strip_fences, _table_cells,
    _write, _ws_file, connector_checks, workspace_lock,
)


MD_LINK = re.compile(r"^\[([^\]\n]+)\]\((https?://[^\s)]+)\)$")
ZOOM_SOURCES = {"Meeting", "Chat", "My Notes", "Doc"}


def _settings(md, per_requirement=False):
    """Read the legacy format first, then explicit edits. Ambiguous permissions never grant access."""
    legacy = "Scope" if per_requirement else "Capabilities"
    values, invalid = {}, set()
    for section in (legacy, "Source access"):
        found = {}
        for body in re.findall(rf"^## {section}[ \t]*\n(.*?)(?=^## |\Z)", _strip_fences(md), re.M | re.S):
            for line in body.splitlines():
                line = line.strip()
                if per_requirement and section == legacy:
                    if not line.lower().startswith("- capability:"):
                        continue
                    line = "- " + line[13:].strip().replace(" · ", ": ", 1)
                for name in (*CAPABILITIES, "Continuous tracking"):
                    if line.casefold().startswith("- " + name.casefold()):
                        value = line[len(name)+2:].strip()
                        found.setdefault(name, set()).add(value)
        for name, options in found.items():
            if len(options) == 1 and next(iter(options)) in (": On", ": Off"):
                values[name] = next(iter(options))[2:]
                invalid.discard(name)
            else:
                values[name] = "Off"
                invalid.add(name)
    return values, invalid


def profile_capabilities(text=None):
    values, _ = _settings(_read(PROFILE) if text is None else text)
    return {name: values.get(name, default) for name, default in CAPABILITIES.items()}


def effective_capabilities(req=None, profile_text=None, status_text=None):
    profile, invalid = _settings(_read(PROFILE) if profile_text is None else profile_text)
    overrides, bad = _settings(_read(_ws_file(req["folder"], "status.md")) if req and status_text is None
                               else status_text or "", True)
    result = {}
    for name, default in CAPABILITIES.items():
        base = profile.get(name, default)
        uncertain = name in invalid or name in bad
        result[name] = {"value": "Off" if uncertain else overrides.get(name, base),
                        "default": base, "overridden": name in overrides}
        if uncertain:
            result[name]["warning"] = "Cannot verify saved access. Skipped until clarified."
    return result


def _confirmed(md, denied):
    """Only explicitly confirmed historical references may guide a one-time lookup."""
    blocked = {x.casefold() for _, name, link in denied for x in (name, link) if x}
    for line in _section(md, "Scope").splitlines():
        m = re.match(r"^- (Person|Channel|Meeting|Doc|Keyword): (.+)$", line.strip())
        if not m:
            continue
        first, *tags = m[2].split(" · ")
        if m[1] != "Keyword" and ("confirmed" not in tags or "proposed" in tags):
            continue
        link = MD_LINK.match(first)
        name, url = (link[1], link[2]) if link else (first, "")
        if not blocked.intersection((name.casefold(), url.casefold())):
            yield {"kind": m[1], "name": name, "link": url}


def source_context(req=None):
    denied = excluded(req) if req else []
    md = _read(_ws_file(req["folder"], "status.md")) if req else ""
    blocked = {v.casefold() for _, name, link in denied for v in (name, link) if v}
    links = [a for a in req["links"] if not blocked.intersection((a["title"].casefold(), a["url"].casefold()))] if req else []
    return {"requirement": req["id"] if req else None, "capabilities": effective_capabilities(req, status_text=md),
            "data_tools": data_tools(), "references": list(_confirmed(md, denied)),
            "links": links,
            "excluded": [{"kind": k, "name": n, "link": l} for k, n, l in denied],
            "checked_through": parse_research(req)["checked_through"] if req else ""}


def upgrade_report():
    """Read-only inventory, including disabled sources and old flags. Never advance coverage."""
    profile = _read(PROFILE)
    defaults, _ = _settings(profile)
    rows = []
    for req in parse_requirements(assets=False):
        pending = [x for x in req["legacy_inputs"] if not x["handled"]]
        md = _read(_ws_file(req["folder"], "status.md")) if req["folder"] else ""
        overrides, _ = _settings(md, True)
        access = effective_capabilities(req, profile, md)
        rows.append({"id": req["id"], "name": req["name"], "pending": len(pending),
                     "tracking_retired": bool(req["folder"]) and overrides.get(
                         "Continuous tracking", defaults.get("Continuous tracking")) == "On",
                     "restricted": [k for k, v in access.items() if v["value"] == "Off"],
                     "excluded": excluded(req) if req["folder"] else []})
    return {"access": effective_capabilities(profile_text=profile), "requirements": rows,
            "lookup": "Ask to check recent discussions for one requirement. No automatic polling."}


def _research_path(req):
    status = _ws_file(req["folder"], "status.md")
    path = os.path.join(os.path.dirname(status), RESEARCH_FILE)
    if os.path.islink(path) or os.path.islink(path + ".tmp"):
        raise ValueError("research.md must be a regular file in the requirement folder.")
    return path


def _research_skeleton(req):
    return (f"# Research: {req['name']}\n\n> Written by design-brain through workbench.py. "
            "Format: <plugin>/shared/research.md.\n\n- Checked through: —\n\n## Execution status\n\n"
            f"{RESEARCH_STATUS_HEADER}\n|---|---|---|---|---|---|---|---|\n\n## Excluded\n")


def excluded(req):
    """[(kind, name, link)] listed under ## Excluded in research.md."""
    out = []
    for line in _section(_read(_research_path(req)), "Excluded").splitlines():
        m = re.match(r"^- (Person|Channel|Meeting|Doc|Keyword): (.+?) · ", line.strip())
        if m:
            link = MD_LINK.match(m.group(2))
            out.append((m.group(1), link.group(1) if link else m.group(2), link.group(2) if link else ""))
    return out


def data_tools(root=ROOT):
    """Whether line C (online data) can run here: which data tools are on PATH and the last recorded sign-in check."""
    installed = [t for t in DATA_TOOLS if shutil.which(t)]
    ready = "mms-dashboard-cli" in installed and "mms-semantic-cli" in installed
    check = connector_checks(root).get("data")
    return {"installed": installed, "ready": ready, "last_check": check,
            "status": "Not installed" if not ready else ("OK" if check and check["status"] == "ok" else "Check sign-in")}


def set_capability(name, value, requirement=""):
    """Save only explicit access instructions. Never rewrite a legacy section."""
    if name not in CAPABILITIES or value not in CAPABILITY_VALUES:
        raise ValueError("Choose Zoom assets or Online data and On or Off.")
    with workspace_lock():
        path = _ws_file(_folder_requirement(requirement)["folder"], "status.md") if requirement else PROFILE
        md = _read(path)
        heading = "Source access"
        section = re.search(r"^## Source access[ \t]*\n(.*?)(?=^## |\Z)", _strip_fences(md), re.M | re.S)
        if requirement and not section and "\n## Updates" in md:
            md = md.replace("\n## Updates", "\n## Source access\n\n## Updates", 1)
        if section:
            start, end = section.span(1)
            if f"- {name}: {value}" in md[start:end].splitlines() and not _settings(md, bool(requirement))[1]:
                return
            body = re.sub(rf"^- {re.escape(name)}:.*?\n", "", md[start:end]+"\n", flags=re.M)
            md = md[:start] + body.rstrip("\n") + "\n\n" + md[end:]
        updated = _append_section(md, heading, [f"- {name}: {value}"])
        if updated != md:
            _write(path, updated.rstrip("\n") + "\n")


def research_log(requirement, data):
    """Append execution evidence. Incomplete runs cannot advance the last successful lookup."""
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")
    today, _ = _now()
    rows = []
    for row in data.get("status") or []:
        if not isinstance(row, dict) or row.get("line") not in RESEARCH_LINES or row.get("status") not in RESEARCH_STATUSES:
            raise ValueError(f"Each status row needs line ({', '.join(RESEARCH_LINES)}) and status ({', '.join(RESEARCH_STATUSES)}).")

        def num(key):
            value = row.get(key, "")
            if value in ("", None):
                return "—"
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f"{key} must be a whole number.")
            return str(value)
        if row["status"] == "No results" and (row.get("results") or row.get("in_scope")):
            raise ValueError("No results requires an empty search.")
        tokens = num("tokens")
        if tokens != "—" and row.get("estimated"):
            tokens = "~" + tokens
        rows.append("| " + " | ".join([today, row["line"], _cell(row.get("source")) or "—", row["status"], num("results"),
                                       num("in_scope"), tokens, _cell(row.get("note")) or ""]) + " |")
    if "tracking" in data:
        raise ValueError("Use execution status for a one-time lookup.")
    checked = data.get("checked_through")
    if checked:
        if not isinstance(checked, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}( \d{2}:\d{2})?", checked):
            raise ValueError("checked_through is YYYY-MM-DD HH:MM.")
        datetime.fromisoformat(checked)
    with workspace_lock():
        req = _folder_requirement(requirement)
        path = _research_path(req)
        md = _read(path) or _research_skeleton(req)
        if rows:
            if RESEARCH_STATUS_HEADER not in md:
                md = _append_section(md, "Execution status", [RESEARCH_STATUS_HEADER, "|---|---|---|---|---|---|---|---|"])
            md = _append_section(md, "Execution status", rows)
        zoom = [row for row in data.get("status", []) if row["line"] == "B · Zoom assets"]
        # One global cursor covers all four sources. Never fill a gap with rows from an older run.
        if (checked and {_cell(row.get("source")) for row in zoom} == ZOOM_SOURCES
                and all(row["status"] in ("OK", "No results") for row in zoom)
                and effective_capabilities(req)["Zoom assets"]["value"] == "On"):
            match = re.search(r"^- Checked through: (.*)$", md, re.M)
            if not match:
                md = f"- Checked through: {checked}\n\n" + md
            elif match[1] in ("", "—") or match[1] < checked:
                md = md[:match.start(1)] + checked + md[match.end(1):]
        _write(path, md.rstrip("\n") + "\n")


def parse_research(req):
    """Checked through, the latest status row per (line, source), all rows, and the token total for one requirement."""
    md = _read(os.path.join(WORKSPACE, req["folder"], RESEARCH_FILE)) if req.get("folder") else ""
    checked = re.search(r"^- Checked through: (.+)$", md, re.M)
    rows = []
    for line in _section(md, "Execution status").splitlines():
        if not line.startswith("| 20"):
            continue
        cells = _table_cells(line)
        if len(cells) < 8:
            continue
        tokens = cells[6]
        rows.append({"date": cells[0], "line": cells[1], "source": cells[2], "status": cells[3],
                     "results": int(cells[4]) if cells[4].isdigit() else None,
                     "in_scope": int(cells[5]) if cells[5].isdigit() else None,
                     "tokens": int(tokens.lstrip("~")) if tokens.lstrip("~").isdigit() else None,
                     "estimated": tokens.startswith("~"), "note": cells[7]})
    latest = {}
    for r in rows:
        latest[(r["line"], r["source"])] = r
    return {"checked_through": checked.group(1).strip() if checked and checked.group(1).strip() != "—" else "",
            "latest": list(latest.values()), "rows": rows, "tokens": sum(r["tokens"] or 0 for r in rows),
            "estimated": any(r["estimated"] for r in rows)}
