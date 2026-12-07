#!/usr/bin/env python3
"""Build and self-test the Codex plugin and its local marketplace from the source."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1]
OUTPUT = SOURCE.parent / "dist" / "codex"
MARKETPLACE = "design-brain-local"
CORE = ("skills", "rules", "shared", "scripts", "templates")


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(destination):
    source_manifest = json.loads((SOURCE / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    name = source_manifest["name"]
    plugin = destination / "plugins" / name
    for directory in CORE:
        src_dir = SOURCE / directory
        if src_dir.is_dir():
            shutil.copytree(
                src_dir, plugin / directory,
                ignore=shutil.ignore_patterns(".DS_Store", "__pycache__", "*.pyc", "build-codex.py"),
            )
    if (SOURCE / "README.md").is_file():
        shutil.copy2(SOURCE / "README.md", plugin / "README.md")
    if (SOURCE / "codex/AGENTS.md").is_file():
        shutil.copy2(SOURCE / "codex/AGENTS.md", plugin / "AGENTS.md")
    if (SOURCE / "codex/workspace-AGENTS.md").is_file():
        shutil.copy2(SOURCE / "codex/workspace-AGENTS.md", plugin / "templates/workspace/AGENTS.md")
    shutil.copy2(SOURCE / ".mcp.json", plugin / ".mcp.json")

    manifest = {field: source_manifest[field] for field in ("name", "version", "description", "author", "keywords")}
    manifest.update({
        "skills": "./skills/",
        "mcpServers": "./.mcp.json",
        "interface": {
            "displayName": "Design Brain",
            "shortDescription": "Take Zoom product requirements from discovery to a clickable prototype.",
            "longDescription": manifest["description"],
            "developerName": manifest["author"]["name"],
            "category": "Productivity",
            "capabilities": ["Interactive", "Read", "Write"],
            "defaultPrompt": ["Set up this Design Brain workspace.", "Open my Design Brain dashboard."],
        },
    })
    write_json(plugin / ".codex-plugin/plugin.json", manifest)
    write_json(destination / ".agents/plugins/marketplace.json", {
        "name": MARKETPLACE,
        "interface": {"displayName": "Design Brain (Local)"},
        "plugins": [{
            "name": name,
            "source": {"source": "local", "path": f"./plugins/{name}"},
            "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
            "category": "Productivity",
        }],
    })
    subprocess.run(
        [sys.executable, str(plugin / "scripts/selftest.py")],
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, check=True,
    )
    return name, manifest["version"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true", help="also install the new build in local Codex")
    parser.add_argument("--check-only", action="store_true", help="build and self-test in a temp dir without writing dist/")
    args = parser.parse_args()

    if args.check_only:
        with tempfile.TemporaryDirectory(prefix="codex-check-") as temporary:
            name, version = build(Path(temporary) / "new")
        print(f"Verified Codex build {name} {version}")
        return

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".codex-build-", dir=OUTPUT.parent) as temporary:
        staging = Path(temporary) / "new"
        name, version = build(staging)

        previous = Path(temporary) / "previous"
        if OUTPUT.exists():
            OUTPUT.rename(previous)
        try:
            staging.rename(OUTPUT)
        except OSError:
            if previous.exists() and not OUTPUT.exists():
                previous.rename(OUTPUT)
            raise

    print(f"Built {name} {version}: {OUTPUT}")
    if args.install:
        subprocess.run(["codex", "plugin", "marketplace", "add", str(OUTPUT)], check=True)
        subprocess.run(["codex", "plugin", "add", f"{name}@{MARKETPLACE}"], check=True)
    else:
        print(f'codex plugin marketplace add "{OUTPUT}"')
        print(f"codex plugin add {name}@{MARKETPLACE}")


if __name__ == "__main__":
    main()
