"""
scripts/daily.py — the whole daily routine in one command.

  0. Sync check        restore the database from the dump if the other laptop pushed a newer one;
                       stop if both laptops changed it
  1. run_jobs.py         collect every job source        -> data/raw_jobs/jobs_<today>.json
  2. consolidate_jobs.py add to jobs_master.json, archive older daily files
  3. build_jobs_db.py    load jobs_master.json into data/scout.db
  4. run_companies.py    collect company sources         -> data/raw_companies/companies_master.json
  5. generate_viewer.py  rebuild the HTML viewer (only where that script exists)
  6. db_dump.py          export the database to data/scout_dump.sql for git sync
  7. git commit          data/raw_jobs, data/raw_companies, data/scout_dump.sql only — never pushed

Stops at the first step that fails and says which.

Usage:
    python scripts/daily.py --profile SG [--no-commit] [--dry-run]
"""

import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

import db  # noqa: E402

COMMIT_PATHS = ["data/raw_jobs", "data/raw_companies", "data/scout_dump.sql"]


def steps(profile: str | None) -> list[tuple[str, list[str]]]:
    job_args = ["--profile", profile] if profile else []
    plan = [
        ("Collect jobs from every source", ["scripts/run_jobs.py", *job_args]),
        ("Merge into jobs_master.json and archive old daily files", ["scripts/consolidate_jobs.py"]),
        ("Load jobs into the database", ["scripts/build_jobs_db.py"]),
        ("Collect companies", ["scripts/run_companies.py"]),
    ]
    if (ROOT / "scripts" / "generate_viewer.py").exists():
        plan.append(("Rebuild the HTML viewer", ["scripts/generate_viewer.py"]))
    plan.append(("Dump the database for git sync", ["scripts/db_dump.py"]))
    return plan


def stop(message: str) -> None:
    print(f"\nSTOPPED — {message}")
    sys.exit(1)


def run(label: str, args: list[str]) -> None:
    print(f"\n=== {label} ===", flush=True)
    result = subprocess.run([sys.executable, *args], cwd=ROOT)
    if result.returncode != 0:
        stop(f"'{label}' failed ({' '.join(args)}, exit code {result.returncode}). "
             f"Nothing after it ran and nothing was committed.")


def sync_check(dry_run: bool) -> None:
    status = db.sync_status()
    print(f"=== Sync check: {status} ===")
    needs_restore = (status == "no_db" and db.DUMP_PATH.exists()) or status == "remote_newer"
    if needs_restore:
        print("The dump in git is newer than this laptop's database — restoring it first.")
        if not dry_run:
            run("Restore the database from the dump", ["scripts/db_restore.py"])
    elif status in ("conflict", "unknown"):
        stop("this laptop's database and the dump in git both changed since the last sync.\n"
             "Choose one, then run daily.py again:\n"
             "  python scripts/db_restore.py      take the dump's version (this database is kept as a .bak file)\n"
             "  python scripts/db_dump.py --force keep this laptop's version")


def commit() -> None:
    git = ["git", "-C", str(ROOT)]
    print("\n=== Commit ===", flush=True)
    existing = [p for p in COMMIT_PATHS if (ROOT / p).exists()]
    subprocess.run(git + ["add", "-A", "--", *existing], check=True)
    # --no-renames: an archived file shows as its old path (deleted) AND its new path (added),
    # so both halves of the move land in this commit.
    changed = subprocess.run(git + ["diff", "--cached", "--name-only", "--no-renames", "--", *existing],
                             capture_output=True, text=True, check=True).stdout.split("\n")
    changed = [f for f in changed if f]
    if not changed:
        print("Nothing new to commit.")
        return
    master = ROOT / "data" / "raw_jobs" / "jobs_master.json"
    total = len(json.loads(master.read_text(encoding="utf-8"))) if master.exists() else 0
    message = f"Daily run {date.today().isoformat()}: {total:,} jobs in master"
    # Commit exactly these files, even if other changes happen to be staged.
    result = subprocess.run(git + ["commit", "-m", message, "--", *changed])
    if result.returncode != 0:
        stop("the git commit failed (see the message above). The data is collected and saved; "
             "fix the problem and commit data/raw_jobs, data/raw_companies and data/scout_dump.sql.")
    branch = subprocess.run(git + ["rev-parse", "--abbrev-ref", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    print(f"Committed on branch '{branch}': {message}. Not pushed — run  git push  when you're ready.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the whole daily routine in one command.")
    parser.add_argument("--profile", required=True,
                        help="Profile name from config.yaml (required: a run never guesses whose search it is)")
    parser.add_argument("--no-commit", action="store_true", help="Do every step except the git commit")
    parser.add_argument("--dry-run", action="store_true", help="Only print the steps, run nothing")
    args = parser.parse_args()

    plan = steps(args.profile)
    if args.dry_run:
        print("Steps, in order:")
        print("  0. Sync check (restore the database first if the other laptop's dump is newer)")
        for i, (label, cmd) in enumerate(plan, 1):
            print(f"  {i}. {label:<58} python {' '.join(cmd)}")
        print(f"  {len(plan) + 1}. {'Commit' if not args.no_commit else '(commit skipped: --no-commit)'}"
              f"{'':<52}git commit -- {' '.join(COMMIT_PATHS)}")
        sync_check(dry_run=True)
        return

    sync_check(dry_run=False)
    for label, cmd in plan:
        run(label, cmd)
    if not args.no_commit:
        commit()
    print("\nDaily run complete.")


if __name__ == "__main__":
    main()
