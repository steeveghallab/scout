"""
scripts/daily.py — the whole daily routine in one command.

  0. Sync check        restore the database from the dump if the other laptop pushed a newer one;
                       stop if both laptops changed it
  1. run_jobs.py         collect the profile's job sources  -> data/raw_jobs/<profile>/jobs_<today>.json
  2. consolidate_jobs.py add to the profile's jobs_master.json, archive older daily files
  3. build_jobs_db.py    load the profile's jobs_master.json into data/scout.db
  4. run_companies.py    collect company sources            -> data/raw_companies/<profile>/companies_master.json
                         (skipped when the profile has `companies: false`)
  5. generate_viewer.py  rebuild the profile's HTML viewer (only where that script exists)
  6. db_dump.py          export the database to data/scout_dump.sql for git sync
  7. git commit          only this profile's folders and data/scout_dump.sql — never pushed.
                         A profile whose name ends in `_test` is never committed.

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
from config import load_config, get_profile  # noqa: E402
from paths import raw_companies_dir, raw_jobs_dir  # noqa: E402


def commit_paths(profile: str, companies: bool) -> list[str]:
    """Only this profile's folders and the database dump — never another profile's files."""
    folders = [raw_jobs_dir(profile)] + ([raw_companies_dir(profile)] if companies else [])
    rel = [str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p) for p in folders]
    return rel + ["data/scout_dump.sql"]


def steps(profile: str, companies: bool = True) -> list[tuple[str, list[str]]]:
    who = ["--profile", profile]
    plan = [
        ("Collect jobs from the profile's sources", ["scripts/run_jobs.py", *who]),
        ("Merge into the profile's jobs_master.json and archive old daily files",
         ["scripts/consolidate_jobs.py", *who]),
        ("Load the profile's jobs into the database", ["scripts/build_jobs_db.py", *who]),
    ]
    if companies:
        plan.append(("Collect companies", ["scripts/run_companies.py", *who]))
    if (ROOT / "scripts" / "generate_viewer.py").exists():
        plan.append(("Rebuild the profile's HTML viewer", ["scripts/generate_viewer.py", *who]))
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


def commit(profile: str, companies: bool) -> None:
    git = ["git", "-C", str(ROOT)]
    print("\n=== Commit ===", flush=True)
    existing = [p for p in commit_paths(profile, companies) if (ROOT / p).exists()]
    subprocess.run(git + ["add", "-A", "--", *existing], check=True)
    # --no-renames: an archived file shows as its old path (deleted) AND its new path (added),
    # so both halves of the move land in this commit.
    changed = subprocess.run(git + ["diff", "--cached", "--name-only", "--no-renames", "--", *existing],
                             capture_output=True, text=True, check=True).stdout.split("\n")
    changed = [f for f in changed if f]
    if not changed:
        print("Nothing new to commit.")
        return
    master = raw_jobs_dir(profile) / "jobs_master.json"
    total = len(json.loads(master.read_text(encoding="utf-8"))) if master.exists() else 0
    message = f"Daily run {date.today().isoformat()} [{profile}]: {total:,} jobs in master"
    # Commit exactly these files, even if other changes happen to be staged.
    result = subprocess.run(git + ["commit", "-m", message, "--", *changed])
    if result.returncode != 0:
        stop("the git commit failed (see the message above). The data is collected and saved; "
             f"fix the problem and commit {', '.join(commit_paths(profile, companies))}.")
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

    try:
        profile = get_profile(load_config(), args.profile)
    except (ValueError, FileNotFoundError) as e:
        stop(str(e))
    companies = bool(profile.get("companies", True))
    no_commit = args.no_commit
    if args.profile.endswith("_test") and not no_commit:
        print(f"Profile {args.profile} is a test profile (name ends in _test): nothing will be committed.")
        no_commit = True

    plan = steps(args.profile, companies)
    if args.dry_run:
        print("Steps, in order:")
        print("  0. Sync check (restore the database first if the other laptop's dump is newer)")
        for i, (label, cmd) in enumerate(plan, 1):
            print(f"  {i}. {label:<58} python {' '.join(cmd)}")
        print(f"  {len(plan) + 1}. {'Commit' if not no_commit else '(commit skipped)'}"
              f"{'':<52}git commit -- {' '.join(commit_paths(args.profile, companies))}")
        sync_check(dry_run=True)
        return

    sync_check(dry_run=False)
    for label, cmd in plan:
        run(label, cmd)
    if not no_commit:
        commit(args.profile, companies)
    print("\nDaily run complete.")


if __name__ == "__main__":
    main()
