"""
scripts/turso_init.py — create the tables of src/storage/db.py (SCHEMA) in one Turso database, then print each
table's row count. Safe to run again: every table is created only when missing; a column of SCHEMA missing
from an older table is added, and each job's LISTING_FIELDS (src/storage/db.py) are worked out again and written
when they change, `turso.jobs_per_request` jobs per request (config/settings.yaml).

The database is `turso.test_url` / `turso.test_token` (--test) or `turso.prod_url` / `turso.prod_token`
(--prod) of config/secrets.yaml.

Usage:
    python scripts/turso_init.py --test
    python scripts/turso_init.py --prod
"""

import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from storage import db  # noqa: E402
from storage import turso_db  # noqa: E402
from config import load_config  # noqa: E402


def missing_columns(conn) -> list[tuple[str, str, str]]:
    """(table, column, type) of each column of db.SCHEMA that conn's table of the same name lacks."""
    schema = sqlite3.connect(":memory:")
    schema.executescript(db.SCHEMA)
    tables = [r[0] for r in schema.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    missing = []
    for table in tables:
        have = {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}
        missing += [(table, r[1], r[2]) for r in schema.execute(f'PRAGMA table_info("{table}")')
                    if have and r[1] not in have]
    return missing


def create_tables(conn, per_request: int) -> None:
    """Each statement of db.SCHEMA, one at a time (the DB-API has no executescript), each missing column
    added, then each job's LISTING_FIELDS written when they change, per_request jobs per request."""
    columns = missing_columns(conn)
    for statement in db.SCHEMA.split(";"):
        if statement.strip():
            conn.execute(statement)
    for table, column, kind in columns:
        conn.execute(f'ALTER TABLE "{table}" ADD COLUMN {column} {kind}')
    db.fill_listing_fields(conn, per_request)
    conn.commit()


def row_counts(conn) -> dict:
    """Row count of each table of the database, by table name."""
    tables = [row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()]
    return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the tables of src/storage/db.py in a Turso database.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--test", action="store_const", const="test", dest="target")
    target.add_argument("--prod", action="store_const", const="prod", dest="target")
    args = parser.parse_args()

    conn = turso_db.connect(target=args.target)
    try:
        create_tables(conn, load_config()["turso"]["jobs_per_request"])
        for table, count in row_counts(conn).items():
            print(f"{table}: {count} rows")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
