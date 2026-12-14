"""
scripts/send_jobs_to_turso.py — send one profile's jobs found today to the Turso database the run uses
(turso_db.database: `SCOUT_TURSO_DATABASE`, else `turso.database` of config/settings.yaml).

Each job of today's files data/raw_jobs/<profile>/jobs_<today>*.json is found in jobs_master.json by
source + external_id (record_key of src/discovery/offers.py, of each source's record of a master job), and those
master jobs are stored once each by upsert_jobs of
src/db.py, `turso.jobs_per_request` jobs per request (config/settings.yaml): a new job gets stage Saved and
today as first-seen and last-seen date; a job already there gets its fields and last-seen date refreshed.
`profile` is set when empty. A job with no dedup_hash, or not in the master, is skipped. All jobs are saved
at once, or none. Run it after scripts/consolidate_jobs.py.

Usage:
    python scripts/send_jobs_to_turso.py --profile SG
"""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402
import turso_db  # noqa: E402
from config import add_profile_argument, load_config  # noqa: E402
from discovery.offers import record_key, records_of  # noqa: E402
from paths import raw_jobs_dir  # noqa: E402


def send(folder: Path, profile: str, conn, today: date, per_request: int) -> dict:
    """Store the master record of each job in folder's files of today, per_request jobs per request;
    return the counts."""
    today_file = re.compile(rf"^jobs_{today.isoformat()}(?:_\d+)?\.json$")
    today_keys = dict.fromkeys(record_key(j) for f in sorted(folder.iterdir()) if today_file.match(f.name)
                               for j in json.loads(f.read_text(encoding="utf-8")))
    master = {record_key(r): j for j in json.loads((folder / "jobs_master.json").read_text(encoding="utf-8"))
              for r in records_of(j)}

    counts = {"no dedup_hash": 0, "not in master": 0}
    jobs = {}   # each master job once: one found by several sources matches several of today's keys
    for k in today_keys:
        if k not in master:
            counts["not in master"] += 1
        elif not master[k].get("dedup_hash"):
            counts["no dedup_hash"] += 1
        else:
            jobs[id(master[k])] = {**master[k], "profile": master[k].get("profile") or profile}
    counts = {**db.upsert_jobs(conn, list(jobs.values()), per_request), **counts}
    conn.commit()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Send a profile's jobs found today to Turso.")
    add_profile_argument(parser, "Profile whose jobs are sent")
    args = parser.parse_args()
    config = load_config()
    folder = raw_jobs_dir(args.profile)
    conn = turso_db.connect(config)
    print(f"Profile: {args.profile}   folder: {folder}   Turso database: {turso_db.database(config)}")
    try:
        counts = send(folder, args.profile, conn, date.today(), config['turso']['jobs_per_request'])
    finally:
        conn.close()
    print(f"Inserted (new, stage=Saved): {counts['inserted']:,}")
    print(f"Updated (existing, stage untouched): {counts['updated']:,}")
    print(f"Skipped (no dedup_hash): {counts['no dedup_hash']:,}")
    print(f"Skipped (not in master): {counts['not in master']:,}")


if __name__ == "__main__":
    main()
