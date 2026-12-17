#!/usr/bin/env python3
"""Package the App Creator workspace ZIP for the zoom-design-brain App (dg01).

Run hosting/build-release.py first; it writes functions/zoom-design-brain/release.ts.
This script copies the service (index.ts, release.ts) and the App Creator project files
(hosting/appcreator/) into a workspace laid out as App Creator expects (everything under
source/), runs a clean `npm ci` + `npm run build` there, and writes
hosting/.appcreator-out/workspace.zip (not committed). Import it with
`app-creator session workspace import`.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HOSTING = os.path.dirname(os.path.abspath(__file__))
FUNC = os.path.join(HOSTING, "functions", "zoom-design-brain")
PROJECT = os.path.join(HOSTING, "appcreator")
OUT_DIR = os.path.join(HOSTING, ".appcreator-out")
OUT = os.path.join(OUT_DIR, "workspace.zip")

# ZIP path -> local file
FILES = {
    "source/index.ts": os.path.join(FUNC, "index.ts"),
    "source/release.ts": os.path.join(FUNC, "release.ts"),
    "source/package.json": os.path.join(PROJECT, "package.json"),
    "source/package-lock.json": os.path.join(PROJECT, "package-lock.json"),
    "source/serverless.toml": os.path.join(PROJECT, "serverless.toml"),
    "source/.gitignore": os.path.join(PROJECT, "gitignore"),
    "source/scripts/check-release.mjs": os.path.join(PROJECT, "scripts", "check-release.mjs"),
}


def main() -> int:
    missing = [src for src in FILES.values() if not os.path.isfile(src)]
    if missing:
        print("Missing: " + ", ".join(missing) + " (run hosting/build-release.py first)", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        for path, src in FILES.items():
            dst = os.path.join(tmp, path)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
        source = os.path.join(tmp, "source")
        for cmd in (["npm", "ci", "--include=dev"], ["npm", "run", "build"]):
            result = subprocess.run(cmd, cwd=source, capture_output=True, text=True)
            if result.returncode != 0:
                print(result.stdout + result.stderr, file=sys.stderr)
                print(f"{' '.join(cmd)} failed", file=sys.stderr)
                return 1
            if cmd[1] == "run":
                print(result.stdout.strip().splitlines()[-1])
    os.makedirs(OUT_DIR, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(FILES):
            info = zipfile.ZipInfo(path, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(FILES[path], "rb") as f:
                zf.writestr(info, f.read())
    print(f"Wrote {os.path.relpath(OUT, os.path.dirname(HOSTING))}: {os.path.getsize(OUT):,} bytes, {len(FILES)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
