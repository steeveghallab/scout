"""Stage the backlog change of the given items only: each docs/backlog/<ID>.md, and in docs/backlog/index.md
only the lines whose ID cell is one of the IDs (changed, added, moved or removed), every other line as in
HEAD. Another ticket's uncommitted change stays in the folder, out of the commit.

A line keeps its place from the folder's index.md: it goes under the nearest line above it that the
staged file holds too (an item's line, found by its ID, or a line found once by its text). A table's header,
the same in every table, is found by the nearest title above it.
An ID with no line in index.md, in HEAD or in the folder, and no item file, stops the script: nothing is staged.

Usage:
    python scripts/stage_backlog.py D30 S72   # then git diff --cached, then git commit
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
INDEX = "docs/backlog/index.md"


def _git(*args, stdin=None):
    return subprocess.run(["git", *args], cwd=ROOT, input=stdin, capture_output=True, check=True).stdout


def _id(line):
    """The ID cell of an index line (`|  | D30 | … |`), or None for any other line."""
    cells = line.split("|")
    return cells[2].strip() if line.startswith("|") and len(cells) > 3 else None


def _key(line, lines):
    """Where a line is in `lines`: found by its ID, or by its text when that text is there once."""
    issue = _id(line)
    if issue:
        found = [n for n, other in enumerate(lines) if _id(other) == issue]
    else:
        found = [n for n, other in enumerate(lines) if other == line] if line.strip() else []
    return found[0] if len(found) == 1 else None


def _place(n, lines, result):
    """Where line `n` of `lines` is in `result`, or None. A table's separator row (`|---|`) is the first one
    under the table's title: the nearest line above it that starts with `#`."""
    if _id(lines[n]) != "---":
        return _key(lines[n], result)
    title = next((line for line in reversed(lines[:n]) if line.startswith("#")), "")
    at = _key(title, result)
    if at is None:
        return None
    for m in range(at + 1, len(result)):
        if result[m].startswith("#"):
            return None
        if _id(result[m]) == "---":
            return m
    return None


def staged_index(head, folder, ids):
    """`head` with the lines of `ids` as `folder` holds them, each under the same line as in `folder`."""
    result = [line for line in head if _id(line) not in ids]
    for n, line in enumerate(folder):
        if _id(line) not in ids:
            continue
        above = next((at for at in (_place(m, folder, result) for m in reversed(range(n))) if at is not None), -1)
        result.insert(above + 1, line)
    return result


def main(ids):
    head = _git("show", f"HEAD:{INDEX}").decode("utf-8").replace("\r\n", "\n")
    folder = (ROOT / INDEX).read_text(encoding="utf-8").replace("\r\n", "\n")
    head_lines, folder_lines = head.split("\n"), folder.split("\n")
    tracked = _git("ls-files", "docs/backlog").decode("utf-8").split()
    unknown = [i for i in ids if not any(_id(line) == i for line in head_lines + folder_lines)
               and f"docs/backlog/{i}.md" not in tracked and not (ROOT / f"docs/backlog/{i}.md").exists()]
    if unknown:
        sys.exit(f"no line in {INDEX} and no item file for: {', '.join(unknown)}; nothing staged")
    staged = "\n".join(staged_index(head_lines, folder_lines, set(ids))).encode("utf-8")
    blob = _git("hash-object", "-w", "--stdin", f"--path={INDEX}", stdin=staged).decode().strip()
    _git("update-index", "--cacheinfo", f"100644,{blob},{INDEX}")
    _git("add", "--", *[f"docs/backlog/{i}.md" for i in ids
                         if (ROOT / f"docs/backlog/{i}.md").exists() or f"docs/backlog/{i}.md" in tracked])
    print(_git("diff", "--cached", "--stat").decode("utf-8"), end="")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
