"""
scripts/db_dump.py — export data/scout.db to a text file for git sync.

Run this before switching laptops (or at the end of a work session), then
commit + push data/scout_dump.sql as you would any other file. On the other
laptop: git pull, then run scripts/db_restore.py.

data/scout.db itself is never committed — it's a binary file and git can't
merge two divergent copies. The .sql dump is plain text, so a real conflict
(writes on both laptops without syncing in between) shows up as an ordinary,
visible git merge conflict instead of silent data loss.

Usage:
    python scripts/db_dump.py
"""

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402


def main() -> None:
    if not db.DB_PATH.exists():
        print(f"ERROR: {db.DB_PATH} doesn't exist — nothing to dump. "
              f"Run scripts/build_jobs_db.py first.")
        sys.exit(1)

    conn = sqlite3.connect(db.DB_PATH)
    with db.DUMP_PATH.open("w", encoding="utf-8") as f:
        for line in conn.iterdump():
            f.write(f"{line}\n")
    conn.close()

    size_kb = db.DUMP_PATH.stat().st_size / 1024
    print(f"Dumped {db.DB_PATH} -> {db.DUMP_PATH} ({size_kb:,.0f} KB)")
    print("Next: git add data/scout_dump.sql, commit, and push.")


if __name__ == "__main__":
    main()
