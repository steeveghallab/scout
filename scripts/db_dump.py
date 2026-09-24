"""
scripts/db_dump.py — export data/scout.db to data/scout_dump.sql, the file git syncs.

Runs before every commit (the `db-dump` pre-commit hook) and at the end of scripts/daily.py.
data/scout.db itself is never committed — it's binary and git can't merge two copies.

It refuses to write when that would overwrite work from the other laptop:
- the dump in git is newer than this laptop's database  -> run scripts/db_restore.py first
- both laptops changed since the last sync             -> choose: db_restore.py (take the
  other laptop's version; this one is backed up) or db_dump.py --force (keep this laptop's)

Usage:
    python scripts/db_dump.py
    python scripts/db_dump.py --force   # overwrite the dump with this laptop's database
    python scripts/db_dump.py --hook    # pre-commit mode: no database here is not an error
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402

REFUSE = {
    "remote_newer": (
        "The dump in git is newer than this laptop's database (pulled from the other laptop).\n"
        "Run: python scripts/db_restore.py   — then commit again."
    ),
    "conflict": (
        "Both laptops changed the database since the last sync.\n"
        "Choose one:\n"
        "  python scripts/db_restore.py      take the other laptop's version (this one is kept as a .bak file)\n"
        "  python scripts/db_dump.py --force keep this laptop's version (the other laptop's changes are overwritten)"
    ),
    "unknown": (
        "This laptop's database differs from the dump and there's no sync record to tell which is newer.\n"
        "Choose one:\n"
        "  python scripts/db_restore.py      take the dump's version (this database is kept as a .bak file)\n"
        "  python scripts/db_dump.py --force keep this laptop's version"
    ),
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Export data/scout.db to data/scout_dump.sql.")
    parser.add_argument("--force", action="store_true", help="Write the dump even if it would overwrite newer data")
    parser.add_argument("--hook", action="store_true", help="Pre-commit mode")
    args = parser.parse_args()

    status = db.sync_status()

    if status == "no_db":
        if args.hook:
            return 0
        print(f"ERROR: {db.DB_PATH} doesn't exist — nothing to dump. "
              f"Run scripts/build_jobs_db.py (or db_restore.py) first.")
        return 1

    if status in REFUSE and not args.force:
        print("DATABASE DUMP REFUSED — nothing was written.")
        print(REFUSE[status])
        return 1

    text = db.dump_text()
    if status == "in_sync":
        print(f"{db.DUMP_PATH.name} is already up to date.")
    else:
        db.DUMP_PATH.write_text(text, encoding="utf-8")
        print(f"Dumped {db.DB_PATH.name} -> {db.DUMP_PATH.name} ({db.DUMP_PATH.stat().st_size / 1024:,.0f} KB)")
        if args.hook:
            print("The dump changed: run  git add data/scout_dump.sql  and commit again.")
    db.write_sync_base(db.text_hash(text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
