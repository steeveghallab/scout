"""
scripts/build_jobs_db.py — load data/raw_jobs/jobs_master.json into data/scout.db.

Run this after scripts/consolidate_jobs.py. Safe to re-run any time: new jobs are
inserted with stage='Saved'; jobs already in the DB have their descriptive fields
refreshed (title, description, salary, etc., in case the source data changed) but
their stage/notes are never touched — your pipeline progress is never overwritten
by a re-collection run.

Then every job in the database is scored (src/relevance.py) against its profile's
keywords and `relevance:` block in config/config.yaml — all rows, every run, so a
changed keyword list applies to jobs collected earlier. Jobs with no profile are
scored against `default_profile`. The score only ranks jobs; none is removed.

Usage:
    python scripts/build_jobs_db.py
"""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402
import relevance  # noqa: E402
from config import get_profile, load_config  # noqa: E402

MASTER_FILE = Path(__file__).parent.parent / "data" / "raw_jobs" / "jobs_master.json"


def score_all(conn, config: dict) -> dict:
    """Recompute relevance_score/matched_keywords for every row. Returns counts for the summary."""
    default_name = config.get("default_profile")
    rules_by_profile: dict[str, relevance.Rules] = {}
    unknown_profiles: Counter = Counter()
    updates = []
    counts = {"ge1": 0, "ge3": 0, "excluded": 0}

    for row in conn.execute("SELECT id, profile, title, description FROM jobs").fetchall():
        name = row["profile"] or default_name
        if name not in (config.get("profiles") or {}):
            unknown_profiles[name] += 1
            name = default_name
        if name not in rules_by_profile:
            profile = get_profile(config, name)
            rules_by_profile[name] = relevance.build_rules(
                profile.get("keywords") or [], profile.get("relevance"))
        rules = rules_by_profile[name]

        score, matched = relevance.score_job(row["title"], row["description"], rules)
        updates.append((row["id"], score, matched))
        if relevance.is_excluded(row["title"], rules):
            counts["excluded"] += 1
        if score >= 1:
            counts["ge1"] += 1
        if score >= relevance.TITLE_WEIGHT:
            counts["ge3"] += 1

    db.set_relevance(conn, updates)
    for name, n in unknown_profiles.items():
        print(f"WARNING: {n:,} jobs have profile '{name}', which is not in config.yaml — "
              f"scored against default_profile '{default_name}'.")
    return counts


def main() -> None:
    if not MASTER_FILE.exists():
        print(f"ERROR: {MASTER_FILE} not found — run scripts/consolidate_jobs.py first.")
        sys.exit(1)

    jobs = json.loads(MASTER_FILE.read_text(encoding="utf-8"))
    config = load_config()
    conn = db.get_connection()

    inserted = 0
    updated = 0
    skipped = 0

    for job in jobs:
        if not job.get("dedup_hash"):
            skipped += 1
            continue
        result = db.upsert_job(conn, job)
        if result == "inserted":
            inserted += 1
        else:
            updated += 1

    conn.commit()
    relevance_counts = score_all(conn, config)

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
    print("\nRelevance (every job rescored):")
    print(f"  Score 1 or more (a keyword anywhere): {relevance_counts['ge1']:,}")
    print(f"  Score {relevance.TITLE_WEIGHT} or more (e.g. a keyword in the title): {relevance_counts['ge3']:,}")
    print(f"  Score 0 because of an exclude word in the title: {relevance_counts['excluded']:,}")


if __name__ == "__main__":
    main()
