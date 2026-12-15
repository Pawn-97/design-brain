#!/usr/bin/env python3
"""Self-contained exploration drafts and independent references in requirement folders."""
import argparse
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import re
import sys
import uuid

SLUG = r"[a-z0-9][a-z0-9-]{0,59}"
REFERENCE = re.compile(r"exploration-(" + SLUG + r")\.html")
TITLE = re.compile(r"<title(?:\s[^>]*)?>(.*?)</title\s*>", re.I | re.S)
MAX_BYTES = 50 * 1024 * 1024


def _page_title(page):
    # Never rewrite a title inside an SVG, script template or body in a legacy draft.
    head = re.split(r"<(?:/head|body|svg|script|template)\b", page[:16384], 1, flags=re.I)[0]
    return TITLE.search(head)


def directory():
    from wb_records import ROOT
    folder = Path(ROOT).resolve() / ".design-brain/drafts"
    if folder.resolve() != folder:
        raise ValueError("Invalid draft directory.")
    return folder


def preview_path(name, folder=""):
    """Only serve a named draft or a top-level snapshot from a real requirement."""
    from wb_records import workspace_file_path
    if not folder:
        return path_for(name)
    if not re.fullmatch(SLUG, name):
        raise ValueError("Invalid exploration name.")
    status = Path(workspace_file_path(folder + "/status.md"))
    path = Path(workspace_file_path(folder + f"/exploration-{name}.html"))
    if path != status.parent / f"exploration-{name}.html" or status.name != "status.md":
        raise ValueError("Invalid reference path.")
    return path


def path_for(name, requirement=""):
    if not isinstance(name, str) or not re.fullmatch(SLUG, name):
        raise ValueError("Give a short lowercase exploration slug.")
    if requirement:
        from wb_index import _folder_requirement
        from wb_records import workspace_folder_path
        req = _folder_requirement(requirement)
        path = Path(workspace_folder_path(req["folder"])) / f"exploration-{name}.html"
    else:
        path = directory() / f"{name}.html"
    if path.is_symlink():
        raise ValueError("Invalid exploration path.")
    return path


def content(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_BYTES:
        raise ValueError("Exploration unavailable. Refresh and try again.")
    return path.read_bytes().decode("utf-8")


def _card(path, name):
    try:
        if path.is_symlink() or not path.is_file():
            return None
        stamp = path.stat().st_mtime
        with path.open("rb") as stream:
            title = _page_title(stream.read(16384).decode("utf-8", "replace"))
        title = " ".join(html.unescape(title[1]).split()) if title else ""
        return {"name": name, "title": title[:200] or name.replace("-", " "),
                "updated": datetime.fromtimestamp(stamp, timezone.utc).isoformat()}
    except OSError:
        return None


def catalog(requirements):
    """Derive links from existing snapshots. No index to maintain or migrate."""
    try:
        pages = list(directory().glob("*.html"))
    except (OSError, ValueError):
        pages = []
    cards = {}
    for path in pages:
        if re.fullmatch(SLUG, path.stem) and (card := _card(path, path.stem)):
            cards[path.stem] = dict(card, links=[])
    from wb_records import workspace_folder_path
    for req in requirements:
        refs = []
        for file in req.get("files", []):
            filename = Path(file["path"]).name
            match = REFERENCE.fullmatch(filename)
            if not match:
                continue
            try:
                ref = _card(Path(workspace_folder_path(req["folder"])) / filename, match[1])
            except ValueError:
                continue
            if ref:
                refs.append(dict(ref, path=file["path"]))
                if match[1] in cards:
                    cards[match[1]]["links"].append(req["id"])
        if refs:
            req["explorations"] = refs
    return sorted(cards.values(), key=lambda item: item["updated"], reverse=True)


def _store(path, text):
    from wb_records import _write
    if path.exists():
        if content(path) == text:
            return
        raise ValueError("Name already used. Give this alternative a different name.")
    _write(path, text)


def _remove(path):
    # Keep a recoverable copy outside the gallery. Reserve deleted slugs so that a new
    # design never inherits an earlier design's links.
    trash = directory() / ".removed"
    if trash.is_symlink():
        raise ValueError("Invalid recovery directory.")
    trash.mkdir(exist_ok=True, parents=True)
    path.rename(trash / f"{path.name}.{uuid.uuid4().hex}")


def change(action, name, *, requirement="", title="", text=""):
    import history
    from wb_records import ROOT, workspace_lock, _write
    if bool(requirement) != (action in ("keep", "unlink")):
        raise ValueError("Choose a requirement only when linking or unlinking.")
    with workspace_lock():
        path = path_for(name, requirement)
        if action == "save":
            if not text.strip() or len(text.encode()) > MAX_BYTES:
                raise ValueError("Provide a self-contained HTML page up to 50 MB.")
            path.parent.mkdir(exist_ok=True, parents=True)
            if any((path.parent / ".removed").glob(path.name + ".*")):
                raise ValueError("An earlier exploration used this name. Pick a new slug.")
            history._ignore_in_designer_git(ROOT)
            _store(path, text)
        elif action == "keep":
            _store(path, content(path_for(name)))
        elif action in ("delete", "unlink"):
            if not path.is_file():
                raise ValueError("Exploration unavailable. Refresh and try again.")
            directory().mkdir(exist_ok=True, parents=True)
            history._ignore_in_designer_git(ROOT)
            _remove(path)
        elif action == "rename":
            title = " ".join(title.split())
            if not 1 <= len(title) <= 200:
                raise ValueError("Give a title of 1 to 200 characters.")
            page = content(path)
            tag = "<title>" + html.escape(title) + "</title>"
            existing = _page_title(page)
            head = re.search(r"<head\b[^>]*>", page, re.I)
            doctype = re.match(r"\s*<!doctype[^>]*>", page, re.I)
            if existing:
                page = page[:existing.start()] + tag + page[existing.end():]
            else:
                anchor = head or doctype
                start = anchor.end() if anchor else 0
                page = page[:start] + tag + page[start:]
            _write(path, page)
        else:
            raise ValueError("Unknown exploration action.")
        return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("save", "list", "keep", "rename", "delete", "unlink", "create"))
    parser.add_argument("--name", default="")
    parser.add_argument("--root", default=".")
    parser.add_argument("--requirement", default="")
    parser.add_argument("--query", default="")
    parser.add_argument("--title", default="")
    parser.add_argument("--product", default="")
    parser.add_argument("--quarter")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if not (root / "personal/profile.md").is_file():
        parser.error("Provide a workspace.")
    os.environ["DESIGN_BRAIN_WORKSPACE"] = str(root)
    import workbench
    try:
        if args.action == "list":
            from wb_index import _folder_requirement
            reqs = workbench.parse_requirements()
            cards = catalog(reqs)
            if args.requirement:
                req = _folder_requirement(args.requirement, reqs)
                cards = req.get("explorations", [])
            terms = args.query.casefold().split()
            titles = {r["id"]: r["name"] for r in reqs}
            results = []
            for card in cards:
                links = [f"{rid} {titles[rid]}" for rid in card.get("links", [])]
                index = " ".join([card["title"], card["name"], *links]).casefold()
                if all(t in index for t in terms):
                    file = ("workspaces/" + card["path"] if args.requirement
                            else f".design-brain/drafts/{card['name']}.html")
                    results.append(dict(card, path=file))
            print(json.dumps(results, ensure_ascii=False))
        elif args.action == "create":
            if not args.name or args.requirement:
                raise ValueError("Choose one exploration to create a new requirement.")
            print(workbench.new_requirement(args.title, args.product, args.quarter, exploration=args.name))
        else:
            print(change(args.action, args.name, requirement=args.requirement, title=args.title,
                         text=sys.stdin.read() if args.action == "save" else ""))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
