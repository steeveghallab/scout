"""
scripts/send_jobs_to_turso.py — send one profile's jobs found today to the Turso database the run uses
(turso_db.database: `SCOUT_TURSO_DATABASE`, else `turso.database` of config/settings.yaml).

Each job of today's files data/raw_jobs/<profile>/jobs_<today>*.json is found in jobs_master.json by
source + external_id and place (sighting_of of src/discovery/offers.py, of each source's record of a master job), and those
master jobs are stored once each by upsert_jobs of
src/db.py, `turso.jobs_per_request` jobs per request (config/settings.yaml): a new job gets stage Saved and
today as first-seen and last-seen date; a job already there gets its fields and last-seen date refreshed.
`profile` is set when empty. A job with no dedup_hash, or not in the master, is skipped. Then the profile's rows that
are one offer, whatever the day each was saved, are merged into one (merge_same_offers of src/db.py) and printed.
Then, for a profile with `check_places: true` (config/profiles.yaml), each job just sent is checked (doubts of
src/discovery/place_check.py, with the profile's search saved in Turso), every saved job when the profile has no row
in job_checks: the doubtful ones are saved there with their reasons (save_checks of src/db.py), and their number printed.
All jobs are saved at once, or none; then all merges at once, or none; then all checks. Run it after
scripts/consolidate_jobs.py.

--show-only: sends nothing and changes nothing; prints the rows the merge would merge, with their stages and notes, and
the doubtful jobs among all the profile's saved jobs.

Usage:
    python scripts/send_jobs_to_turso.py --profile SG
    python scripts/send_jobs_to_turso.py --profile SG --show-only
"""

import argparse
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402
import turso_db  # noqa: E402
from config import add_profile_argument, apply_search, get_profile, load_config  # noqa: E402
from discovery.offers import record_key, records_of, sighting_of  # noqa: E402
from discovery.place_check import doubts  # noqa: E402
from discovery.places import without_unknown_cities  # noqa: E402
from paths import raw_jobs_dir  # noqa: E402


def send(folder: Path, profile: str, conn, today: date, per_request: int) -> dict:
    """Store the master record of each job in folder's files of today, per_request jobs per request;
    return the counts."""
    today_file = re.compile(rf"^jobs_{today.isoformat()}(?:_\d+)?\.json$")
    today_records = {(record_key(j), j.get("location")): j for f in sorted(folder.iterdir()) if today_file.match(f.name)
                     for j in json.loads(f.read_text(encoding="utf-8"))}
    master_records = {}   # record_key → [(record, its master job)], one per place
    for j in json.loads((folder / "jobs_master.json").read_text(encoding="utf-8")):
        for r in records_of(j):
            master_records.setdefault(record_key(r), []).append((r, j))

    counts = {"no dedup_hash": 0, "not in master": 0}
    jobs = {}   # each master job once: one found by several sources matches several of today's records
    for record in today_records.values():
        same_key = master_records.get(record_key(record), [])
        found = sighting_of(record, [r for r, _ in same_key])
        job = next((j for r, j in same_key if r is found), None)
        if job is None:
            counts["not in master"] += 1
        elif not job.get("dedup_hash"):
            counts["no dedup_hash"] += 1
        else:
            jobs[id(job)] = {**job, "profile": job.get("profile") or profile}
    counts = {**db.upsert_jobs(conn, list(jobs.values()), per_request), **counts}
    conn.commit()
    return counts


def merge(conn, profile: str, per_request: int) -> list[dict]:
    """Merge the profile's rows of one offer (merge_same_offers of src/db.py), all at once or none; return the merges."""
    merges = db.merge_same_offers(conn, profile, per_request)
    conn.commit()
    return merges


def print_merges(merges: list[dict]) -> None:
    """Each merge: the row kept, then each row merged into it, with its stage and notes; then the values kept."""
    def line(row):
        notes = (row["notes"] or "").replace("\n", " / ")
        return f"{row['stage']:<9} {row['source']}  first seen {row['first_seen_at'][:10]}  {row['url']}" + (
            f"  notes: {notes}" if notes else "")
    for m in merges:
        kept, values = m["kept"], m["values"]
        print(f"  {kept['title']} | {kept['company_name']} | {kept['location']}")
        print(f"    kept    {line(kept)}")
        for row in m["merged"]:
            print(f"    merged  {line(row)}")
        print(f"    becomes {values['stage']}, {values['source']}" + (
            f", notes: {values['notes']}".replace("\n", " / ") if values["notes"] else ""))


def print_counts(counts: dict, merges: list[dict]) -> None:
    """The number of jobs sent and skipped, then each merge."""
    print(f"Inserted (new, stage=Saved): {counts['inserted']:,}")
    print(f"Updated (existing, stage untouched): {counts['updated']:,}")
    print(f"Skipped (no dedup_hash): {counts['no dedup_hash']:,}")
    print(f"Skipped (not in master): {counts['not in master']:,}")
    print(f"Merged (rows of one offer, merged into one): {sum(len(m['merged']) for m in merges):,}")
    print_merges(merges)


def doubtful_jobs(conn, profile: dict, jobs: list[dict]) -> dict[int, dict[str, list[str]]]:
    """The reasons each of `jobs` is doubtful, by job id then subject ({} when it is not), for the profile's search saved
    in Turso (else config/profiles.yaml's), its unknown cities left out."""
    search = db.get_profile_search(conn, profile["_name"])
    profile, _ = without_unknown_cities(apply_search(profile, search) if search else profile)
    checked = {}
    for job in jobs:
        reasons = checked[job["id"]] = {}
        for doubt in doubts(job, profile):
            reasons.setdefault(doubt.subject, []).append(doubt.reason)
    return checked


def check(conn, profile: dict, sent_from: str, per_request: int) -> None:
    """Save the doubtful jobs among those sent since `sent_from`, all at once or none; among every saved job when the
    profile has none yet."""
    first = not db.has_checks(conn, profile["_name"])
    jobs = db.jobs_to_check(conn, profile["_name"], "" if first else sent_from)
    checked = doubtful_jobs(conn, profile, jobs)
    db.save_checks(conn, checked, per_request)
    conn.commit()
    print(f"Doubtful jobs: {sum(map(bool, checked.values())):,} of {len(jobs):,} checked")


def show_doubtful(conn, profile: dict) -> None:
    """Print each doubtful job among every saved job of the profile, with its reasons."""
    jobs = db.jobs_to_check(conn, profile["_name"])
    checked = doubtful_jobs(conn, profile, jobs)
    print(f"Doubtful jobs: {sum(map(bool, checked.values())):,} of {len(jobs):,} saved")
    for job in jobs:
        for subject, reasons in checked[job["id"]].items():
            print(f"  {job['id']} {job['title']} | {job['company_name']} | {job['location']} | {job['source']}")
            print(f"    {subject}: {', '.join(reasons)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Send a profile's jobs found today to Turso.")
    add_profile_argument(parser, "Profile whose jobs are sent")
    parser.add_argument("--show-only", action="store_true",
                        help="Send nothing, change nothing: print the rows the merge would merge and the doubtful jobs")
    args = parser.parse_args()
    config = load_config()
    profile = get_profile(config, args.profile)
    folder = raw_jobs_dir(args.profile)
    conn = turso_db.connect(config)
    print(f"Profile: {args.profile}   folder: {folder}   Turso database: {turso_db.database(config)}")
    per_request = config['turso']['jobs_per_request']
    try:
        if args.show_only:
            merges = db.merge_same_offers(conn, args.profile, per_request, apply=False)
            print(f"Rows the merge would merge: {sum(len(m['merged']) for m in merges):,}, into {len(merges):,} rows")
            print_merges(merges)
            if profile.get("check_places"):
                show_doubtful(conn, profile)
            return
        sent_from = datetime.now(timezone.utc).isoformat()
        counts = send(folder, args.profile, conn, date.today(), per_request)
        merges = merge(conn, args.profile, per_request)
        print_counts(counts, merges)
        if profile.get("check_places"):
            check(conn, profile, sent_from, per_request)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
