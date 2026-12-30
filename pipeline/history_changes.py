"""Describe how the history and records CSVs differ from the last commit, for the weekly pull request.

The record scripts date every row with the day they ran. A file where only that date changed is put back
as it was, so a week without news does not open a pull request.

    python pipeline/history_changes.py
"""

import csv
import io
import subprocess
from difflib import unified_diff
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
MAX_LINES = 150  # for each file; GitHub limits how long a description can be


def undated(content):
    """The file's lines without the as_of column."""
    rows = list(csv.reader(io.StringIO(content)))
    skip = rows[0].index("as_of") if "as_of" in rows[0] else None
    return [",".join(cell for i, cell in enumerate(row) if i != skip) for row in rows]


def changes(before, after):
    """The lines removed and added, ignoring the as_of dates."""
    diff = list(unified_diff(undated(before), undated(after), lineterm="", n=0))[2:]
    return [line for line in diff if not line.startswith("@@")]


def main():
    print("Rebuilt from Wikipedia by the \"Refresh history and records\" workflow. Check that the changes look right, "
          "then merge to publish them.\n\nThe next weekly run replaces this branch, so do not add commits to it.")
    for path in sorted(DATA.glob("*.csv")):
        shown = subprocess.run(["git", "show", f"HEAD:data/{path.name}"], cwd=DATA.parent, check=True, capture_output=True)
        before = shown.stdout.decode()
        lines = changes(before, path.read_text(encoding="utf-8"))
        if not lines:
            path.write_bytes(shown.stdout)
            continue
        print(f"\n### {path.name}\n\n~~~diff")
        print("\n".join(line[:200] for line in lines[:MAX_LINES]))
        print("~~~")
        if len(lines) > MAX_LINES:
            print(f"\nand {len(lines) - MAX_LINES} more lines")


if __name__ == "__main__":
    main()
