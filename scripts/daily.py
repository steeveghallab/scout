"""
scripts/daily.py — the whole daily routine in one command.

  1. run_jobs.py             collect the profile's job sources  -> data/raw_jobs/<profile>/jobs_<today>.json
  2. consolidate_jobs.py     add to the profile's jobs_master.json, archive older daily files
  3. build_jobs_db.py        load the profile's jobs_master.json into data/scout.db
  4. send_jobs_to_turso.py   send the profile's jobs found today to Turso (`turso.database`)
  5. run_companies.py        collect company sources            -> data/raw_companies/<profile>/companies_master.json
                             (skipped when the profile has `companies: false`)
  6. generate_viewer.py      rebuild the profile's HTML viewer (only where that script exists)

Commits nothing. Stops at the first step that fails and says which.

Usage:
    python scripts/daily.py --profile SG [--dry-run]
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

from config import add_profile_argument, load_config, get_profile  # noqa: E402


def steps(profile: str, companies: bool = True) -> list[tuple[str, list[str]]]:
    who = ["--profile", profile]
    plan = [
        ("Collect jobs from the profile's sources", ["scripts/run_jobs.py", *who]),
        ("Merge into the profile's jobs_master.json and archive old daily files",
         ["scripts/consolidate_jobs.py", *who]),
        ("Load the profile's jobs into the database", ["scripts/build_jobs_db.py", *who]),
        ("Send today's jobs to Turso", ["scripts/send_jobs_to_turso.py", *who]),
    ]
    if companies:
        plan.append(("Collect companies", ["scripts/run_companies.py", *who]))
    if (ROOT / "scripts" / "generate_viewer.py").exists():
        plan.append(("Rebuild the profile's HTML viewer", ["scripts/generate_viewer.py", *who]))
    return plan


def stop(message: str) -> None:
    print(f"\nSTOPPED — {message}")
    sys.exit(1)


def run(label: str, args: list[str]) -> None:
    print(f"\n=== {label} ===", flush=True)
    result = subprocess.run([sys.executable, *args], cwd=ROOT)
    if result.returncode != 0:
        stop(f"'{label}' failed ({' '.join(args)}, exit code {result.returncode}). "
             "Nothing after it ran.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the whole daily routine in one command.")
    add_profile_argument(parser, "Profile name from config/profiles.yaml; a run never guesses whose search it is")
    parser.add_argument("--dry-run", action="store_true", help="Only print the steps, run nothing")
    args = parser.parse_args()

    try:
        profile = get_profile(load_config(), args.profile)
    except (ValueError, FileNotFoundError) as e:
        stop(str(e))
    companies = bool(profile.get("companies", True))

    plan = steps(args.profile, companies)
    if args.dry_run:
        print("Steps, in order:")
        for i, (label, cmd) in enumerate(plan, 1):
            print(f"  {i}. {label:<58} python {' '.join(cmd)}")
        return

    for label, cmd in plan:
        run(label, cmd)
    print("\nDaily run complete.")


if __name__ == "__main__":
    main()
