"""
scripts/send_jobs_to_convex.py — send one profile's jobs found today to the Convex dev deployment (jobs:upsert).

Each job of today's files data/raw_jobs/<profile>/jobs_<today>*.json is found in jobs_master.json by
source + external_id (the key of consolidate_jobs.py), and that master record is sent: the fields of
scout.db only, a None value left out, `remote` true/false, `tags` as text, `profile` set when empty.
Jobs go in batches of `convex.batch_size` (config/settings.yaml). A job with no dedup_hash, or not in
the master, is skipped. Run it after scripts/consolidate_jobs.py.

Usage:
    python scripts/send_jobs_to_convex.py --profile SG
"""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402
from config import add_profile_argument, load_config  # noqa: E402
from convex_db import dev_client  # noqa: E402
from paths import raw_jobs_dir  # noqa: E402


def key(job: dict) -> tuple:
    return job.get("source"), job.get("external_id")


def convex_record(job: dict, profile: str) -> dict:
    """The job in the form of convex/schema.ts, as upsert_job of src/db.py stores it."""
    doc = {k: job.get(k) for k in db.JOB_FIELDS}
    doc["profile"] = doc["profile"] or profile
    doc["remote"] = bool(doc["remote"])
    if doc["tags"] is not None and not isinstance(doc["tags"], str):
        doc["tags"] = json.dumps(doc["tags"], ensure_ascii=False, default=str)
    return {k: v for k, v in doc.items() if v is not None}


def send(folder: Path, profile: str, client, batch_size: int, today: date) -> dict:
    """Send the master record of each job in folder's files of today; return the counts."""
    today_file = re.compile(rf"^jobs_{today.isoformat()}(?:_\d+)?\.json$")
    today_keys = dict.fromkeys(key(j) for f in sorted(folder.iterdir()) if today_file.match(f.name)
                               for j in json.loads(f.read_text(encoding="utf-8")))
    master = {key(j): j for j in json.loads((folder / "jobs_master.json").read_text(encoding="utf-8"))}

    counts = {"inserted": 0, "updated": 0, "no dedup_hash": 0, "not in master": 0}
    records = []
    for k in today_keys:
        if k not in master:
            counts["not in master"] += 1
        elif not master[k].get("dedup_hash"):
            counts["no dedup_hash"] += 1
        else:
            records.append(convex_record(master[k], profile))
    for start in range(0, len(records), batch_size):
        result = client.mutation("jobs:upsert", {"jobs": records[start:start + batch_size]})
        counts["inserted"] += result["inserted"]
        counts["updated"] += result["updated"]
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Send a profile's jobs found today to Convex.")
    add_profile_argument(parser, "Profile whose jobs are sent")
    args = parser.parse_args()
    config = load_config()
    folder = raw_jobs_dir(args.profile)
    print(f"Profile: {args.profile}   folder: {folder}")
    counts = send(folder, args.profile, dev_client(config), config["convex"]["batch_size"], date.today())
    print(f"Inserted (new, stage=Saved): {counts['inserted']:,}")
    print(f"Updated (existing, stage untouched): {counts['updated']:,}")
    print(f"Skipped (no dedup_hash): {counts['no dedup_hash']:,}")
    print(f"Skipped (not in master): {counts['not in master']:,}")


if __name__ == "__main__":
    main()
