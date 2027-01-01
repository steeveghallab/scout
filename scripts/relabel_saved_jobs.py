"""
scripts/relabel_saved_jobs.py: read every job saved in one Turso database again with the current rules (work mode, text
sent with broken accents: relabel_jobs of src/storage/db.py) and print each one that changes, before and after.

Nothing is written without --write; with it, all changes are written at once, or none. No job is deleted; stages, notes
and dates stay. Run it on prod with --write only when branch `release` holds the current rules: the daily fetch runs it.

The database is `turso.test_url` / `turso.test_token` (--test) or `turso.prod_url` / `turso.prod_token` (--prod) of
config/secrets.yaml.

Usage:
    python scripts/relabel_saved_jobs.py --test
    python scripts/relabel_saved_jobs.py --test --write
    python scripts/relabel_saved_jobs.py --prod
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from storage import db  # noqa: E402
from storage import turso_db  # noqa: E402
from config import load_config  # noqa: E402
from offer.work_mode import saved_label  # noqa: E402


def _saved_mode(row: dict) -> str:
    """The work mode saved in a row's tags and remote."""
    return saved_label(bool(row["remote"]), json.loads(row["tags"] or "[]")) or "not remote"


def print_changes(changes: list[dict]) -> None:
    """Each job that changes: its title and link, then each thing that changes, before -> after."""
    for c in changes:
        row, new = c["row"], c["values"]
        print(f"  {row['id']} {row['source']} | {row['stage']} | {new['title']} | {new['location']} | {row['url']}")
        if _saved_mode(row) != _saved_mode(new):
            print(f"    saved as: {_saved_mode(row)} -> {_saved_mode(new)}")
        if row["work_modes"] != new["work_modes"]:
            print(f"    shown as: {row['work_modes']} -> {new['work_modes']}")
        repaired = [k for k in ("title", "company_name", "description") if row[k] != new[k]]
        if repaired:
            print(f"    text repaired: {', '.join(repaired)}")
        if c["hash_kept"]:
            print(f"    dedup_hash kept: {c['hash_kept']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Read the saved jobs again with the current rules.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--test", action="store_const", const="test", dest="target")
    target.add_argument("--prod", action="store_const", const="prod", dest="target")
    parser.add_argument("--write", action="store_true", help="Write the changes; without it they are only printed")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    config = load_config()
    conn = turso_db.connect(config, target=args.target)
    try:
        changes = db.relabel_jobs(conn, config["turso"]["jobs_per_request"], apply=args.write)
        conn.commit()
    finally:
        conn.close()
    print_changes(changes)
    print(f"Turso database: {args.target}   jobs that change: {len(changes):,}   "
          f"{'written' if args.write else 'nothing written'}")


if __name__ == "__main__":
    main()
