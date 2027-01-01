"""Stage the backlog change of the given items only: each item's file, docs/backlog/<folder>/<ID>.md (changed,
added, moved or removed). Another ticket's uncommitted change stays in the folder, out of the commit.
docs/backlog/index.md changes only when a folder is added or moved: it is then staged by name.
An ID with no item file, in the last commit or in the folder, stops the script: nothing is staged.

Usage:
    python scripts/stage_backlog.py D30 S72   # then git diff --cached, then git commit
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8")


def main(ids):
    paths = set(_git("ls-files", "docs/backlog").split())
    paths |= {p.relative_to(ROOT).as_posix() for p in (ROOT / "docs/backlog").glob("*/*.md")}
    files = {i: sorted(p for p in paths if Path(p).name == f"{i}.md") for i in ids}
    unknown = [i for i in ids if not files[i]]
    if unknown:
        sys.exit(f"no item file in docs/backlog/ for: {', '.join(unknown)}; nothing staged")
    _git("add", "--", *[p for i in ids for p in files[i]])
    print(_git("diff", "--cached", "--stat"), end="")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
