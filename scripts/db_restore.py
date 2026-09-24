"""
scripts/db_restore.py — rebuild data/scout.db from data/scout_dump.sql.

Run this after `git pull` brings in a newer dump from your other laptop, before
you make any changes on this one. If a local data/scout.db already exists, it's
renamed to data/scout.db.bak.<timestamp> first — never silently overwritten — so
if you restore by mistake before dumping your own unsaved local changes, nothing
is lost; the old file is still on disk under the .bak name.

Usage:
    python scripts/db_restore.py
"""

import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402


def main() -> None:
    if not db.DUMP_PATH.exists():
        print(f"ERROR: {db.DUMP_PATH} doesn't exist — nothing to restore from.")
        sys.exit(1)

    if db.DB_PATH.exists():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_path = db.DB_PATH.with_name(f"{db.DB_PATH.name}.bak.{stamp}")
        db.DB_PATH.rename(backup_path)
        print(f"Existing database backed up to {backup_path.name}")
        print("(If you had unsaved local changes, dump THAT file before deleting the backup.)")

    sql = db.DUMP_PATH.read_text(encoding="utf-8")
    conn = sqlite3.connect(db.DB_PATH)
    conn.executescript(sql)
    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    conn.close()

    print(f"Restored {db.DB_PATH} from {db.DUMP_PATH.name} ({total:,} jobs)")


if __name__ == "__main__":
    main()
