"""
scripts/daily.py — the whole daily routine in one command.

  1. run_jobs.py             collect the profile's job sources  -> data/raw_jobs/<profile>/jobs_<today>.json
  2. consolidate_jobs.py     add to the profile's jobs_master.json, archive older daily files
  3. send_jobs_to_turso.py   send the profile's jobs found today to Turso (`turso.database`)
  4. check_places.py         ask an AI about the profile's jobs whose place is doubtful (only when the profile has
                             `check_places: true`; a failure prints one line and the run goes on)
  5. run_companies.py        collect company sources            -> data/raw_companies/<profile>/companies_master.json
                             (skipped when the profile has `companies: false`)

Commits nothing. Stops at the first other step that fails and says which.

Usage:
    python scripts/daily.py --profile SG [--dry-run]
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
CHECK_PLACES = "scripts/check_places.py"
sys.path.insert(0, str(ROOT / "src"))

from config import add_profile_argument, load_config, get_profile  # noqa: E402


def steps(profile: str, companies: bool = True, check_places: bool = False) -> list[tuple[str, list[str]]]:
    who = ["--profile", profile]
    plan = [
        ("Collect jobs from the profile's sources", ["scripts/run_jobs.py", *who]),
        ("Merge into the profile's jobs_master.json and archive old daily files",
         ["scripts/consolidate_jobs.py", *who]),
        ("Send today's jobs to Turso", ["scripts/send_jobs_to_turso.py", *who]),
    ]
    if check_places:
        plan.append(("Check the doubtful places", [CHECK_PLACES, *who]))
    if companies:
        plan.append(("Collect companies", ["scripts/run_companies.py", *who]))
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


def run_check(label: str, args: list[str], minutes: int) -> None:
    """The jobs are already sent: a check that fails is only said, and its jobs are asked by the next run."""
    print(f"\n=== {label} ===", flush=True)
    try:
        code = subprocess.run([sys.executable, *args], cwd=ROOT, timeout=minutes * 60).returncode
        why = f"failed (exit code {code})" if code else None
    except subprocess.TimeoutExpired:
        why = f"cut off after {minutes} minutes"
    if why:
        print(f"  WARN [daily]: '{label}' {why}; the jobs left are asked by the next run")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the whole daily routine in one command.")
    add_profile_argument(parser, "Profile name from config/profiles.yaml; a run never guesses whose search it is")
    parser.add_argument("--dry-run", action="store_true", help="Only print the steps, run nothing")
    args = parser.parse_args()

    try:
        config = load_config()
        profile = get_profile(config, args.profile)
    except (ValueError, FileNotFoundError) as e:
        stop(str(e))
    companies = bool(profile.get("companies", True))

    plan = steps(args.profile, companies, bool(profile.get("check_places")))
    if args.dry_run:
        print("Steps, in order:")
        for i, (label, cmd) in enumerate(plan, 1):
            print(f"  {i}. {label:<58} python {' '.join(cmd)}")
        return

    for label, cmd in plan:
        if cmd[0] == CHECK_PLACES:
            run_check(label, cmd, config["place_ai"]["minutes"] + config["place_ai"]["last_ad_minutes"])
        else:
            run(label, cmd)
    print("\nDaily run complete.")


if __name__ == "__main__":
    main()
