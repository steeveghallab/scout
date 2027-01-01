"""
scripts/query_jobs.py — list jobs from the Turso database the run uses (src/storage/turso_db.py) for review.

Usage:
    python scripts/query_jobs.py --profile SG                    # one profile, newest first (--profile is required)
    python scripts/query_jobs.py --profile SG --stage Applied    # only one stage
    python scripts/query_jobs.py --profile SG --search "product" # title/company contains text
    python scripts/query_jobs.py --profile SG --limit 20
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from storage import db  # noqa: E402
from storage import turso_db  # noqa: E402
from config import add_profile_argument  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="List jobs from the database.")
    parser.add_argument("--stage", choices=db.STAGES, help="Filter by pipeline stage")
    add_profile_argument(parser, "Profile whose jobs are listed; profiles never mix")
    parser.add_argument("--search", help="Substring match on title or company_name")
    parser.add_argument("--limit", type=int, default=50, help="Max rows to print (default 50)")
    args = parser.parse_args()

    conn = turso_db.connect()
    query = "SELECT id, title, company_name, location, remote, stage, date_found, url FROM jobs WHERE 1=1"
    params: list = []
    if args.stage:
        query += " AND stage = ?"
        params.append(args.stage)
    query += " AND profile = ?"
    params.append(args.profile)
    if args.search:
        query += " AND (title LIKE ? OR company_name LIKE ?)"
        params += [f"%{args.search}%", f"%{args.search}%"]
    query += " ORDER BY date_found DESC LIMIT ?"
    params.append(args.limit)

    rows = conn.execute(query, params).fetchall()
    total = conn.execute("SELECT COUNT(*) FROM jobs WHERE profile = ?", (args.profile,)).fetchone()[0]
    conn.close()

    if not rows:
        print(f"No matching jobs for profile {args.profile}.")
        return

    for r in rows:
        remote_tag = "Remote" if r["remote"] else (r["location"] or "?")
        print(f"[{r['id']:>5}] {r['stage']:<10} {r['date_found'] or '?':<12} "
              f"{(r['title'] or '')[:45]:<45} @ {(r['company_name'] or '')[:25]:<25} ({remote_tag})")

    print(f"\nShowing {len(rows)} of {total:,} jobs of profile {args.profile} in the database.")
    print("Move a job to a new stage on the site's jobs page.")


if __name__ == "__main__":
    main()
