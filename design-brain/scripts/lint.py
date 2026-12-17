#!/usr/bin/env python3
"""Executable linter for the Design Brain plugin repository and designer workspaces.

Replaces mechanically enforceable prose rules with deterministic checks:
  --repo              Validate plugin structure, Codex purity, release privacy,
                      cross-references, Python AST safety, dashboard i18n parity,
                      schema-doc parity, templates, and sample-workspace.
  --workspace <root>  Validate a designer workspace's record schemas, ID uniqueness,
                      output filenames, Today coverage, and zero PII/secret leaks.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
PLUGIN = SCRIPTS.parent
REPO = PLUGIN.parent
sys.path.insert(0, str(SCRIPTS))

import schema  # noqa: E402
import studio  # noqa: E402

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.S)


def _decode_js_str(raw: str, quote: str) -> str:
    if quote == '"':
        return json.loads(f'"{raw}"')
    # Single-quoted JS string: unescape \' and \\ then decode
    escaped = raw.replace("\\'", "'").replace('"', '\\"')
    return json.loads(f'"{escaped}"')


def _check_python_ast(py_files: list[Path], errors: list[str]) -> None:
    for path in py_files:
        rel = path.relative_to(REPO) if path.is_relative_to(REPO) else path
        try:
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(path))
        except SyntaxError as exc:
            errors.append(f"L5 syntax error in {rel}:{exc.lineno}: {exc.msg}")
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            params = {a.arg for a in node.args.args + node.args.kwonlyargs}
            for child in ast.walk(node):
                if isinstance(child, ast.For):
                    for n in ast.walk(child.target):
                        if isinstance(n, ast.Name) and n.id in params:
                            errors.append(
                                f"L5 shadowed param in {rel}:{child.lineno} {node.name}(): "
                                f"loop variable {n.id!r} shadows function parameter"
                            )
                elif isinstance(child, ast.comprehension):
                    for n in ast.walk(child.target):
                        if isinstance(n, ast.Name) and n.id in params:
                            errors.append(
                                f"L5 shadowed param in {rel}:{child.lineno} {node.name}(): "
                                f"comprehension variable {n.id!r} shadows function parameter"
                            )


def _check_dashboard_i18n(errors: list[str]) -> None:
    copy_path = SCRIPTS / "dashboard-copy.js"
    tpl_path = SCRIPTS / "dashboard-template.html"
    if not copy_path.is_file() or not tpl_path.is_file():
        errors.append("L5 missing dashboard-copy.js or dashboard-template.html")
        return

    copy_js = copy_path.read_text(encoding="utf-8")
    tpl = tpl_path.read_text(encoding="utf-8")
    tpl = tpl.replace("/*__EXPLORATIONS__*/", (SCRIPTS / "dashboard-explorations.js").read_text(encoding="utf-8"))
    match = re.search(r"const chinese = \{(.*?)\n\};", copy_js, re.S)
    if not match:
        errors.append("L5 dashboard-copy.js missing `const chinese = { ... };` block")
        return

    keys: dict[str, str] = {}
    for entry in re.finditer(r'^\s*"((?:[^"\\]|\\.)*)"\s*:\s*"((?:[^"\\]|\\.)*)"', match.group(1), re.M):
        en = _decode_js_str(entry.group(1), '"')
        zh = _decode_js_str(entry.group(2), '"')
        if en in keys:
            errors.append(f"L5 duplicate translation key in dashboard-copy.js: {en!r}")
        keys[en] = zh
        en_ph = set(re.findall(r"\{(\w+)\}", en))
        zh_ph = set(re.findall(r"\{(\w+)\}", zh))
        if en_ph != zh_ph:
            errors.append(f"L5 placeholder mismatch in dashboard-copy.js for {en!r}: en={sorted(en_ph)} zh={sorted(zh_ph)}")

    tpl_keys: set[str] = set()
    for m in re.finditer(r'\bt\(\s*"((?:[^"\\]|\\.)*)"', tpl):
        tpl_keys.add(_decode_js_str(m.group(1), '"'))
    for m in re.finditer(r"\bt\(\s*'((?:[^'\\]|\\.)*)'", tpl):
        tpl_keys.add(_decode_js_str(m.group(1), "'"))

    for missing in sorted(tpl_keys - set(keys)):
        errors.append(f"L5 untranslated t() key in dashboard-template.html missing from dashboard-copy.js: {missing!r}")

    # L5b: prevent falsy fallback on numeric DATA thresholds (use ?? instead of ||)
    for m in re.finditer(r"\bDATA\.[a-zA-Z0-9_]+\s*\|\|\s*\d+", tpl):
        errors.append(f"L5b falsy numeric fallback in dashboard-template.html (use ?? not ||): {m.group(0)}")

    node_bin = shutil.which("node")
    if node_bin:
        for script in re.findall(r"<script>(.*?)</script>", tpl, re.S):
            compiled = script.replace("/*__COPY__*/", copy_js)
            result = subprocess.run([node_bin, "--check"], input=compiled, capture_output=True, text=True)
            if result.returncode:
                errors.append(f"L5 invalid dashboard script: {result.stderr.strip()}")
        res = subprocess.run([node_bin, "--check", str(copy_path)], capture_output=True, text=True)
        if res.returncode != 0:
            errors.append(f"L5 node --check failed for dashboard-copy.js: {res.stderr.strip()}")


def lint_repo(repo_root: Path = REPO) -> list[str]:
    errors: list[str] = []
    plugin = repo_root / "design-brain"
    if not plugin.is_dir():
        return [f"L3 missing plugin directory: {plugin}"]

    # L1 & L2: Cross-platform purity & privacy/release hygiene
    for path in sorted(plugin.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.name == ".DS_Store":
            continue
        if path.suffix not in (".md", ".py", ".json", ".js", ".mjs", ".html", ".txt"):
            continue
        rel = path.relative_to(repo_root)
        text = path.read_text(encoding="utf-8", errors="replace")

        if "CLAUDE_PLUGIN_ROOT" in text:
            allowed = (
                rel.as_posix() in (
                    "design-brain/hooks/hooks.json",
                    "design-brain/hooks/session_start.py",
                    "design-brain/scripts/selftest.py",
                    "design-brain/scripts/lint.py",
                )
            )
            if not allowed:
                errors.append(f"L1 Claude-only CLAUDE_PLUGIN_ROOT reference in {rel}")

        if path.suffix == ".md" and "Bash(open " in text:
            errors.append(f"L1 macOS-only Bash(open ...) in {rel}")

        if rel.as_posix() not in ("design-brain/scripts/schema.py", "design-brain/scripts/lint.py"):
            for m in schema.LOCAL_PATH_RE.finditer(text):
                errors.append(f"L2 hardcoded local path in {rel}: {m.group(0)}")
            for label, pat in schema.SECRET_PATTERNS:
                if pat.search(text):
                    errors.append(f"L2 potential {label} found in {rel}")

    # L3: Manifests, skill frontmatter, commands, and cross-references
    plugin_json_path = plugin / ".claude-plugin/plugin.json"
    try:
        pj = json.loads(plugin_json_path.read_text(encoding="utf-8"))
        for req_key in ("name", "version", "description", "author", "keywords"):
            if not pj.get(req_key):
                errors.append(f"L3 plugin.json missing required field: {req_key}")
        if pj.get("version") and not SEMVER_RE.match(str(pj["version"])):
            errors.append(f"L3 plugin.json invalid semver: {pj['version']!r}")
    except (OSError, ValueError) as exc:
        errors.append(f"L3 invalid plugin.json: {exc}")

    for jpath in (
        repo_root / ".claude-plugin/marketplace.json",
        plugin / ".mcp.json",
        plugin / "hooks/hooks.json",
    ):
        if jpath.is_file():
            try:
                json.loads(jpath.read_text(encoding="utf-8"))
            except ValueError as exc:
                errors.append(f"L3 invalid JSON in {jpath.relative_to(repo_root)}: {exc}")

    hook_script = plugin / "hooks/session_start.py"
    if (plugin / "hooks/hooks.json").is_file() and not hook_script.is_file():
        errors.append("L3 hooks.json references missing hooks/session_start.py")

    # Skills frontmatter
    skill_names: set[str] = set()
    skills_dir = plugin / "skills"
    if skills_dir.is_dir():
        for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
            folder_name = skill_md.parent.name
            text = skill_md.read_text(encoding="utf-8")
            fm = FRONTMATTER_RE.match(text)
            if not fm:
                errors.append(f"L3 missing YAML frontmatter in {skill_md.relative_to(repo_root)}")
                continue
            name_m = re.search(r"^name:\s*(.+?)\s*$", fm.group(1), re.M)
            desc_m = re.search(r"^description:\s*(.+?)\s*$", fm.group(1), re.M)
            if not name_m or name_m.group(1) != folder_name:
                errors.append(f"L3 skill frontmatter name mismatch in {skill_md.relative_to(repo_root)} (expected {folder_name!r})")
            else:
                skill_names.add(folder_name)
            if not desc_m or not desc_m.group(1).strip():
                errors.append(f"L3 skill frontmatter missing description in {skill_md.relative_to(repo_root)}")

    # Commands reference valid skills
    commands_dir = plugin / "commands"
    if commands_dir.is_dir():
        for cmd_md in sorted(commands_dir.glob("*.md")):
            text = cmd_md.read_text(encoding="utf-8")
            for target in re.findall(r"`design-brain:([a-z0-9-]+)`", text):
                if target not in skill_names:
                    errors.append(f"L3 command {cmd_md.relative_to(repo_root)} references unknown skill {target!r}")

    # <plugin>/... and relative markdown links inside design-brain/
    for md in sorted(plugin.rglob("*.md")):
        rel = md.relative_to(repo_root)
        text = md.read_text(encoding="utf-8")
        stripped = schema.MARKDOWN_FENCE.sub("", text)
        for m in re.finditer(r"<plugin>/([A-Za-z0-9_./-]+)", stripped):
            target_rel = m.group(1).rstrip(".,;:`\"')")
            if not target_rel or any(ch in target_rel for ch in ("<", ">", "*", "…")):
                continue
            if not (plugin / target_rel).exists():
                errors.append(f"L3 broken <plugin> ref in {rel}: <plugin>/{target_rel}")
        for m in re.finditer(r"\[[^\]]+\]\(([^)#\s]+)\)", stripped):
            href = m.group(1).strip()
            if href.startswith(("http://", "https://", "mailto:", "<", "#")):
                continue
            if href in ("link", "url") or "…" in href or "<" in href:
                continue
            if href.startswith("./") and any(w in href for w in ("prototype", "wireframes")):
                continue
            if rel.as_posix() == "design-brain/codex/workspace-AGENTS.md" and href == "CLAUDE.md":
                continue  # resolves once copied into templates/workspace/ by build-codex.py
            if not (md.parent / href).exists() and not (plugin / href).exists():
                errors.append(f"L3 broken markdown link in {rel}: ({href})")

    # Verify record-keeping.md section references (both numeric bounds and named `→ Heading` refs)
    rk_md = plugin / "rules/record-keeping.md"
    if rk_md.is_file():
        rk_headings = re.findall(r"^## (\d+)\.\s+(.+?)\s*$", rk_md.read_text(encoding="utf-8"), re.M)
        rk_nums = {int(num) for num, _ in rk_headings}
        rk_bases = [re.split(r"[:(]", title, 1)[0].strip().casefold() for _, title in rk_headings]
        rk_sec_re = re.compile(r"record-keeping(?:\.md)?`?\s+sections?\s+(\d+)(?:[–-](\d+))?", re.I)
        for rk_path in sorted(plugin.rglob("*")):
            if not rk_path.is_file() or "__pycache__" in rk_path.parts or rk_path.suffix not in (".md", ".py"):
                continue
            if rk_path.name == "lint.py":
                continue
            rk_rel = rk_path.relative_to(repo_root)
            rk_text = rk_path.read_text(encoding="utf-8", errors="replace")
            for rk_m in rk_sec_re.finditer(rk_text):
                for raw_num in (rk_m.group(1), rk_m.group(2)):
                    if raw_num and int(raw_num) not in rk_nums:
                        errors.append(
                            f"L3 out-of-range record-keeping section reference in {rk_rel}: {rk_m.group(0)!r}"
                        )
            for rk_m in re.finditer(r"record-keeping(?:\.md)?`?\s*→\s*([^\n]+)", rk_text):
                ref_rest = rk_m.group(1).strip().casefold()
                if not any(ref_rest.startswith(base) for base in rk_bases):
                    errors.append(
                        f"L3 unknown record-keeping heading reference in {rk_rel}: {rk_m.group(0)[:80]!r}"
                    )

    # L4: Schema <-> formats.md parity (when formats.md exists) & templates & sample-workspace
    formats_md = plugin / "rules/formats.md"
    if formats_md.is_file():
        fmt_text = formats_md.read_text(encoding="utf-8")
        for col in schema.COLUMNS:
            if col not in fmt_text:
                errors.append(f"L4 rules/formats.md missing canonical column {col!r}")
        for src in schema.FEEDBACK_SOURCES:
            if src not in fmt_text:
                errors.append(f"L4 rules/formats.md missing feedback source {src!r}")
        for kind in schema.LINK_KINDS:
            if kind not in fmt_text:
                errors.append(f"L4 rules/formats.md missing link kind {kind!r}")
        for design_path, _ in schema.DESIGN_FILES:
            if design_path not in fmt_text:
                errors.append(f"L4 rules/formats.md missing design file {design_path!r}")

    template_root = plugin / "templates/workspace"
    for expected in (
        "CLAUDE.md", "personal/profile.md", "personal/sources.md", "personal/team.md",
        "personal/glossary.md", "personal/design-taste.md", "memory/open-items.md",
        "memory/decisions.md", "memory/preferences.md", "records/meetings.md",
        "records/roadmap-snapshot.md", "records/watching.md",
    ):
        if not (template_root / expected).is_file():
            errors.append(f"L4 missing starter template: design-brain/templates/workspace/{expected}")

    sample_ws = repo_root / "sample-workspace"
    if sample_ws.is_dir():
        errors.extend(lint_workspace(sample_ws, check_dashboard=False, prefix="L4 sample-workspace: "))

    # L5: Python compilation + AST parameter shadowing + dashboard i18n
    py_files = sorted(p for p in plugin.rglob("*.py") if "__pycache__" not in p.parts)
    _check_python_ast(py_files, errors)
    _check_dashboard_i18n(errors)

    return errors


def lint_workspace(root: Path, *, check_dashboard: bool = True, prefix: str = "") -> list[str]:
    """Validate a designer workspace's records, IDs, filenames, Today coverage, and PII hygiene."""
    errors: list[str] = []
    root = root.resolve()

    # Run workbench/board in a clean subprocess pointed at `root` so module-level ROOT is exact.
    probe = (
        "import json, sys; "
        f"sys.path.insert(0, {str(SCRIPTS)!r}); "
        "import board, workbench; "
        "d = board.build_data(); "
        "print(json.dumps({'field_issues': d['field_issues'], 'requirements': d['requirements'], "
        "'owner': d['owner'], 'items': d['items'], 'decisions': d['decisions'], 'today': d['today']}))"
    )
    res = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(root),
        env={**os.environ, "DESIGN_BRAIN_WORKSPACE": str(root), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, timeout=15,
    )
    if res.returncode != 0:
        return [f"{prefix}L6 failed to parse workspace data: {res.stderr.strip() or res.stdout.strip()}"]
    data = json.loads(res.stdout)

    # L6a: Field names must be canonical English
    for issue in data["field_issues"]:
        errors.append(f"{prefix}L6 unrecognized field label in {issue['file']}:{issue['line']}: {issue['label']!r}")

    # L6b: Valid Column & unique requirement IDs
    seen_req_ids: dict[str, str] = {}
    for req in data["requirements"]:
        if req["column"] not in schema.COLUMNS:
            errors.append(f"{prefix}L6 invalid Column {req['column']!r} on requirement {req['name']!r}")
        rid = req.get("record_id")
        if rid:
            if rid in seen_req_ids:
                errors.append(f"{prefix}L6 duplicate requirement ID {rid!r} ({seen_req_ids[rid]} and {req['folder']})")
            seen_req_ids[rid] = req.get("folder") or req["name"]

    # L6c: Valid item Status per R-/W- type & unique IDs across active + archive
    seen_item_ids: set[str] = set()
    for item in data["items"]:
        iid = item["id"]
        if iid in seen_item_ids:
            errors.append(f"{prefix}L6 duplicate item ID {iid!r}")
        seen_item_ids.add(iid)
        allowed = schema.R_STATUSES if iid.startswith("R-") else schema.W_STATUSES
        if item["status"] not in allowed:
            errors.append(f"{prefix}L6 invalid status {item['status']!r} for {iid} (allowed: {allowed})")

    # L6d: Valid decision Status & optional stable ID uniqueness
    seen_dec_ids: dict[str, str] = {}
    for dec in data["decisions"]:
        st = dec["status"]
        base = st.split("(", 1)[0].strip()
        if base not in schema.DECISION_STATUSES:
            errors.append(f"{prefix}L6 invalid decision status {st!r} on {dec['title']!r}")
        did = dec.get("record_id") or ""
        if did:
            if not schema.DECISION_ID.fullmatch(did):
                errors.append(f"{prefix}L6 invalid decision ID {did!r} on {dec['title']!r} (expected D-NNN)")
            elif did in seen_dec_ids:
                errors.append(f"{prefix}L6 duplicate decision ID {did!r} ({seen_dec_ids[did]} and {dec['file']})")
            else:
                seen_dec_ids[did] = dec["file"]

    # L6e: outputs/ filenames & # Title
    outputs_dir = root / "outputs"
    if outputs_dir.is_dir():
        for out in sorted(outputs_dir.iterdir()):
            if out.name.startswith(".") or out.suffix == ".zip" or not out.is_file():
                continue
            if not schema.OUTPUT_FILENAME_RE.match(out.name):
                errors.append(f"{prefix}L6 invalid outputs/ filename (expected YYYY-MM-DD-lowercase-slug.md): {out.name}")
            elif out.suffix == ".md":
                first = out.read_text(encoding="utf-8", errors="replace").lstrip().splitlines()[:1]
                if not first or not first[0].startswith("# "):
                    errors.append(f"{prefix}L6 output file missing `# Title` first line: outputs/{out.name}")

    # L6f: memory/today.md structure when present
    today_path = root / "memory/today.md"
    if today_path.is_file() and today_path.read_text(encoding="utf-8").strip():
        today_data = data.get("today")
        if today_data and not today_data.get("generated"):
            errors.append(f"{prefix}L6 memory/today.md missing valid `> Generated YYYY-MM-DD HH:MM` marker")

    # L6g: Privacy / PII / Secret hygiene in workspace record files
    record_paths: list[Path] = []
    for sub in ("memory", "records", "personal"):
        d = root / sub
        if d.is_dir():
            record_paths.extend(p for p in sorted(d.rglob("*.md")) if p.is_file())
    ws_dir = root / "workspaces"
    if ws_dir.is_dir():
        for name in ("status.md", "decisions.md", "review-feedback.md"):
            record_paths.extend(p for p in sorted(ws_dir.rglob(name)) if p.is_file())
    if outputs_dir.is_dir():
        record_paths.extend(p for p in sorted(outputs_dir.glob("*.md")) if p.is_file())

    for rp in record_paths:
        rel = rp.relative_to(root)
        txt = rp.read_text(encoding="utf-8", errors="replace")
        for label, pat in schema.SECRET_PATTERNS:
            if pat.search(txt):
                errors.append(f"{prefix}L6 potential {label} leaked in {rel}")
        for label, pat in schema.PII_PATTERNS:
            if pat.search(txt):
                errors.append(f"{prefix}L6 potential customer PII ({label}) leaked in {rel}")

    # L6i: status.md Current situation conciseness (<= 80 words)
    if ws_dir.is_dir():
        for st_file in sorted(ws_dir.rglob("status.md")):
            txt = st_file.read_text(encoding="utf-8", errors="replace")
            sec = re.search(r"^## Current situation[ \t]*\n(.*?)(?=^## |\Z)", txt, re.M | re.S)
            if sec:
                words = re.findall(r"[A-Za-z0-9_'-]+|[\u4e00-\u9fff]", sec.group(1))
                if len(words) > 80:
                    errors.append(
                        f"{prefix}L6i status.md Current situation exceeds 80 words ({len(words)}): "
                        f"{st_file.relative_to(root)}"
                    )

    # L6j: personal/team.md must not list workspace owner under Others who come up
    owner_name = (data.get("owner") or "").strip()
    team_path = root / "personal/team.md"
    if owner_name and team_path.is_file():
        team_txt = team_path.read_text(encoding="utf-8", errors="replace")
        first_word = owner_name.split()[0]
        for others in re.finditer(r"^## Others who come up[ \t]*\n(.*?)(?=^## |\Z)", team_txt, re.M | re.S):
            for line in others.group(1).splitlines():
                if line.lstrip().startswith(("-", "|")) and (
                    re.search(rf"(?<!\w){re.escape(owner_name)}(?!\w)", line, re.I)
                    or (len(first_word) >= 3 and re.match(rf"^\s*[-|]\s*\*?\*?{re.escape(first_word)}\b", line, re.I))
                ):
                    errors.append(f"{prefix}L6j personal/team.md lists workspace owner {owner_name!r} under Others who come up")

    # L6k: processed dashboard supplements must record a `dashboard note` Update line in the same block
    items_path = root / "memory/open-items.md"
    if items_path.is_file():
        items_txt = items_path.read_text(encoding="utf-8", errors="replace")
        heads = list(schema.ITEM_HEAD.finditer(items_txt))
        for idx, hm in enumerate(heads):
            end = heads[idx + 1].start() if idx + 1 < len(heads) else len(items_txt)
            block = items_txt[hm.start():end]
            if "- Supplement:" in block and "(processed)" in block:
                if not re.search(r"^- Update:.*dashboard note", block, re.M | re.I):
                    errors.append(
                        f"{prefix}L6k {hm.group(1)} has a (processed) Supplement without a `dashboard note` Update line"
                    )

    # L6l: memory/today.md Top items should not cite a closed item ID as still open/waiting
    if today_path.is_file():
        closed_ids = {i["id"]: i["status"] for i in data["items"] if not i["open"] and not i["proposed"]}
        t_txt = today_path.read_text(encoding="utf-8", errors="replace")
        top_sec = re.search(r"^## Top items[ \t]*\n(.*?)(?=^## |\Z)", t_txt, re.M | re.S)
        if top_sec:
            count = len(re.findall(r"^\d+\. ", top_sec.group(1), re.M))
            generated = re.search(r"^> Generated (\d{4}-\d\d-\d\d)", t_txt, re.M)
            reason = re.search(r"^## Why today\s+([0-9-]+) · [^\s]", t_txt, re.M)
            if count > 4 or (count == 4 and (not reason or not generated or reason[1] != generated[1])):
                errors.append(f"{prefix}L6l memory/today.md needs up to three priorities or a dated fourth reason")
        if top_sec and closed_ids:
            resolved_hint = re.compile(r"(?<!not )(?<!n't )(?<!hasn't )(?<!haven't )\b(?:done|replied|settled|closed|confirmed|resolved|answered|complete(?:d)?)\b|(?<!未)(?:已回复|已完成|已确认|已解决)", re.I)
            for line in top_sec.group(1).splitlines():
                for iid in re.findall(r"\b[RW]-\d+\b", line):
                    if iid in closed_ids and not resolved_hint.search(line):
                        errors.append(
                            f"{prefix}L6l memory/today.md Top items cites closed item {iid} ({closed_ids[iid]}) without noting it is resolved"
                        )

    # L6m: ux-flow.md language-neutral IDs (J1 (Must), J1.threat, state:empty) are well formed
    if ws_dir.is_dir():
        for flow in sorted(ws_dir.rglob("ux-flow.md")):
            rel = flow.relative_to(root)
            for problem in studio.flow_ids(flow.read_text(encoding="utf-8", errors="replace"))["problems"]:
                errors.append(f"{prefix}L6m {rel}: {problem}")

    # L6h: dashboard.html embedded JSON validity
    if check_dashboard:
        dash = root / "dashboard.html"
        if not dash.is_file():
            errors.append(f"{prefix}L6 dashboard.html missing (run build-dashboard.py)")
        else:
            page = dash.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"^[ \t]*(?:let|const|var)\s+DATA\s*=\s*", page, re.M)
            if not m:
                errors.append(f"{prefix}L6 dashboard.html missing DATA payload")
            else:
                try:
                    payload, _ = json.JSONDecoder().raw_decode(page[m.end():])
                    if not isinstance(payload, dict):
                        errors.append(f"{prefix}L6 dashboard.html DATA is not a JSON object")
                except ValueError as exc:
                    errors.append(f"{prefix}L6 dashboard.html DATA invalid JSON: {exc}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="store_true", help="lint the Design Brain plugin repository")
    parser.add_argument("--workspace", metavar="ROOT", help="lint a designer workspace folder")
    parser.add_argument("--no-dashboard", action="store_true", help="skip dashboard.html check in --workspace mode")
    args = parser.parse_args()
    if not args.repo and not args.workspace:
        args.repo = True

    errors: list[str] = []
    if args.repo:
        errors.extend(lint_repo(REPO))
    if args.workspace:
        errors.extend(lint_workspace(Path(args.workspace), check_dashboard=not args.no_dashboard))

    if errors:
        for err in errors:
            print(f"FAIL {err}", file=sys.stderr)
        print(f"Lint failed with {len(errors)} error(s).", file=sys.stderr)
        return 1
    print("PASS lint")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
