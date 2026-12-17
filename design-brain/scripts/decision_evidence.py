"""Compare local decision evidence. Never query services, infer approvals or edit peer records."""
from collections import defaultdict
from datetime import date
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import re

import behavior
from wb_index import _folder_requirement, parse_decisions
from wb_records import _write, workspace_folder_path, workspace_lock
from wb_research import effective_capabilities, excluded

FILE = "decision-evidence.json"
ACTIVE = {"Not in design yet", "In design"}
CHANNELS = {"supplied": None, "zoom": "Zoom assets", "data": "Online data"}


def _key(d):
    return d["record_id"] or d["id"]


def _revision(d):
    # Applying a decision changes its status but not what the designer selected.
    fields = [d[k] for k in ("title", "points", "source", "impact", "decided_by", "supplements")]
    return hashlib.sha256(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()


def _path(req):
    path = Path(workspace_folder_path(req["folder"])) / FILE
    if path.is_symlink():
        raise ValueError("Linked decision evidence is unavailable.")
    return path


def _policy(req):
    caps = effective_capabilities(req)
    denied = {v.casefold() for _, name, link in excluded(req) for v in (name, link) if v}
    return {k for k, cap in CHANNELS.items() if not cap or caps[cap]["value"] == "On"}, denied


def _allowed(row, policy):
    permitted, denied = policy
    if row.get("channel", "supplied") not in permitted:
        return False
    if not denied:
        return True
    text = json.dumps(row, ensure_ascii=False).casefold()
    return not any(v in text for v in denied)


def _validate(row):
    if not isinstance(row, dict):
        raise ValueError("Expected a decision annotation.")
    fields = {"decision"}
    kind = row.get("kind")
    if kind == "rule":
        fields.update(("key", "scope", "value", "channel"))
        if "exception" in row:
            fields.add("exception")
    elif kind == "observation":
        fields.update(("when", "conditions", "source", "finding", "signal", "channel", "hypothesis"))
    else:
        raise ValueError("Choose rule or observation.")
    if fields | {"kind"} != set(row) or any(
            not isinstance(row[k], str) or not row[k].strip() or len(row[k]) > 500 or "\n" in row[k] for k in fields):
        raise ValueError("Supply only nonempty single-line fields: " + ", ".join(sorted(fields)))
    if row["channel"] not in CHANNELS:
        raise ValueError("Choose an approved evidence channel.")
    if kind == "observation":
        date.fromisoformat(row["when"])
        if row["signal"] not in ("supports", "challenges", "mixed", "unknown"):
            raise ValueError("Supply the evidence channel and the reported relation to the hypothesis.")
    return row


def _load(path):
    if not path.exists():
        return []
    if not path.is_file():
        raise ValueError("Expected a regular evidence file.")
    if path.stat().st_size > 2_000_000:
        raise ValueError("Evidence file too large.")
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise ValueError("Expected a list of decision annotations.")
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("revision"), str):
            raise ValueError("Missing decision revision.")
        _validate({k: v for k, v in row.items() if k != "revision"})
    return rows


def record(requirement, row):
    """Explicit append only. Decisions, history, other requirements and preferences stay intact."""
    _validate(row)
    with workspace_lock():
        req = _folder_requirement(requirement)
        matches = [d for d in parse_decisions([req]) if d["src"] == req["folder"] and _key(d) == row["decision"]]
        if len(matches) != 1 or matches[0]["status"].split("(")[0].strip() not in ACTIVE:
            raise ValueError("Select one active decision on this requirement.")
        decision = matches[0]
        policy = _policy(req)
        if not _allowed(row, policy) or not _allowed(decision, policy):
            raise ValueError("Source unavailable for this requirement.")
        if row["kind"] == "rule" and decision["source"] in ("", "-", "—"):
            raise ValueError("A comparable rule needs a decision source.")
        path = _path(req)
        rows = _load(path)
        entry = dict(row, revision=_revision(decision))
        if entry in rows:
            return {"added": False}
        if row["kind"] == "rule" and any(all(entry[k] == r.get(k) for k in ("decision", "revision", "kind")) for r in rows):
            raise ValueError("This decision already has a rule. Resolve a changed decision before re-indexing.")
        content = json.dumps(rows + [entry], ensure_ascii=False, indent=2) + "\n"
        if len(content.encode()) > 2_000_000:
            raise ValueError("Evidence file too large.")
        _write(path, content)
        return {"added": True, "file": FILE}


def _norm(text):
    return " ".join(text.casefold().split())


def relation(a, b):
    """Only compare explicitly normalized, single-valued rules with identical applicability."""
    if not a["active"] or not b["active"]:
        return "historical" if a["superseded"] or b["superseded"] else "unconfirmed"
    x, y = a["rule"], b["rule"]
    if not x or not y or _norm(x["key"]) != _norm(y["key"]):
        return "related"
    if x.get("exception") or y.get("exception"):
        return "exception"
    if _norm(x["scope"]) != _norm(y["scope"]):
        return "different scope"
    return "shared" if _norm(x["value"]) == _norm(y["value"]) else "conflict"


def _references(req):
    """Index explicit decision references once per document. Never follow links or read materials."""
    folder = Path(workspace_folder_path(req["folder"]))
    refs = defaultdict(set)
    for name in ("discovery.md", "ux-flow.md", "handoff-spec.md", "review-lofi.md"):
        path = folder / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 5_000_000:
            continue
        for ref in set(re.findall(r"(?<![A-Za-z0-9-])D-\d+(?![A-Za-z0-9-])", path.read_text(encoding="utf-8", errors="replace"))):
            refs[ref].add(name)
    for check in req["detail"]["health"]["checks"]:
        if check.get("decision") and not check.get("review_copy"):
            refs[check["decision"]].add("prototype-" + check["stage"] + "/index.html")
    return refs


def _summarize(req, decision, records, refs):
    ref = _key(decision)
    state = decision["status"].split("(")[0].strip()
    revision = _revision(decision)
    rules = [r for r in records if r["kind"] == "rule" and r["revision"] == revision]
    obs = [dict(r, previous=r["revision"] != revision) for r in records if r["kind"] == "observation"]
    checks = decision.get("checks", [])
    folder = Path(workspace_folder_path(req["folder"]))
    return {
        "decision": ref, "id": decision["id"], "title": decision["title"], "date": decision["date"],
        "requirement": req["id"], "name": req["name"], "source": decision["source"],
        "owner": decision["decided_by"], "points": decision["points"], "impact": decision["impact"],
        "status": decision["status"], "active": state in ACTIVE, "superseded": state == "Overturned",
        "updates": decision["updates"] + decision["supplements"],
        "rule": rules[0] if len(rules) == 1 and decision["source"] not in ("", "-", "—") else None,
        "stale": any(r["revision"] != revision for r in records),
        "observations": obs, "checks": checks, "assets": sorted(refs.get(ref, ())),
        "stages": decision.get("verification") or behavior.change_status(folder, checks, ref),
        "product": "unchecked",
    }


@lru_cache(maxsize=1024)
def _tokens(text):
    words = set(re.findall(r"[a-z0-9]{4,}", text.casefold()))
    for span in re.findall(r"[\u3400-\u9fff]+", text):
        words.update(span[i:i+2] for i in range(len(span)-1))
    return words - {"design", "review", "update", "page", "with", "from", "需求", "设计", "页面"}


def _shareable(item, policy):
    return (_allowed(item, policy) and _allowed(item.get("rule") or {}, policy)
            and all(_allowed(o, policy) for o in item["observations"]))


def _match(a, b):
    if a["rule"] and b["rule"] and _norm(a["rule"]["key"]) == _norm(b["rule"]["key"]):
        return True
    return _norm(a["title"]) == _norm(b["title"]) or len(_tokens(a["title"]) & _tokens(b["title"])) >= 2


def attach(requirements, decisions):
    """Enrich requirement details with local references. No remote reads or writes."""
    by_id = {req["id"]: req for req in requirements}
    groups = defaultdict(list)
    for d in decisions:
        if d.get("requirement_id"):
            groups[d["requirement_id"]].append(d)
    policies, entries, dependencies = {}, [], defaultdict(list)
    index = defaultdict(set)
    for req in requirements:
        if not req.get("detail"):
            continue
        req["detail"]["delivery"] = []
        req["detail"]["related"] = []
        req["detail"]["dependencies"] = []
        try:
            policy = policies[req["id"]] = _policy(req)
            refs = _references(req)
            for ref, assets in refs.items():
                dependencies[ref].append({"requirement": req["id"], "decision": ref, "assets": sorted(assets),
                                          "checks": [c for c in req["detail"]["health"]["checks"]
                                                     if c.get("decision") == ref and not c.get("review_copy")]})
        except (ValueError, OSError):
            req["detail"]["evidence_gap"] = True
            continue
        try:
            records = _load(_path(req))
        except (ValueError, OSError):
            req["detail"]["evidence_gap"] = True
            records = []
        known = {_key(d) for d in groups[req["id"]]}
        if any(r["decision"] not in known for r in records):
            req["detail"]["evidence_gap"] = True
        for d in groups[req["id"]]:
            if not _allowed(d, policy):
                req["detail"]["evidence_gap"] = True
                continue
            linked = [r for r in records if r["decision"] == _key(d)]
            allowed = [r for r in linked if _allowed(r, policy)]
            if len(linked) != len(allowed):
                req["detail"]["evidence_gap"] = True
            item = _summarize(req, d, allowed, refs)
            for token in _tokens(item["title"] + " " + item["name"]):
                index[token].add(len(entries))
            index["title:" + _norm(item["title"])].add(len(entries))
            if item["rule"]:
                index["rule:" + _norm(item["rule"]["key"])].add(len(entries))
            entries.append(item)
            req["detail"]["delivery"].append(item)
    for req in requirements:
        detail = req.get("detail")
        if not detail or req["id"] not in policies:
            continue
        for own in detail["delivery"]:
            for target in dependencies[own["decision"]]:
                if target["requirement"] != req["id"] and _allowed(target, policies[req["id"]]):
                    detail["dependencies"].append(target)
        keys = set(_tokens(req["name"]))
        for own in detail["delivery"]:
            keys.update(_tokens(own["title"]))
            keys.add("title:" + _norm(own["title"]))
            if own["rule"]:
                keys.add("rule:" + _norm(own["rule"]["key"]))
        for i in sorted({i for key in keys for i in index.get(key, ())}):
            peer = entries[i]
            if peer["requirement"] == req["id"]:
                continue
            local = [row for row in detail["delivery"] if _match(row, peer)]
            if not local and len(_tokens(req["name"]) & _tokens(peer["title"] + " " + peer["name"])) < 2:
                continue
            if not _shareable(peer, policies[req["id"]]):
                continue
            for current in local or [None]:
                exact = relation(current, peer) if current else "related"
                candidates = []
                if exact in ("shared", "conflict"):
                    other = by_id[peer["requirement"]]
                    for f in other["files"]:
                        name = f["path"].removeprefix(other["folder"] + "/")
                        if name in ("ux-flow.md", "handoff-spec.md", "prototype-lofi/index.html",
                                    "prototype-hifi/index.html", "requirement-map.html") and name not in peer["assets"]:
                            candidates.append(name)
                detail["related"].append({
                    "local": current["decision"] if current else "",
                    "requirement": peer["requirement"], "decision": peer["decision"],
                    "relation": exact, "recheck": candidates,
                })


def lookup(requirements, requirement, query):
    req = _folder_requirement(requirement, requirements)
    detail = req["detail"]
    policy = _policy(req)
    matches = []
    links = detail["related"]
    for other in requirements:
        if other == req or not other.get("detail"):
            continue
        for item in other["detail"]["delivery"]:
            reasons = [link for link in links if link["requirement"] == other["id"] and link["decision"] == item["decision"]]
            if query:
                text = _norm(" ".join([item["title"], item["name"], *item["points"], item["impact"],
                                       (item["rule"] or {}).get("key", "")]))
                if not all(t in text for t in _norm(query).split()):
                    continue
            elif not reasons:
                continue
            if not _shareable(item, policy):
                continue
            matches.append({"record": item, "comparisons": reasons})
    return {"requirement": req["id"], "decisions": detail["delivery"], "matches": matches, "dependencies": detail["dependencies"],
            "evidence_gap": detail.get("evidence_gap", False)}
