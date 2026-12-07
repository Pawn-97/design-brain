#!/usr/bin/env python3
"""Single CI entrypoint: runs static/repo lint, workspace self-tests, and Codex package verification."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parents[1]


def run(name: str, cmd: list[str]) -> None:
    print(f"==> {name}", flush=True)
    res = subprocess.run(
        cmd,
        cwd=str(REPO),
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    if res.returncode != 0:
        raise SystemExit(res.returncode)


def main() -> int:
    run("Repo & schema lint", [sys.executable, str(SCRIPTS / "lint.py"), "--repo"])
    run("Workspace & dashboard selftest", [sys.executable, str(SCRIPTS / "selftest.py")])
    run("Codex package build & selftest", [sys.executable, str(SCRIPTS / "build-codex.py"), "--check-only"])
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
