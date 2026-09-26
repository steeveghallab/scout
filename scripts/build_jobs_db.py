"""
scripts/build_jobs_db.py — load one profile's data/raw_jobs/<profile>/jobs_master.json into data/scout.db.

Run this after scripts/consolidate_jobs.py. Safe to re-run any time: new jobs are
inserted with stage='Saved'; jobs already in the DB have their descriptive fields
refreshed (title, description, salary, etc., in case the source data changed) but
their stage/notes are never touched — your pipeline progress is never overwritten
by a re-collection run.

A job in the master without a `profile` field (collected before profiles existed) is loaded
as belonging to the profile given here.

Usage:
    python scripts/build_jobs_db.py --profile SG
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402
from config import add_profile_argument  # noqa: E402
from paths import raw_jobs_dir  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Load a profile's master file into the database.")
    add_profile_argument(parser, "Profile whose master file is loaded")
    args = parser.parse_args()
    MASTER_FILE = raw_jobs_dir(args.profile) / "jobs_master.json"
    print(f"Profile: {args.profile}   master: {MASTER_FILE}")

    if not MASTER_FILE.exists():
        print(f"ERROR: {MASTER_FILE} not found — run scripts/consolidate_jobs.py first.")
        sys.exit(1)

    jobs = json.loads(MASTER_FILE.read_text(encoding="utf-8"))
    conn = db.get_connection()

    inserted = 0
    updated = 0
    skipped = 0

    for job in jobs:
        if not job.get("dedup_hash"):
            skipped += 1
            continue
        job.setdefault("profile", args.profile)
        if not job["profile"]:
            job["profile"] = args.profile
        result = db.upsert_job(conn, job)
        if result == "inserted":
            inserted += 1
        else:
            updated += 1

    conn.commit()

    stage_counts = Counter(
        row["stage"] for row in conn.execute("SELECT stage FROM jobs").fetchall()
    )
    total = sum(stage_counts.values())
    conn.close()

    print(f"Read: {len(jobs):,} jobs from {MASTER_FILE.name}")
    print(f"Inserted (new, stage=Saved): {inserted:,}")
    print(f"Updated (existing, stage untouched): {updated:,}")
    if skipped:
        print(f"Skipped (no dedup_hash): {skipped:,}")
    print(f"Total in database: {total:,}")
    print("\nBy stage:")
    for stage in db.STAGES:
        print(f"  {stage}: {stage_counts.get(stage, 0):,}")


if __name__ == "__main__":
    main()
