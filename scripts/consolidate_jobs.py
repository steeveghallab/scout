"""
Merge one profile's daily data/raw_jobs/<profile>/jobs_YYYY-MM-DD.json files into
data/raw_jobs/<profile>/jobs_master.json, then move every merged daily file older than today into
data/raw_jobs/<profile>/archived/<date>/. Each profile has its own folder and its own master;
this script only ever touches the folder of the profile it is given.

- The merge starts from the existing jobs_master.json and adds the daily files still in the
  profile's folder. A record found again (sighting_of of src/discovery/offers.py: the same source +
  external_id, in the same place) takes the new record's fields, except its date_found (the first
  sighting's), its date_posted (the latest publication date seen) and its "republished" tag. The same
  source + external_id in another place is a job of its own, with its own dedup_hash (_apart).
- The records of the same offer found by several sources are one job (one_job_per_offer of
  src/discovery/offers.py), holding every source that found it.
- Today's file stays in place — a later run today still adds to it — and is archived on the
  first merge after today.
- jobs_master.json is written to a temp file first and swapped in, so a crash never leaves a
  half-written master.
- --rebuild recreates jobs_master.json from scratch using every archived and current daily file.

Output is sorted by date_found, newest first.

Usage:
    python scripts/consolidate_jobs.py --profile SG
    python scripts/consolidate_jobs.py --profile SG --rebuild
"""
import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config import add_profile_argument  # noqa: E402
from discovery.offers import norm, one_job_per_offer, record_key, records_of, sighting_of  # noqa: E402
from paths import raw_jobs_dir  # noqa: E402

DATE_PATTERN = re.compile(r"^jobs_(\d{4}-\d{2}-\d{2})(?:_\d+)?\.json$")
BASELINE_NAME = "jobs_master_baseline.json"


class RebuildWouldLoseJobs(Exception):
    pass


def _daily_files(folder: Path) -> list[Path]:
    return sorted(f for f in folder.iterdir() if f.is_file() and DATE_PATTERN.match(f.name))


def _archived_files(archive_dir: Path) -> list[Path]:
    if not archive_dir.exists():
        return []
    return sorted(f for d in archive_dir.iterdir() if d.is_dir() for f in _daily_files(d))


def _archive(src: Path, archive_dir: Path) -> Path:
    """Move a daily file into archive_dir/<date>/. Never overwrites: an identical file already
    there just removes the source; a different one is stored with a _2, _3… suffix."""
    file_date = DATE_PATTERN.match(src.name).group(1)
    dest_dir = archive_dir / file_date
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name
    if dest.exists():
        if dest.read_bytes() == src.read_bytes():
            src.unlink()
            return dest
        n = 2
        while (dest_dir / f"{src.stem}_{n}.json").exists():
            n += 1
        dest = dest_dir / f"{src.stem}_{n}.json"
    src.replace(dest)
    return dest


def _load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def _records(path: Path) -> list[dict]:
    """Every record of a file's jobs (records_of)."""
    return [record for job in _load(path) for record in records_of(job)]


def _ensure_baseline(master_file: Path, data_dir: Path, archive_dir: Path) -> int | None:
    """Once: save the master's jobs that no daily file contains (their daily files were lost),
    so --rebuild can always reproduce the full master. Returns records saved, or None if the
    baseline already exists or there's no master yet."""
    baseline = archive_dir / BASELINE_NAME
    if baseline.exists() or not master_file.exists():
        return None
    daily_keys = set()
    for f in _archived_files(archive_dir) + _daily_files(data_dir):
        try:
            daily_keys.update(record_key(r) for r in _load(f))
        except Exception:
            pass
    only_in_master = [r for r in _records(master_file) if record_key(r) not in daily_keys]
    archive_dir.mkdir(parents=True, exist_ok=True)
    baseline.write_text(json.dumps(only_in_master, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(only_in_master)


def _later_date(new, old) -> bool:
    """True when `new` is a publication date later than `old` (or `old` has none)."""
    return bool(new) and (not old or str(new)[:10] > str(old)[:10])


REPUBLISHED_TAG = "republished"


def _tag_republished(rec: dict) -> None:
    """Add the "republished" tag once (the job's date moved forward: the ad was published again)."""
    tags = rec.get("tags") if isinstance(rec.get("tags"), list) else []
    if REPUBLISHED_TAG not in tags:
        rec["tags"] = tags + [REPUBLISHED_TAG]


# The place a record's dedup_hash was made apart with (_apart): the record's location the first time its job was found
APART_PLACE = "apart_place"


def _apart_hash(dedup_hash: str | None, place: str | None) -> str | None:
    """dedup_hash made apart for the job in `place`: Turso stores it as a row of its own."""
    return dedup_hash and hashlib.sha256(f"{dedup_hash}|place:{norm(place)}".encode()).hexdigest()


def _apart(rec: dict) -> dict:
    """rec as a job of its own: its source + external_id is already a job in another place."""
    return {**rec, APART_PLACE: rec.get("location"), "dedup_hash": _apart_hash(rec.get("dedup_hash"), rec.get("location"))}


def _found_again(old: dict, rec: dict) -> tuple[dict, bool]:
    """old once rec, a later sighting of it, is merged in: rec's fields, with old's date_found, the latest date_posted
    (the "republished" tag added when a date moved forward, kept when old has it) and old's dedup_hash made apart
    (_apart) when old's is. Returns (the record, True when date_posted moved to a later one)."""
    new = {**rec, "date_found": old.get("date_found") or rec.get("date_found")}
    if old.get(APART_PLACE) is not None:
        new[APART_PLACE] = old[APART_PLACE]
        new["dedup_hash"] = _apart_hash(rec.get("dedup_hash"), old[APART_PLACE])
    # The latest publication date wins: a site that re-publishes or refreshes an ad (still looking for someone)
    # moves its date forward.
    later = _later_date(rec.get("date_posted"), old.get("date_posted"))
    if not later:
        new["date_posted"] = old.get("date_posted") or rec.get("date_posted")
    if (later and old.get("date_posted")) or (   # a date that moves forward = re-published (a first date is not)
            isinstance(old.get("tags"), list) and REPUBLISHED_TAG in old["tags"]):
        _tag_republished(new)
    return new, later


def consolidate(data_dir: Path, today: date, rebuild: bool = False) -> dict:
    master_file = data_dir / "jobs_master.json"
    archive_dir = data_dir / "archived"
    baseline_saved = _ensure_baseline(master_file, data_dir, archive_dir)

    seen: dict[tuple, list[dict]] = {}   # record_key → its records, one per place
    if rebuild:
        baseline = archive_dir / BASELINE_NAME
        if baseline.exists():
            for rec in _records(baseline):
                seen.setdefault(record_key(rec), []).append(rec)
        sources = _archived_files(archive_dir) + _daily_files(data_dir)
        # Oldest first so the latest sighting's fields win, same as a normal merge.
        sources.sort(key=lambda f: DATE_PATTERN.match(f.name).group(1))
    master_before = 0
    if not rebuild:
        if master_file.exists():
            master = _load(master_file)
            master_before = len(master)
            for rec in (r for job in master for r in records_of(job)):
                seen.setdefault(record_key(rec), []).append(rec)
        sources = _daily_files(data_dir)

    total = 0
    duplicates = 0
    dates_updated = 0
    merged_files: list[Path] = []
    for f in sources:
        try:
            records = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"WARNING: skipping unreadable {f.name} — {e} (left in place, not archived)")
            continue
        merged_files.append(f)
        for rec in records:
            total += 1
            same_key = seen.setdefault(record_key(rec), [])
            old = sighting_of(rec, same_key)
            if old is None:
                same_key.append(_apart(rec) if same_key else rec)
                continue
            duplicates += 1
            new, later = _found_again(old, rec)
            dates_updated += later
            same_key[next(i for i, r in enumerate(same_key) if r is old)] = new

    records = [rec for same_key in seen.values() for rec in same_key]
    merged = sorted(one_job_per_offer(records), key=lambda r: r.get("date_found") or "", reverse=True)

    if rebuild and master_file.exists():
        current = len(_records(master_file))
        if len(records) < current:
            raise RebuildWouldLoseJobs(
                f"Rebuild would produce {len(records):,} records but the current master has "
                f"{current:,} — master left unchanged.")

    tmp = master_file.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, master_file)

    archived: list[Path] = []
    for f in merged_files:
        if f.parent != data_dir:
            continue  # already in the archive (rebuild)
        file_date = date.fromisoformat(DATE_PATTERN.match(f.name).group(1))
        if file_date < today:
            archived.append(_archive(f, archive_dir))

    return {
        "baseline_saved": baseline_saved,
        "files_read": [f.name for f in merged_files],
        "master_before": master_before,
        "records_read": total,
        "duplicates": duplicates,
        "dates_updated": dates_updated,
        "master_after": len(merged),
        "several_sources": sum(1 for job in merged if job.get("also_found")),
        "archived": archived,
        "merged": merged,
        "master_file": master_file,
    }


def main():
    parser = argparse.ArgumentParser(description="Merge a profile's daily job files into its jobs_master.json and archive them.")
    add_profile_argument(parser, "Profile whose folder is merged")
    parser.add_argument("--rebuild", action="store_true",
                        help="Recreate jobs_master.json from every archived and current daily file")
    args = parser.parse_args()

    DATA_DIR = raw_jobs_dir(args.profile)
    if not DATA_DIR.exists():
        print(f"No {DATA_DIR} folder found — nothing collected yet for profile {args.profile}.")
        sys.exit(0)
    print(f"Profile: {args.profile}   folder: {DATA_DIR}")

    try:
        result = consolidate(DATA_DIR, date.today(), rebuild=args.rebuild)
    except RebuildWouldLoseJobs as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    if result["baseline_saved"] is not None:
        print(f"Saved {result['baseline_saved']:,} jobs that exist only in the master to "
              f"archived/{BASELINE_NAME} (one-time, used by --rebuild)")
    if not result["files_read"] and not args.rebuild:
        print("No new daily files to merge.")
    print(f"Files merged: {len(result['files_read'])} ({', '.join(result['files_read']) or '-'})")
    if not args.rebuild:
        print(f"Jobs in master before: {result['master_before']:,}")
    print(f"Records read: {result['records_read']:,}")
    print(f"Duplicates skipped: {result['duplicates']:,}  (publication date moved to a later one: "
          f"{result['dates_updated']:,})")
    print(f"Jobs in master now: {result['master_after']:,}  ->  {result['master_file']}")
    print(f"Jobs found by several sources: {result['several_sources']:,}")
    if result["archived"]:
        print(f"Archived {len(result['archived'])} file(s):")
        for p in result["archived"]:
            print(f"  {p.relative_to(DATA_DIR)}")

    source_counts = Counter(s for r in result["merged"] for s in r.get("sources") or [r.get("source")])
    print("\nTop 5 sources:")
    for source, count in source_counts.most_common(5):
        print(f"  {source}: {count:,}")


if __name__ == "__main__":
    main()
