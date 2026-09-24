"""
scripts/run_jobs.py — full passive run.

Runs every passive plugin and writes data/raw_jobs/jobs_YYYY-MM-DD.json.
Compatible with scripts/consolidate_jobs.py → jobs_master.json workflow.

A full run runs every source, whatever its tier. Sources with NEEDS_BROWSER=True run when
Playwright can launch Chromium; if it can't, they are listed as skipped (no browser).

Usage:
    python scripts/run_jobs.py [--profile SG] [--refresh] [--source <name>]
"""

import argparse
import importlib
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config import load_config, get_profile  # noqa: E402
import db  # noqa: E402

PROJECT_ROOT = Path(__file__).parent.parent
PASSIVE_DIR = PROJECT_ROOT / "src" / "discovery" / "sources" / "passive"
DATA_DIR = PROJECT_ROOT / "data" / "raw_jobs"
CACHE_DIR = PROJECT_ROOT / "cache" / "passive"


def load_plugins() -> list[tuple]:
    plugins = []
    for path in sorted(PASSIVE_DIR.glob("*.py")):
        if path.name.startswith("_"):
            continue
        mod_name = f"discovery.sources.passive.{path.stem}"
        try:
            mod = importlib.import_module(mod_name)
        except Exception as e:
            print(f"  WARNING: could not import {path.stem}: {e}")
            continue
        cls_name = next(
            (name for name in dir(mod) if name.endswith("Source") and name != "BaseSource"),
            None,
        )
        if not cls_name:
            continue
        plugins.append((mod, getattr(mod, cls_name)))
    return plugins


# Adzuna's published default limits (developer.adzuna.com/docs/terms_of_service):
# 25/minute, 250/day, 1,000/week, 2,500/month. The per-minute limit isn't tracked here —
# it can only be respected inside adzuna.py itself (a pause between calls).
ADZUNA_LIMITS = {"daily": 250, "weekly": 1000, "monthly": 2500}


def _record_adzuna_quota(config: dict, profile: dict) -> None:
    """Estimate this run's Adzuna call count and record it against the daily,
    weekly and monthly limits. Uses the worst-case formula (keywords x countries
    x page_cap) — adzuna.py's pagination can exit early on a partial/empty page,
    so this is a safe upper bound, not an exact count. Only called when the run
    actually hit the API (not when adzuna.py served the day's cache file).
    Weeks are ISO weeks (Mon-Sun); Adzuna doesn't document how it defines a week."""
    adzuna_cfg = config.get("adzuna", {}) or {}
    if not adzuna_cfg.get("app_id") or not adzuna_cfg.get("app_key"):
        return  # adzuna.py skips itself without credentials — no calls made
    countries = adzuna_cfg.get("countries") or []
    keywords = (profile.get("keywords") or [])[:5]
    page_cap = 2  # matches adzuna.py's own cap
    calls = len(keywords) * len(countries) * page_cap
    if calls == 0:
        return
    today = date.today()
    iso_year, iso_week, _ = today.isocalendar()
    periods = {
        "daily": today.isoformat(),
        "weekly": f"{iso_year}-W{iso_week:02d}",
        "monthly": today.strftime("%Y-%m"),
    }
    conn = db.get_connection()
    for period_type, period_key in periods.items():
        db.record_api_call(conn, "adzuna", period_type, period_key, calls,
                           quota_limit=ADZUNA_LIMITS[period_type])
    conn.close()


def merge_with_today(existing: list[dict], new: list[dict]) -> tuple[list[dict], int]:
    """Combine today's already-saved jobs with this run's jobs.

    A source's earlier jobs are replaced only if that source returned jobs this run; sources
    that didn't run, failed, or returned nothing keep what they collected earlier today.
    Duplicates (same dedup_hash) are dropped, keeping the first. Returns (jobs, kept_count)."""
    refreshed = {j.get("source") for j in new}
    kept_jobs = [j for j in existing if j.get("source") not in refreshed]
    combined: list[dict] = []
    seen: set[str] = set()
    for job in kept_jobs + new:
        h = job.get("dedup_hash")
        if h and h in seen:
            continue
        if h:
            seen.add(h)
        combined.append(job)
    kept = sum(1 for j in combined if j.get("source") not in refreshed)
    return combined, kept


_browser_ok: bool | None = None


def _browser_available() -> bool:
    """True if Playwright can launch Chromium on this machine. Checked once per run."""
    global _browser_ok
    if _browser_ok is None:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                p.chromium.launch().close()
            _browser_ok = True
        except Exception:
            _browser_ok = False
    return _browser_ok


def main() -> None:
    parser = argparse.ArgumentParser(description="Run every passive plugin.")
    parser.add_argument("--profile", help="Profile name from config.yaml")
    parser.add_argument("--refresh", action="store_true",
                        help="Bypass cache — force re-fetch all sources")
    parser.add_argument("--source", metavar="NAME",
                        help="Run only this one source")
    args = parser.parse_args()

    # Config + profile
    try:
        config = load_config()
    except FileNotFoundError as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    try:
        profile = get_profile(config, args.profile)
    except ValueError as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    profile_name = profile.get("_name", args.profile or config.get("default_profile", "?"))
    print(f"Profile:   {profile_name}")
    print(f"Keywords:  {profile.get('keywords', [])}")
    print(f"Locations: {profile.get('locations', [])}")
    print()

    # Point cache at absolute path so plugins resolve it correctly wherever cwd is
    config["cache_dir"] = str(CACHE_DIR)

    all_plugins = load_plugins()

    sources_run = 0
    skipped_no_browser: list[str] = []
    sources_failed = 0
    all_jobs: list[dict] = []
    seen_hashes: set[str] = set()
    duplicates = 0

    for mod, cls in all_plugins:
        source_name = getattr(mod, "SOURCE_NAME", "") or cls.__name__
        needs_browser = getattr(mod, "NEEDS_BROWSER", False)

        if args.source and source_name != args.source:
            continue
        if needs_browser and not _browser_available():
            print(f"  SKIPPED {source_name}: needs a browser, but Playwright can't launch Chromium "
                  f"here (pip install playwright && playwright install chromium)")
            skipped_no_browser.append(source_name)
            continue

        # Instantiate
        try:
            source = cls(config)
        except Exception as e:
            print(f"  ERR {source_name}: failed to instantiate -- {e}")
            sources_failed += 1
            continue

        # Clear cache if --refresh
        if args.refresh:
            try:
                cache_path = source._cache_path()
                if cache_path.exists():
                    cache_path.unlink()
            except Exception:
                pass

        # Adzuna serves a same-day rerun from its cache file without calling the API —
        # check before running so quota tracking only counts real API calls.
        adzuna_from_cache = False
        if source_name == "adzuna":
            try:
                adzuna_from_cache = source._load_cache() is not None
            except Exception:
                adzuna_from_cache = False

        # Run
        try:
            jobs = source.run(profile)
            count = len(jobs)
            if count == 0:
                print(f"  SUSPECT {source_name}: 0 records returned")
            else:
                print(f"  OK {source_name}: {count} jobs")
            sources_run += 1

            for job in jobs:
                job["profile"] = profile_name
                h = job.get("dedup_hash")
                if h and h in seen_hashes:
                    duplicates += 1
                else:
                    if h:
                        seen_hashes.add(h)
                    all_jobs.append(job)

            # Counted even when 0 jobs are kept — the API calls still happened.
            if source_name == "adzuna" and not adzuna_from_cache:
                _record_adzuna_quota(config, profile)

        except Exception as e:
            print(f"  ERR {source_name}: {e}")
            sources_failed += 1

    # Write output — merged with anything already collected today, so a single-source run or a
    # source that fails this time never wipes jobs collected earlier today.
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    out_path = DATA_DIR / f"jobs_{today}.json"
    existing: list[dict] = []
    if out_path.exists():
        try:
            existing = json.loads(out_path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"ERROR: today's file {out_path.name} is unreadable ({e}) — not overwriting it.")
            sys.exit(1)
    final_jobs, kept = merge_with_today(existing, all_jobs)
    tmp = out_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(final_jobs, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    tmp.replace(out_path)

    jobs_fetched = len(all_jobs) + duplicates
    print()
    print("-" * 45)
    print(f"Sources run:        {sources_run:>6}")
    print(f"Sources skipped:    {len(skipped_no_browser):>6}  (no browser available)"
          + (f": {', '.join(skipped_no_browser)}" if skipped_no_browser else ""))
    print(f"Sources failed:     {sources_failed:>6}")
    print(f"Jobs fetched:       {jobs_fetched:>6,}")
    print(f"Duplicates removed: {duplicates:>6,}")
    if kept:
        print(f"Kept from earlier:  {kept:>6,}  (today's jobs from sources not refreshed this run)")
    print(f"Jobs in today file: {len(final_jobs):>6,}  ->  {out_path}")
    print("-" * 45)


if __name__ == "__main__":
    main()
