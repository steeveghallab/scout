"""
scripts/run_jobs.py — full passive run.

Runs every passive plugin of a profile and writes data/raw_jobs/<profile>/jobs_YYYY-MM-DD.json.
Compatible with scripts/consolidate_jobs.py → jobs_master.json workflow.

A full run runs every source, whatever its tier. Sources with NEEDS_BROWSER=True run when
Playwright can launch Chromium; if it can't, they are listed as skipped (no browser).

Usage:
    python scripts/run_jobs.py --profile SG [--refresh] [--source <name>]
"""

import argparse
import hashlib
import importlib
import json
import sys
import threading
import time
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config import load_config, get_profile  # noqa: E402
from discovery.base import profile_slug  # noqa: E402
from paths import RAW_JOBS_ROOT, raw_jobs_dir  # noqa: E402
import db  # noqa: E402

PROJECT_ROOT = Path(__file__).parent.parent
PASSIVE_DIR = PROJECT_ROOT / "src" / "discovery" / "sources" / "passive"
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


def scope_hash(dedup_hash: str, profile_name: str, default_profile: str | None) -> str:
    """One job row per profile: two people track their own pipeline stage for the same posting.
    The default profile keeps the plain hash (its existing database rows stay valid); any other
    profile gets a hash that also depends on its name."""
    if not dedup_hash or profile_name == default_profile:
        return dedup_hash
    return hashlib.sha256(f"{dedup_hash}|profile:{profile_name}".encode()).hexdigest()


def select_plugins(all_plugins: list[tuple], profile: dict, only: str | None) -> list[tuple]:
    """The plugins this run uses. `--source` runs that one source (even when the profile's list
    leaves it out); otherwise the profile's `sources` list, or every source when it has none.
    A name in the list that matches no plugin raises ValueError."""
    def name_of(mod, cls):
        return getattr(mod, "SOURCE_NAME", "") or cls.__name__

    if only:
        return [(m, c) for m, c in all_plugins if name_of(m, c) == only]
    listed = profile.get("sources")
    if not listed:
        return all_plugins
    known = {name_of(m, c) for m, c in all_plugins}
    unknown = [n for n in listed if n not in known]
    if unknown:
        raise ValueError(f"profile {profile.get('_name', '?')}: `sources` names no such source: "
                         f"{', '.join(unknown)}")
    return [(m, c) for m, c in all_plugins if name_of(m, c) in set(listed)]


def _last_complete_date(profile_name: str, source_name: str):
    """Last complete fetch day of this source for this profile (a `date`), or None."""
    try:
        conn = db.get_connection()
        day = db.get_last_complete_date(conn, profile_name, source_name)
        conn.close()
        return date.fromisoformat(day) if day else None
    except Exception as e:  # the database is a helper here: never stop a run for it
        print(f"  WARN [{source_name}]: last-run date not read ({e})")
        return None


def _record_run_outcome(profile_name: str, source_name: str, source) -> None:
    """After a source ran: move its last-run day to today if its fetch completed, and store the
    money it spent. Both are skipped (with a warning) if the database cannot be written."""
    events = list(getattr(source, "spend_events", []) or [])
    completed = bool(getattr(source, "fetch_completed", False))
    if not events and not completed:
        return
    try:
        conn = db.get_connection()
        today = date.today().isoformat()
        if completed:
            db.set_last_complete_date(conn, profile_name, source_name, today)
        for ev in events:
            db.record_spend(conn, profile_name, ev["service"], today, ev.get("jobs"), ev["cost_usd"],
                            ev["cost_kind"], ev.get("account_month_usd"), ev.get("account_limit_usd"),
                            ev.get("cycle_end"))
        conn.close()
    except Exception as e:
        print(f"  WARN [{source_name}]: last-run date / spend not saved ({e})")


def merge_with_today(existing: list[dict], new: list[dict]) -> tuple[list[dict], int]:
    """Combine today's already-saved jobs with this run's jobs.

    A source's earlier jobs are replaced only if that source returned jobs this run for the same
    profile; other profiles' jobs, sources that didn't run, failed, or returned nothing keep what
    they collected earlier today. Duplicates (same dedup_hash, even across profiles) are dropped,
    keeping the first. Returns (jobs, kept_count)."""
    refreshed = {(j.get("source"), j.get("profile")) for j in new}
    kept_jobs = [j for j in existing if (j.get("source"), j.get("profile")) not in refreshed]
    combined: list[dict] = []
    seen: set[str] = set()
    for job in kept_jobs + new:
        h = job.get("dedup_hash")
        if h and h in seen:
            continue
        if h:
            seen.add(h)
        combined.append(job)
    kept = sum(1 for j in combined if (j.get("source"), j.get("profile")) not in refreshed)
    return combined, kept


def _read_today(path: Path) -> list[dict]:
    """Jobs already saved in today's file; [] when there is none. An unreadable file raises
    ValueError so the run stops instead of overwriting it."""
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        raise ValueError(f"today's file {path.name} is unreadable ({e}) — not overwriting it.")


def write_today(path: Path, new_jobs: list[dict]) -> tuple[int, int]:
    """Merge one source's jobs into today's file and save it (temp file, then swap, so a crash
    never leaves it half-written). Returns (jobs in the file, kept from other sources)."""
    merged, kept = merge_with_today(_read_today(path), new_jobs)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(merged, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    tmp.replace(path)
    return len(merged), kept


class SourceTimeout(Exception):
    """A source did not finish within the per-source time limit."""


def _run_with_timeout(fn, seconds: float):
    """Run fn() and return its result, or raise SourceTimeout after `seconds`. The work runs in
    a daemon thread; on timeout the thread is abandoned (it cannot be killed) so the run moves on."""
    box: dict = {}

    def target():
        try:
            box["result"] = fn()
        except BaseException as e:  # noqa: BLE001 — handed back to the caller
            box["error"] = e

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(seconds)
    if thread.is_alive():
        raise SourceTimeout()
    if "error" in box:
        raise box["error"]
    return box["result"]


def _record_status(path: Path, source: str, status: str, jobs: int, seconds: float, note: str) -> None:
    """Write one source's result (status, jobs kept, seconds, time, note) into the run-status
    file, so afterwards every source that ran is on record — even with 0 jobs."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        data[source] = {"status": status, "jobs": jobs, "seconds": round(seconds, 1),
                        "finished_at": datetime.now().isoformat(timespec="seconds"), "note": note}
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"  WARN: could not write the run-status file ({e})")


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
    parser.add_argument("--profile", required=True,
                        help="Profile name from config.yaml (required: a run never guesses whose search it is)")
    parser.add_argument("--refresh", action="store_true",
                        help="Bypass cache — force re-fetch all sources")
    parser.add_argument("--source", metavar="NAME",
                        help="Run only this one source")
    args = parser.parse_args()

    # Every line shows up at once even when the output goes to a file
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass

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
    try:
        all_plugins = select_plugins(all_plugins, profile, args.source)
    except ValueError as e:
        print(f"ERROR: {e}")
        sys.exit(1)
    if profile.get("sources") and not args.source:
        print(f"Sources:   {len(all_plugins)} listed in the profile "
              f"({', '.join(getattr(m, 'SOURCE_NAME', '') or c.__name__ for m, c in all_plugins)})")

    # Today's file is updated after every source, so a crash or a stop part-way through a run
    # keeps everything fetched so far. Check it is readable now, before hours of fetching.
    data_dir = raw_jobs_dir(profile_name)          # this profile's own folder
    data_dir.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    out_path = data_dir / f"jobs_{today}.json"
    status_path = CACHE_DIR / f"run_status_{today}_{profile_slug(profile_name)}.json"
    try:
        _read_today(out_path)
    except ValueError as e:
        print(f"ERROR: {e}")
        sys.exit(1)
    # Plugins reuse the description of a job already collected instead of loading its detail page
    # again. --refresh turns that off, like it does for the cache.
    # (a job's description is the same whoever searches, so every profile's master is read)
    config["known_jobs_files"] = [] if args.refresh else (
        [str(p) for p in sorted(RAW_JOBS_ROOT.glob("*/jobs_master.json"))] + [str(out_path)])
    max_seconds = (config.get("network", {}) or {}).get("max_seconds_per_source", 900)

    sources_run = 0
    skipped_no_browser: list[str] = []
    sources_failed = 0
    sources_timed_out: list[str] = []
    seen_hashes: set[str] = set()
    duplicates = 0
    fetched_new = 0
    final_count = len(_read_today(out_path))
    run_started = time.monotonic()
    total = len(all_plugins)

    for position, (mod, cls) in enumerate(all_plugins, start=1):
        source_name = getattr(mod, "SOURCE_NAME", "") or cls.__name__
        needs_browser = getattr(mod, "NEEDS_BROWSER", False)
        started = time.monotonic()

        print(f"[{position}/{total}] START {source_name}  ({datetime.now():%H:%M:%S})")

        if needs_browser and not _browser_available():
            print(f"  SKIPPED {source_name}: needs a browser, but Playwright can't launch Chromium "
                  f"here (pip install playwright && playwright install chromium)")
            skipped_no_browser.append(source_name)
            _record_status(status_path, source_name, "SKIPPED", 0, 0.0, "no browser")
            continue

        # Instantiate
        try:
            source = cls(config)
        except Exception as e:
            print(f"  ERR {source_name}: failed to instantiate -- {e}")
            sources_failed += 1
            _record_status(status_path, source_name, "ERR", 0, time.monotonic() - started, str(e))
            continue

        source.profile_name = profile_name   # cache files are per profile

        # Clear cache if --refresh
        if args.refresh:
            try:
                cache_path = source._cache_path()
                if cache_path.exists():
                    cache_path.unlink()
            except Exception:
                pass

        # The day of this profile's last complete fetch of this source: a source that supports it
        # fetches from that day on (that day included, so nothing published since is missed).
        source.since_date = _last_complete_date(profile_name, source_name)

        # Adzuna serves a same-day rerun from its cache file without calling the API —
        # check before running so quota tracking only counts real API calls.
        adzuna_from_cache = False
        if source_name == "adzuna":
            try:
                adzuna_from_cache = source._load_cache() is not None
            except Exception:
                adzuna_from_cache = False

        # Run — a source that takes longer than max_seconds is abandoned and reported, not waited for
        try:
            jobs = _run_with_timeout(lambda: source.run(profile), max_seconds)
        except SourceTimeout:
            seconds = time.monotonic() - started
            print(f"  TIMEOUT {source_name}: no result after {seconds:.0f}s (limit {max_seconds}s) "
                  f"— suspicious, moved on to the next source")
            sources_failed += 1
            sources_timed_out.append(source_name)
            _record_status(status_path, source_name, "TIMEOUT", 0, seconds, f"limit {max_seconds}s")
            continue
        except Exception as e:
            seconds = time.monotonic() - started
            print(f"  ERR {source_name}: {e}  ({seconds:.0f}s)")
            sources_failed += 1
            _record_status(status_path, source_name, "ERR", 0, seconds, str(e))
            continue

        seconds = time.monotonic() - started
        count = len(jobs)
        status = "OK" if count else "SUSPECT"
        if count == 0:
            print(f"  SUSPECT {source_name}: 0 records returned  ({seconds:.0f}s)")
        else:
            print(f"  OK {source_name}: {count} jobs  ({seconds:.0f}s)")
        sources_run += 1

        new_jobs: list[dict] = []
        for job in jobs:
            job["profile"] = profile_name
            job["dedup_hash"] = scope_hash(job.get("dedup_hash"), profile_name, config.get("default_profile"))
            h = job.get("dedup_hash")
            if h and h in seen_hashes:
                duplicates += 1
            else:
                if h:
                    seen_hashes.add(h)
                new_jobs.append(job)
        fetched_new += len(new_jobs)

        _record_run_outcome(profile_name, source_name, source)

        # Counted even when 0 jobs are kept — the API calls still happened.
        if source_name == "adzuna" and not adzuna_from_cache:
            _record_adzuna_quota(config, profile)

        # Save now, not at the end of the run: merged with what is already collected today, so
        # a single-source run or a source that returns nothing never wipes earlier jobs.
        final_count, _ = write_today(out_path, new_jobs)
        _record_status(status_path, source_name, status, count, seconds, "")
        print(f"  saved: {final_count:,} jobs in today's file")

    print()
    print("-" * 45)
    print(f"Sources run:        {sources_run:>6}")
    print(f"Sources skipped:    {len(skipped_no_browser):>6}  (no browser available)"
          + (f": {', '.join(skipped_no_browser)}" if skipped_no_browser else ""))
    print(f"Sources failed:     {sources_failed:>6}"
          + (f"  (timed out: {', '.join(sources_timed_out)})" if sources_timed_out else ""))
    print(f"Jobs fetched:       {fetched_new + duplicates:>6,}")
    print(f"Duplicates removed: {duplicates:>6,}")
    print(f"Jobs in today file: {final_count:>6,}  ->  {out_path}")
    print(f"Per-source results: {status_path}")
    print(f"Total time:         {(time.monotonic() - run_started) / 60:>6.1f} min")
    print("-" * 45)


if __name__ == "__main__":
    main()
