"""
scripts/turso_init.py — create the tables of src/db.py (SCHEMA) in one Turso database, then print each
table's row count. Safe to run again: every table is created only when missing.

The database is `turso.test_url` / `turso.test_token` (--test) or `turso.prod_url` / `turso.prod_token`
(--prod) of config/secrets.yaml.

Usage:
    python scripts/turso_init.py --test
    python scripts/turso_init.py --prod
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402
import turso_db  # noqa: E402


def create_tables(conn) -> None:
    """Each statement of db.SCHEMA, one at a time (the DB-API has no executescript)."""
    for statement in db.SCHEMA.split(";"):
        if statement.strip():
            conn.execute(statement)
    conn.commit()


def row_counts(conn) -> dict:
    """Row count of each table of the database, by table name."""
    tables = [row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()]
    return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the tables of src/db.py in a Turso database.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--test", action="store_const", const="test", dest="target")
    target.add_argument("--prod", action="store_const", const="prod", dest="target")
    args = parser.parse_args()

    conn = turso_db.connect(target=args.target)
    try:
        create_tables(conn)
        for table, count in row_counts(conn).items():
            print(f"{table}: {count} rows")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
