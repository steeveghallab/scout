"""
Merge all data/raw_jobs/jobs_YYYY-MM-DD.json files into data/raw_jobs/jobs_master.json.
Deduplication key: source + external_id (earliest date_found wins).
Output sorted by date_found descending.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data" / "raw_jobs"
MASTER_FILE = DATA_DIR / "jobs_master.json"
DATE_PATTERN = re.compile(r"^jobs_\d{4}-\d{2}-\d{2}\.json$")


def load_daily_files():
    files = sorted(
        f for f in DATA_DIR.iterdir()
        if f.is_file() and DATE_PATTERN.match(f.name)
    )
    return files


def main():
    files = load_daily_files()
    if not files:
        print("No jobs_YYYY-MM-DD.json files found in data/")
        sys.exit(0)

    seen = {}      # (source, external_id) -> record
    total = 0
    duplicates = 0

    for f in files:
        try:
            records = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"WARNING: skipping {f.name} — {e}")
            continue

        for rec in records:
            total += 1
            key = (rec.get("source"), rec.get("external_id"))
            if key in seen:
                duplicates += 1
            else:
                seen[key] = rec

    merged = sorted(
        seen.values(),
        key=lambda r: r.get("date_found") or "",
        reverse=True,
    )

    MASTER_FILE.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    file_names = ", ".join(f.name for f in files)
    written = len(merged)
    print(f"Files read: {len(files)} ({file_names})")
    print(f"Total records: {total:,}")
    print(f"Duplicates removed: {duplicates:,}")
    print(f"Written: {MASTER_FILE} ({written:,} jobs)")

    source_counts = Counter(r.get("source") for r in merged)
    print("\nTop 5 sources:")
    for source, count in source_counts.most_common(5):
        print(f"  {source}: {count:,}")


if __name__ == "__main__":
    main()
