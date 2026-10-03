"""Split docs/backlog.md into docs/backlog/: one file per item, named by its Issue ID, holding its
table header and its row unchanged; and docs/backlog/index.md, which is backlog.md with each item
row replaced by one line: #, ID, title (plugin: what is wrong today), status, depends on.

Run: python scripts/split_backlog.py — after any change to backlog.md; it rewrites docs/backlog/.
"""
import re
from pathlib import Path

DOCS = Path(__file__).parent.parent / "docs"
OUT = DOCS / "backlog"
HEADER = "| # | Issue |"


def cells_of(line):
    """The 11 cells of an item row, or None for any other line."""
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if not line.startswith("|") or len(cells) != 11 or cells[0] == "#" or cells[0].startswith("---"):
        return None
    return cells


def title_of(cells):
    """Plugin, then the bold start of Today, or its first sentence when it has none."""
    today = cells[4]
    bold = re.match(r"\*\*(.+?)\*\*", today)
    what = bold.group(1) if bold else re.split(r"(?<!e\.g\.)(?<!i\.e\.)(?<=[.!?])\s", today, maxsplit=1)[0]
    return f"{cells[2]}: {what.rstrip('.')}"


def write(path, lines):
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


lines = (DOCS / "backlog.md").read_text(encoding="utf-8").splitlines()
OUT.mkdir(exist_ok=True)
for old in OUT.glob("*.md"):
    old.unlink()
index, header, items = [], [], 0
for n, line in enumerate(lines):
    cells = cells_of(line)
    if cells:
        write(OUT / f"{cells[1]}.md", header + [line])
        index.append(f"| {cells[0]} | {cells[1]} | {title_of(cells)} | {cells[10]} | {cells[9]} |")
        items += 1
    elif line.startswith(HEADER):
        header = [line]
        index.append("| # | ID | Title | Status | Depends on |")
    elif line.startswith("|---") and n and lines[n - 1].startswith(HEADER):
        header.append(line)
        index.append("|---|---|---|---|---|")
    else:
        index.append(line)
write(OUT / "index.md", index)
print(f"{items} items written to {OUT}")
