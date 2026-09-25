"""
scripts/query_jobs.py — list jobs from data/scout.db for review.

Usage:
    python scripts/query_jobs.py                       # everything, highest relevance first, then newest
    python scripts/query_jobs.py --min-score 3          # only jobs with relevance score >= 3
    python scripts/query_jobs.py --stage Applied        # only one stage
    python scripts/query_jobs.py --profile SG           # only one profile
    python scripts/query_jobs.py --search "product"     # title/company contains text
    python scripts/query_jobs.py --limit 20
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="List jobs from the database.")
    parser.add_argument("--stage", choices=db.STAGES, help="Filter by pipeline stage")
    parser.add_argument("--profile", help="Filter by profile name")
    parser.add_argument("--search", help="Substring match on title or company_name")
    parser.add_argument("--min-score", type=int, help="Only jobs with relevance score >= N")
    parser.add_argument("--limit", type=int, default=50, help="Max rows to print (default 50)")
    args = parser.parse_args()

    conn = db.get_connection()
    query = ("SELECT id, title, company_name, location, remote, stage, date_found, url, "
             "relevance_score FROM jobs WHERE 1=1")
    params: list = []
    if args.stage:
        query += " AND stage = ?"
        params.append(args.stage)
    if args.profile:
        query += " AND profile = ?"
        params.append(args.profile)
    if args.search:
        query += " AND (title LIKE ? OR company_name LIKE ?)"
        params += [f"%{args.search}%", f"%{args.search}%"]
    if args.min_score is not None:
        query += " AND COALESCE(relevance_score, 0) >= ?"
        params.append(args.min_score)
    query += " ORDER BY COALESCE(relevance_score, 0) DESC, date_found DESC LIMIT ?"
    params.append(args.limit)

    rows = conn.execute(query, params).fetchall()
    total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    conn.close()

    if not rows:
        print("No matching jobs.")
        return

    for r in rows:
        remote_tag = "Remote" if r["remote"] else (r["location"] or "?")
        print(f"[{r['id']:>5}] score {r['relevance_score'] or 0:>2}  {r['stage']:<10} {r['date_found'] or '?':<12} "
              f"{(r['title'] or '')[:45]:<45} @ {(r['company_name'] or '')[:25]:<25} ({remote_tag})")

    print(f"\nShowing {len(rows)} of {total:,} total jobs in database.")
    print("Move a job to a new stage: python scripts/set_job_stage.py <id> <stage>")


if __name__ == "__main__":
    main()
