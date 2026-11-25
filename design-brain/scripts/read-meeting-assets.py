#!/usr/bin/env python3
"""Print the summary, My Notes, and their links from a saved meeting result."""

import argparse
import json
from pathlib import Path


FIELDS = {
    "meeting_summary": ("summary_markdown", "summary_doc_url"),
    "my_notes": ("content_markdown", "file_link"),
}


def meeting_result(data):
    if isinstance(data, dict):
        if data.get("isError"):
            raise ValueError("The saved result contains a meeting asset retrieval error.")
        structured = data.get("structuredContent")
        if isinstance(structured, dict):
            return structured
        if not isinstance(data.get("content"), list):
            return data
        data = data["content"]

    # Some hosts save the MCP text blocks instead of the response object.
    if isinstance(data, list):
        for block in data:
            if not isinstance(block, dict) or block.get("type") != "text":
                continue
            try:
                result = json.loads(block.get("text", ""))
            except (TypeError, ValueError):
                continue
            if isinstance(result, dict):
                return result
    raise ValueError("Expected a meeting assets object or MCP text blocks containing one.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="file containing the saved get_meeting_assets result")
    args = parser.parse_args()
    try:
        with args.file.open(encoding="utf-8") as stream:
            data = json.load(stream)
    except (OSError, ValueError):
        parser.exit(1, "Could not read the saved meeting assets file as JSON.\n")
    try:
        assets = meeting_result(data)
    except ValueError as error:
        parser.exit(1, f"{error}\n")

    selected = {}
    for section, fields in FIELDS.items():
        values = assets.get(section)
        if not isinstance(values, dict):
            values = {}
        selected[section] = {field: values[field] for field in fields if isinstance(values.get(field), str)}
    print(json.dumps(selected, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
