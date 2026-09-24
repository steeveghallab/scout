"""
scripts/db_restore.py — rebuild data/scout.db from data/scout_dump.sql.

Run it after `git pull` brings a newer dump from the other laptop (scripts/daily.py does this
automatically when it's safe). If a local data/scout.db exists, it's renamed to
data/scout.db.bak.<timestamp> first — never silently overwritten.

Usage:
    python scripts/db_restore.py
"""

import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402


def main() -> int:
    if not db.DUMP_PATH.exists():
        print(f"ERROR: {db.DUMP_PATH} doesn't exist — nothing to restore from.")
        return 1

    status = db.sync_status()
    if status == "in_sync":
        db.write_sync_base(db.text_hash(db.DUMP_PATH.read_text(encoding="utf-8")))
        print("Database already matches the dump — nothing to restore.")
        return 0

    if db.DB_PATH.exists():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_path = db.DB_PATH.with_name(f"{db.DB_PATH.name}.bak.{stamp}")
        db.DB_PATH.rename(backup_path)
        print(f"Existing database backed up to {backup_path.name}")
        if status in ("local_changes", "conflict", "unknown"):
            print("  It had changes that aren't in the dump — they're kept in that backup file.")

    sql = db.DUMP_PATH.read_text(encoding="utf-8")
    conn = sqlite3.connect(db.DB_PATH)
    conn.executescript(sql)
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    conn.close()

    db.write_sync_base(db.text_hash(sql))
    print(f"Restored {db.DB_PATH.name} from {db.DUMP_PATH.name} ({total:,} jobs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
