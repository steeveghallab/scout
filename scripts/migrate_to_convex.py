"""
scripts/migrate_to_convex.py — export data/scout.db to one JSONL file per table, the form `npx convex import`
loads (convex/schema.ts).

Each row becomes one line: a NULL column is left out, `remote` 0/1 becomes false/true, the SQLite `id` is
dropped, non-ASCII characters are written escaped. The database is opened read-only. It stops, writing nothing, when pipeline_history has rows: their
job_id points at SQLite ids, which Convex replaces with its own.

Usage:
    python scripts/migrate_to_convex.py   # SCOUT_DB_PATH, when set, points it at another database
"""

import json
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402

TABLES = ["jobs", "pipeline_history", "api_quota_usage", "source_runs", "spend_log"]


def export(db_path: Path, out_dir: Path) -> dict:
    """Write <table>.jsonl for each table into out_dir; return each table's line count."""
    conn = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    history = conn.execute("SELECT COUNT(*) FROM pipeline_history").fetchone()[0]
    if history:
        conn.close()
        raise SystemExit(f"STOPPED: pipeline_history has {history} rows; their job_id would need the new "
                         f"Convex ids. Nothing was written.")
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = {}
    for table in TABLES:
        counts[table] = 0
        with open(out_dir / f"{table}.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for row in conn.execute(f"SELECT * FROM {table}"):
                doc = {k: row[k] for k in row.keys() if k != "id" and row[k] is not None}
                if table == "jobs" and "remote" in doc:
                    doc["remote"] = bool(doc["remote"])
                # ASCII only: a U+2028 in a description would otherwise split the line for a line reader.
                f.write(json.dumps(doc) + "\n")
                counts[table] += 1
    conn.close()
    return counts


def main() -> int:
    out_dir = Path(tempfile.mkdtemp(prefix="scout_convex_"))
    counts = export(db.DB_PATH, out_dir)
    print(f"Exported {db.DB_PATH} -> {out_dir}")
    for table, n in counts.items():
        print(f"  {table}.jsonl: {n} lines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
