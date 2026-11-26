#!/usr/bin/env python3
"""Generate dashboard.html in the designer's workspace.

board.py assembles the data (reading only the workspace files); this fills the template and writes dashboard.html.
To change what the page shows, change the source files and run this again. Never edit dashboard.html by hand.

Usage: python3 <plugin>/scripts/build-dashboard.py [--root <workspace>]   (default: current directory)
"""
import os
import sys

if "--root" in sys.argv:
    os.environ["DESIGN_BRAIN_WORKSPACE"] = os.path.abspath(sys.argv[sys.argv.index("--root") + 1])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import board  # noqa: E402


def main():
    data = board.write_page()
    print(f"dashboard.html generated: {len(data['requirements'])} requirements, {len(data['items'])} items, "
          f"{len(data['outputs'])} outputs ({board.PAGE})")
    issues = data.get("field_issues") or []
    if issues:
        print("\nUnrecognized field names (the dashboard can't read these lines). Field names and fixed values stay "
              "exactly in English as in <plugin>/rules/formats.md; only the text after them follows the designer's "
              "language. Fix each line, then run this again:")
        for issue in issues:
            print(f"  {issue['path']}")
            for field in issue["fields"]:
                print(f"    line {field['line']}: {field['label']}")


if __name__ == "__main__":
    main()
