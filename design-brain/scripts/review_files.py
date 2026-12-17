"""Locate review copies and package explicitly cited evidence without scanning outputs."""
import json
import os
import re
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from wb_records import _strip_fences

DOCUMENTS = ("review-lofi.md", "ux-flow.md", "handoff-spec.md")
LINK = re.compile(r"\]\(\s*<?(?P<url>[^<>\s()]+)>?(?:\s+\"[^\"\n]*\")?\s*\)")
PAGES = ("prototype-lofi/index.html", "prototype-hifi/index.html")
FILES = ("behavior-checks.json", "behavior-results.json", "verification.json", "keyboard.log")
IMAGES = (".png", ".jpg", ".jpeg", ".webp")


def regular(path, base):
    """Check every component, including the outputs directory itself."""
    if not path.is_relative_to(base):
        return False
    current = base
    for part in path.relative_to(base).parts:
        current = current / part
        if part.startswith((".", "_")) or part in ("personal", "memory", "records") or current.is_symlink():
            return False
    return path.is_file()


def _references(root, folder):
    for name in DOCUMENTS:
        doc = folder / name
        if not regular(doc, folder):
            continue
        text = doc.read_text(encoding="utf-8")
        visible = re.sub(r"`[^`\n]*`", lambda m: " " * len(m[0]), _strip_fences(text))
        for match in LINK.finditer(visible):
            try:
                url = urlsplit(match["url"])
            except ValueError:
                continue
            path = unquote(url.path)
            if (url.scheme or url.netloc or not path or Path(path).is_absolute()
                    or "\\" in path or "\x00" in path):
                continue
            target = Path(os.path.abspath(folder / path))
            if target.is_relative_to(root / "outputs") or target.is_relative_to(folder / "review"):
                yield name, text, match.span("url"), url, target


def _bundle(path):
    if path.parent.name in ("prototype-lofi", "prototype-hifi") and path.name == "index.html":
        return path.parent.parent
    if path.name in FILES:
        return path.parent
    return None


def linked_reviews(root, folder, refs=None):
    """Only follow an exact review link. Never discover reviews by name across requirements."""
    root, folder = Path(root).absolute(), Path(folder).absolute()
    local = folder / "review"
    if regular(local / "behavior-checks.json", folder) or regular(local / "behavior-results.json", folder):
        yield local
    seen = set()
    if refs is None:
        refs = _references(root, folder)
    for _, _, _, _, path in refs:
        base = _bundle(path)
        if not base or base in seen or base.is_relative_to(folder):
            continue
        if (base == root / "outputs" or not regular(base / "behavior-checks.json", root)
                or not regular(base / "behavior-results.json", root)):
            if path.name in ("behavior-checks.json", "behavior-results.json"):
                raise ValueError("Cannot read the linked review plan and receipt. Check the review links.")
            continue
        seen.add(base)
        yield base


def package_reviews(root, folder, included):
    """Return extra files and archive-only Markdown rewrites for older external reviews."""
    root, folder = Path(root).absolute(), Path(folder).absolute()
    refs = list(_references(root, folder))
    if not refs:
        return [], {}
    copies = {}
    included_paths = {rel for _, rel in included}
    used = {rel.split("/")[0].casefold() for rel in included_paths}
    for base in linked_reviews(root, folder, refs):
        if base.is_relative_to(folder):
            continue
        # Require an explicit review link and a matching source before moving files
        # across the workspace boundary. Never import the whole review directory.
        from asset_health import file_id
        receipt = json.loads((base / "behavior-results.json").read_text(encoding="utf-8"))
        sources = receipt.get("sources") if isinstance(receipt, dict) else None
        anchor = "discovery.md" if isinstance(sources, dict) and "discovery.md" in sources else "ux-flow.md"
        if (not isinstance(sources, dict) or not regular(folder / anchor, folder)
                or sources.get(anchor) != file_id(folder / anchor)):
            raise ValueError("Review evidence cannot be matched to this requirement. Recheck before export.")
        dest = "review"
        n = 1
        while dest in used:
            n += 1
            dest = f"review-{n}"
        used.add(dest)
        copies[base] = dest
    extras, edits = {}, {}
    for name, text, span, url, path in refs:
        if path.is_relative_to(folder):
            if path.relative_to(folder).as_posix() not in included_paths:
                raise ValueError(f"Review file missing from export: {path.name}")
            continue
        base = _bundle(path) or path.parent
        if base not in copies:
            if _bundle(path):
                raise ValueError("Cannot safely include the linked review. Check its receipt before export.")
            continue
        rel = path.relative_to(base).as_posix()
        if rel not in PAGES + FILES and path.suffix.lower() not in IMAGES:
            continue
        if not regular(path, root):
            raise ValueError(f"Missing or unsafe review evidence: {path.name}")
        dest = copies[base] + "/" + rel
        extras[dest] = path
        replacement = url._replace(path=quote(dest)).geturl()
        edits.setdefault(name, (text, []))[1].append((*span, replacement))
    rewrites = {}
    for name, (text, replacements) in edits.items():
        for start, end, replacement in reversed(replacements):
            text = text[:start] + replacement + text[end:]
        rewrites[name] = text
    return [(path, dest) for dest, path in extras.items()], rewrites
