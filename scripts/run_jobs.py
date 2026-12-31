"""
scripts/run_jobs.py — full passive run.

Runs every passive plugin enabled in config/sources.yaml for the profile that fits its languages and countries
(a _test profile: its `sources` list) and writes data/raw_jobs/<profile>/jobs_YYYY-MM-DD.json. An enabled
source that does not fit is printed and recorded NOT RUN ("does not fit the profile's languages").
Compatible with scripts/consolidate_jobs.py → jobs_master.json workflow.

The profile's search (keywords, locations, nearby_km, languages) is its row in Turso (`profile_search`), read once
and given to each source's process, else config/profiles.yaml's; a Turso that cannot be read stops the run. A city
of the search that is unknown or names several places is not searched, printed, and written in Turso as not found
(`profile_search.not_found`); a search with no city, or none known, stops the run.

A full run runs every source, whatever its tier. Sources with NEEDS_BROWSER=True run when
Playwright can launch Chromium; if it can't, they are recorded NOT RUN ("browser missing: …"). A source that does
not run for a key or setting it lacks (base.py not_run) is recorded NOT RUN with what is missing.

Each source runs in its own process (this script with --worker), up to limits.sources_at_once at
once. A source runs until it ends: only each of its searches has a time limit
(limits.stop_search_after_seconds, base.py run_search). Only this main process writes today's file, the run-status file
and the run state (last complete date, Adzuna calls, spend, each source's result: the Turso database `turso.database` names). A source
whose last complete date Turso cannot give does not run and is reported ERR. A source with
a search not fetched keeps the jobs of its ended searches (killed, crashed or ended in error: its
partial file, base.py run_search) and is reported PARTIAL, or ERR when it has none; each search not
fetched is printed at the end of the run.

A profile with `test_rotation: N` and no --source runs the N sources of `test_rotation_sources`
(config/settings.yaml) with the oldest test pass, never passed first; a listed source that ends OK
is a pass, saved in the Turso database (`test_rotation`); the run prints how many passed and which never did.

Usage:
    python scripts/run_jobs.py --profile SG [--refresh] [--source <name>] [--sequential]
"""

import argparse
import importlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from certificates import use_own_certificates  # noqa: E402
from config import add_profile_argument, apply_search, get_profile, load_config  # noqa: E402
from discovery import apify  # noqa: E402
from discovery.base import check_settings, profile_slug  # noqa: E402
from discovery.language import profile_languages  # noqa: E402
from discovery.sources.passive.adzuna import (keywords_to_search, no_keyword_reason, page_limit as adzuna_page_limit,  # noqa: E402
                                              searches as adzuna_searches)
from discovery.offers import places_fit, profile_hash  # noqa: E402
from discovery.places import city_countries, residence, update_places, without_unknown_cities  # noqa: E402
from discovery.work_mode import wants_remote  # noqa: E402
from paths import RAW_JOBS_ROOT, raw_jobs_dir  # noqa: E402
import db  # noqa: E402
import turso_db  # noqa: E402

PROJECT_ROOT = Path(__file__).parent.parent
PASSIVE_DIR = PROJECT_ROOT / "src" / "discovery" / "sources" / "passive"
CACHE_DIR = PROJECT_ROOT / "cache" / "passive"


def load_plugins() -> list[tuple]:
    plugins = (_load_plugin(path.stem) for path in sorted(PASSIVE_DIR.glob("*.py")) if not path.name.startswith("_"))
    return [plugin for plugin in plugins if plugin]


def source_name(mod, cls) -> str:
    """A plugin's source name: its SOURCE_NAME, else its class name."""
    return getattr(mod, "SOURCE_NAME", "") or cls.__name__


# Adzuna's published default limits (developer.adzuna.com/docs/terms_of_service):
# 25/minute, 250/day, 1,000/week, 2,500/month. The per-minute limit isn't tracked here —
# it can only be respected inside adzuna.py itself (a pause between calls). The daily limit
# recorded is Scout's own: adzuna.daily_calls.
ADZUNA_LIMITS = {"weekly": 1000, "monthly": 2500}


def _adzuna_plan(config: dict, profile: dict) -> dict[str, str | None]:
    """The profile's keywords this run searches on Adzuna (adzuna.keywords_to_search), each with the day it
    was last searched in full (None: never), from those days and every profile's calls today, read in Turso.
    The calls today are those of every Turso database (turso_db.DATABASES): test and prod runs use the same
    Adzuna account. Raises when one of them cannot be read (_on_turso)."""
    today = date.today().isoformat()
    searched = _on_turso("adzuna", lambda conn: db.get_keyword_searches(conn, profile["_name"], "adzuna"))
    calls_today = sum(_on_turso("adzuna", lambda conn: db.get_calls_used(conn, "adzuna", "daily", today), target)
                      for target in turso_db.DATABASES)
    return {keyword: searched.get(keyword) for keyword in keywords_to_search(profile, config, searched, calls_today, today)}


def _uses_apify(config: dict, profile: dict, cls) -> bool:
    """The source `cls` goes through Apify (apify.ApifySource) and use_apify is on for this profile."""
    return isinstance(cls, type) and issubclass(cls, apify.ApifySource) and bool(
        cls.setting(profile, config, "use_apify"))


def _apify_plan(config: dict, profile: dict, name: str, cls) -> list[str]:
    """The profile's keywords this run searches on the source `name` through Apify (apify.keywords_to_search),
    from the days they were last searched on it and the profile's Apify spend today, by every source and by this
    one, read in the Turso database the run uses (apify.budget_left). Raises when it cannot be read (_on_turso)."""
    today = date.today().isoformat()
    searched, spent, spent_here = _on_turso(name, lambda conn: (
        db.get_keyword_searches(conn, profile["_name"], name),
        db.get_spend(conn, profile["_name"], "apify", today),
        db.get_spend(conn, profile["_name"], "apify", today, name)))
    left = apify.budget_left(profile, config, name, spent, spent_here)
    return apify.keywords_to_search(profile, searched, left, cls.keyword_cost(profile, config))


def _record_keywords_searched(profile: dict, source: str, keywords: list[str]) -> None:
    """Record `keywords` as searched today on `source`, in Turso (_on_turso); a Turso that cannot be written gives
    a warning."""
    try:
        _on_turso(source, lambda conn: db.set_keywords_searched(conn, profile["_name"], source, keywords,
                                                                 date.today().isoformat()))
    except (Exception, SystemExit) as e:
        print(f"  WARN [{source}]: keywords searched not saved in Turso ({e})")


def _turns_plan(profile: dict, name: str, cls) -> dict[str, str | None]:
    """Every search of the profile on `name`, a source with `requests_per_run` (config/sources.yaml), in the order this
    run asks them: never tried first, then tried longest ago, ties in the profile's order; each with the day it was
    last read in full (None: never). Read in Turso; raises when it cannot be read (_on_turso)."""
    done, tried = _on_turso(name, lambda conn: (db.get_keyword_searches(conn, profile["_name"], name),
                                                db.get_keyword_searches(conn, profile["_name"], f"{name}:tried")))
    order = sorted(cls.search_names(profile), key=lambda search: (search in tried, tried.get(search, "")))
    return {search: done.get(search) for search in order}


def _record_searches(profile: dict, name: str, outcome: dict) -> None:
    """The searches of `name` tried and read in full in this run (source_outcome), for the next _turns_plan."""
    if outcome["searches_tried"]:
        _record_keywords_searched(profile, f"{name}:tried", outcome["searches_tried"])
    if outcome["searches_done"]:
        _record_keywords_searched(profile, name, outcome["searches_done"])


def _record_adzuna_quota(config: dict, profile: dict, keywords: list[str], searched: bool) -> None:
    """Estimate this run's Adzuna call count for `keywords` and record it against the daily,
    weekly and monthly limits; when `searched` (every search fetched), record `keywords` as searched
    today. All in one write, sent once more after a lost connection and added once (_on_turso, db.write_once).
    Uses the worst-case formula (adzuna.py's searches x its page limit) — adzuna.py's pagination
    can exit early on a partial/empty page, so this is a safe upper bound, not an exact count. Only
    called when the run actually hit the API (not when adzuna.py served the day's cache file).
    Weeks are ISO weeks (Mon-Sun); Adzuna doesn't document how it defines a week."""
    adzuna_cfg = config["adzuna"]
    calls = len(adzuna_searches(profile, config, keywords)) * adzuna_page_limit(config)[0]
    if calls == 0:
        return
    today = date.today()
    iso_year, iso_week, _ = today.isocalendar()
    periods = {
        "daily": today.isoformat(),
        "weekly": f"{iso_year}-W{iso_week:02d}",
        "monthly": today.strftime("%Y-%m"),
    }
    def write(conn) -> None:
        for period_type, period_key in periods.items():
            db.record_api_call(conn, "adzuna", period_type, period_key, calls,
                               quota_limit=ADZUNA_LIMITS.get(period_type, adzuna_cfg["daily_calls"]))
        if searched:
            db.set_keywords_searched(conn, profile["_name"], "adzuna", keywords, today.isoformat())

    key = uuid.uuid4().hex
    try:
        _on_turso("adzuna", lambda conn: db.write_once(conn, key, write))
    except (Exception, SystemExit) as e:
        print(f"  WARN [adzuna]: API calls / keywords searched not saved in Turso ({e})")


def scope_hash(dedup_hash: str, profile_name: str, default_profile: str | None) -> str:
    """One job row per profile: two people track their own pipeline stage for the same posting.
    The default profile keeps the plain hash (its existing database rows stay valid); any other
    profile gets a hash that also depends on its name."""
    if not dedup_hash or profile_name == default_profile:
        return dedup_hash
    return profile_hash(dedup_hash, profile_name)


def _valid_enabled(enabled) -> bool:
    """True when a source's `enabled` is true, false or a non-empty list of profile names."""
    if isinstance(enabled, list):
        return bool(enabled) and all(isinstance(n, str) for n in enabled)
    return isinstance(enabled, bool)


def _enabled_for(enabled, profile_name: str) -> bool:
    """True when a source's `enabled` is true or lists the profile."""
    return enabled is True or (isinstance(enabled, list) and profile_name in enabled)


def select_plugins(all_plugins: list[tuple], profile: dict, only: str | None, facts: dict,
                   rotation: list[str] | None = None) -> list[tuple]:
    """The plugins this run uses. `--source` runs that one source; a test rotation runs the sources it
    picked; a profile whose name ends in `_test` runs the sources of its `sources` list; otherwise every
    source whose `enabled` in config/sources.yaml (`facts`) is true or lists the profile. Raises ValueError
    when a source's `enabled` is not true, false or a list of profile names, when a profile not ending in
    `_test` has `sources`, or when a listed name matches no plugin."""
    profile_name = profile.get("_name", "?")
    wrong = [source_name(m, c) for m, c in all_plugins
             if not _valid_enabled((facts.get(source_name(m, c)) or {}).get("enabled"))]
    if wrong:
        raise ValueError(f"config/sources.yaml: `enabled` must be true, false or a list of profile names for: "
                         f"{', '.join(wrong)}")
    if profile.get("sources") and not profile_name.endswith("_test"):
        raise ValueError(f"profile {profile_name}: `sources` is only for a profile whose name ends in _test; "
                         f"a profile runs every source enabled in config/sources.yaml")
    if only:
        return [(m, c) for m, c in all_plugins if source_name(m, c) == only]
    listed = rotation if rotation is not None else profile.get("sources")
    if not listed:
        return [(m, c) for m, c in all_plugins
                if _enabled_for(facts[source_name(m, c)]["enabled"], profile_name)]
    known = {source_name(m, c) for m, c in all_plugins}
    unknown = [n for n in listed if n not in known]
    if unknown:
        raise ValueError(f"profile {profile_name}: `sources` names no such source: {', '.join(unknown)}")
    return [(m, c) for m, c in all_plugins if source_name(m, c) in set(listed)]


def _fact(entry: dict, name: str):
    """The value of one fact of a source in config/sources.yaml; None when it is `unknown` or absent."""
    fact = entry.get(name)
    return fact.get("value") if isinstance(fact, dict) else None


def source_misfit(entry: dict, profile: dict, city_codes: list[str]) -> str | None:
    """Why an enabled source does not fit the profile: "language" when none of its `languages` is among the
    profile's ([] = any), "country" when it is domestic (market 1, or 2 for a profile that does not want
    remote jobs) and none of the profile's cities (`city_codes`) is in its `countries`, "sector" when none of its
    `sectors` is among the profile's ([] = any; a profile with no `sectors` = any). None when it fits;
    an unknown fact fits."""
    languages = _fact(entry, "languages")
    if languages and not set(languages) & set(profile.get("languages") or []):
        return "language"
    market, countries = _fact(entry, "market"), _fact(entry, "countries")
    domestic = market == 1 or (market == 2 and not wants_remote(profile))
    if domestic and countries and not set(countries) & set(city_codes):
        return "country"
    sectors = _fact(entry, "sectors")
    if sectors and profile.get("sectors") and not set(sectors) & set(profile["sectors"]):
        return "sector"
    return None


def split_by_fit(plugins: list[tuple], profile: dict, facts: dict,
                 city_codes: list[str]) -> tuple[list[tuple], list[tuple[str, str]]]:
    """The plugins that fit the profile, and (source, why) of each one left out (source_misfit)."""
    kept, left_out = [], []
    for mod, cls in plugins:
        name = source_name(mod, cls)
        why = source_misfit(facts.get(name) or {}, profile, city_codes)
        if why:
            left_out.append((name, why))
        else:
            kept.append((mod, cls))
    return kept, left_out


def _turso(target: str | None = None):
    """A new connection to the Turso database `target`, else the one the run uses (turso_db.connect). Raises
    SystemExit when its settings are wrong or empty."""
    return turso_db.connect(target=target)


def _on_turso(label: str, work, target: str | None = None):
    """`work(conn)` on a new connection to Turso (_turso), committed, and its result; a lost connection is sent
    once more (turso_db.send_retrying). Raises when the database cannot be read or written."""
    def send():
        conn = _turso(target)
        try:
            result = work(conn)
            conn.commit()
            return result
        finally:
            conn.close()

    return turso_db.send_retrying(send, label)


def _with_search(profile: dict) -> tuple[dict, dict | None]:
    """`profile` with its saved search in Turso (apply_search), and that search; with no row, `profile` as
    config/profiles.yaml gives it, and None. Raises SystemExit when Turso cannot be read (_on_turso)."""
    try:
        search = _on_turso("search", lambda conn: db.get_profile_search(conn, profile["_name"]))
    except (Exception, SystemExit) as e:
        raise SystemExit(f"search not read from Turso ({e})")
    return (apply_search(profile, search), search) if search else (profile, None)


def _skip_unknown_cities(profile: dict, search: dict | None) -> dict:
    """`profile` without its cities that are unknown or name several places (without_unknown_cities), each printed;
    with a `search` saved in Turso, those cities written as its not found (_on_turso; a Turso that cannot be written
    gives a warning). Raises SystemExit when no city is left."""
    kept, unknown = without_unknown_cities(profile)
    for city in unknown:
        print(f'WARN: city "{city}" not searched: it is not a known place or names several; '
              f'write it as "City, Country" or "City, State or region, Country"')
    if search:
        try:
            _on_turso("search", lambda conn: db.set_not_found(conn, profile["_name"], unknown))
        except (Exception, SystemExit) as e:
            print(f"  WARN: cities not found not saved in Turso ({e})")
    if not city_countries(kept):
        raise SystemExit(f"no city of the search is a known place ({', '.join(unknown)})" if unknown
                         else "the search has no city: add at least one")
    return kept


class LastDateUnknown(Exception):
    """Turso cannot give a source's last complete date: the source does not run."""


def _last_complete_date(profile_name: str, source_name: str):
    """Last complete fetch day of this source for this profile (a `date`), or None when it has none,
    from Turso (_on_turso). Raises LastDateUnknown when Turso cannot be read."""
    try:
        day = _on_turso(source_name, lambda conn: db.get_last_complete_date(conn, profile_name, source_name))
    except (Exception, SystemExit) as e:
        raise LastDateUnknown(str(e)) from e
    return date.fromisoformat(day) if day else None


def _store_outcome(profile_name: str, source_name: str, outcome: dict) -> None:
    """A source's process outcome (source_outcome), whatever its status: its last-run day and its spend, in Turso."""
    _record_run_outcome(profile_name, source_name, SimpleNamespace(
        fetch_completed=outcome["fetch_completed"], spend_events=outcome["spend_events"]))


def _record_run_outcome(profile_name: str, source_name: str, source) -> None:
    """After a source ran: move its last-run day to today if its fetch completed, and store the
    money it spent, in Turso, in one write sent once more after a lost connection and added once (_on_turso,
    db.write_once). A Turso that cannot be written gives a warning; the run goes on."""
    events = list(getattr(source, "spend_events", []) or [])
    completed = bool(getattr(source, "fetch_completed", False))
    if not events and not completed:
        return
    today = date.today().isoformat()
    spends = [{"profile": profile_name, "service": ev["service"], "run_date": today, "jobs": ev.get("jobs"),
               "cost_usd": ev["cost_usd"], "cost_kind": ev["cost_kind"],
               "account_month_usd": ev.get("account_month_usd"),
               "account_limit_usd": ev.get("account_limit_usd"), "cycle_end": ev.get("cycle_end"),
               "source": source_name}
              for ev in events]
    def write(conn) -> None:
        if completed:
            db.set_last_complete_date(conn, profile_name, source_name, today)
        for spend in spends:
            db.record_spend(conn, **spend)

    key = uuid.uuid4().hex
    try:
        _on_turso(source_name, lambda conn: db.write_once(conn, key, write))
    except (Exception, SystemExit) as e:
        print(f"  WARN [{source_name}]: last-run date / spend not saved in Turso ({e})")


def rotation_pick(listed: list[str], passes: dict[str, str], count: int) -> list[str]:
    """The `count` sources of `listed` a test rotation runs next: never passed first, then the oldest
    last pass, ties by name. `passes`: source → day of its last pass."""
    return sorted(listed, key=lambda name: (name in passes, passes.get(name, ""), name))[:count]


def _test_passes() -> dict[str, str]:
    """Each source's day of last test pass, from Turso (_on_turso). Raises SystemExit when Turso cannot be read."""
    try:
        passes = _on_turso("test rotation", db.get_test_passes)
    except (Exception, SystemExit) as e:
        raise SystemExit(f"test rotation not read from Turso ({e})")
    return passes


def _record_test_pass(config: dict, profile: dict, source_name: str, status: str, jobs: int) -> bool:
    """On a profile with `test_rotation`, a source of `test_rotation_sources` that ended OK (≥ 1 job)
    passed: its day and one pass more are saved in Turso, sent once more after a lost connection and added once
    (_on_turso, db.write_once). True when saved; Turso that cannot be written is skipped with a warning."""
    if (not profile.get("test_rotation") or status != "OK" or not jobs
            or source_name not in (config.get("test_rotation_sources") or [])):
        return False
    key = uuid.uuid4().hex
    try:
        _on_turso(source_name, lambda conn: db.write_once(
            conn, key, lambda c: db.record_test_pass(c, source_name, date.today().isoformat())))
        return True
    except (Exception, SystemExit) as e:
        print(f"  WARN [{source_name}]: test pass not saved in Turso ({e})")
        return False


def print_test_rotation(listed: list[str], passed: set[str]) -> None:
    """How many listed sources have passed a test run, and the ones never passed."""
    never = [name for name in listed if name not in passed]
    print(f"Test rotation: passed {len(listed) - len(never)} of {len(listed)}")
    if never:
        print(f"  never passed: {', '.join(never)}")


def merge_with_today(existing: list[dict], new: list[dict], replace: bool = True) -> tuple[list[dict], int]:
    """Combine today's already-saved jobs with this run's jobs.

    A source's earlier jobs are replaced only if that source returned jobs this run for the same
    profile; other profiles' jobs, sources that didn't run, failed, or returned nothing keep what
    they collected earlier today. A partial fetch (`replace` False) replaces none: its jobs are added,
    a job it found again takes its new version. Duplicates (same dedup_hash and places that fit, places_fit of
    src/discovery/offers.py, even across profiles) are dropped, keeping the first: the same dedup_hash in another
    place is another job. Returns (jobs, kept_count)."""
    def same_job(job, others):
        return bool(job.get("dedup_hash")) and any(
            o.get("dedup_hash") == job["dedup_hash"] and places_fit(o, job) for o in others)

    if replace:
        refreshed = {(j.get("source"), j.get("profile")) for j in new}
        kept_jobs = [j for j in existing if (j.get("source"), j.get("profile")) not in refreshed]
    else:
        kept_jobs = [j for j in existing if not same_job(j, new)]
    combined: list[dict] = []
    seen: dict[str, list[dict]] = {}   # dedup_hash → its jobs, one per place
    for job in kept_jobs + new:
        if same_job(job, seen.get(job.get("dedup_hash"), [])):
            continue
        if job.get("dedup_hash"):
            seen.setdefault(job["dedup_hash"], []).append(job)
        combined.append(job)
    kept_ids = {id(j) for j in kept_jobs}
    kept = sum(1 for j in combined if id(j) in kept_ids)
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


def write_today(path: Path, new_jobs: list[dict], waits: dict, replace: bool = True) -> tuple[int, int]:
    """Merge one source's jobs into today's file and save it (temp file, then swap, so a crash
    never leaves it half-written); `replace` as merge_with_today, `waits` of config/settings.yaml.
    Returns (jobs in the file, kept)."""
    merged, kept = merge_with_today(_read_today(path), new_jobs, replace)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(merged, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    # On Windows the swap fails while a source process is reading the file: wait and try again.
    for attempt in range(25):
        try:
            tmp.replace(path)
            break
        except PermissionError:
            if attempt == 24:
                raise
            time.sleep(waits["save_retry_seconds"])
    return len(merged), kept


# Sources that call the same site never run at the same time (same group name).
SAME_SITE = {
    "indeed_es": "indeed", "indeed_fr": "indeed",   # both Indeed, through JobSpy
    "jobs_ch": "jobcloud", "jobup_ch": "jobcloud",  # the same company's job search service
    "infojobs_api": "apify", "linkedin": "apify",   # both through Apify (api.apify.com), one budget per profile
}


@dataclass
class SourceTask:
    """One source to run in its own process: `cmd` is the command line of that process."""
    name: str
    position: int
    cmd: list[str]
    result_path: Path
    log_path: Path
    needs_browser: bool = False
    group: str | None = None
    proc: subprocess.Popen | None = field(default=None, repr=False)
    started: float = 0.0
    started_at: str = ""


def _start_process(task: SourceTask) -> None:
    """Start the task's process; everything it prints goes to its log file."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
    extra = {} if os.name == "nt" else {"start_new_session": True}   # own group, killed as one
    with task.log_path.open("w", encoding="utf-8") as log:
        task.proc = subprocess.Popen(task.cmd, stdout=log, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, env=env, cwd=PROJECT_ROOT, **extra)
    task.started = time.monotonic()
    task.started_at = f"{datetime.now():%H:%M:%S}"


def kill_process_tree(proc: subprocess.Popen, wait_seconds: float) -> None:
    """Kill a source's process and every process it started (Chromium included), and wait `wait_seconds` at most
    for it to end."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        proc.wait(timeout=wait_seconds)
    except subprocess.TimeoutExpired:
        proc.kill()


def run_parallel(tasks: list[SourceTask], max_concurrent: int,
                 on_start, on_finish, waits: dict) -> None:
    """Run each task in its own process, at most `max_concurrent` at once, in list order: at most
    one browser source at a time, and never two tasks of the same `group`. A task runs until it
    ends. `on_start(task)` is called when a task starts; `on_finish(task, seconds)` when it ends,
    one task at a time, in this process. `waits`: those of config/settings.yaml.
    Stopping this function (Ctrl+C, an error) kills every task still running."""
    max_concurrent = max(1, int(max_concurrent))
    pending = list(tasks)
    running: list[SourceTask] = []
    try:
        while pending or running:
            for task in list(pending):
                if len(running) >= max_concurrent:
                    break
                if task.needs_browser and any(t.needs_browser for t in running):
                    continue
                if task.group and any(t.group == task.group for t in running):
                    continue
                pending.remove(task)
                _start_process(task)
                running.append(task)
                on_start(task)
            for task in list(running):
                if task.proc.poll() is not None:
                    running.remove(task)
                    on_finish(task, time.monotonic() - task.started)
            if running:
                time.sleep(waits["check_sources_seconds"])
    finally:
        for task in running:
            kill_process_tree(task.proc, waits["stopped_source_seconds"])


def _load_plugin(source_name: str) -> tuple | None:
    """The (module, class) of one source. Plugin files are named after their SOURCE_NAME."""
    try:
        mod = importlib.import_module(f"discovery.sources.passive.{source_name}")
    except Exception as e:
        print(f"  WARNING: could not import {source_name}: {e}")
        return None
    cls_name = next((n for n in dir(mod) if n.endswith("Source") and n != "BaseSource"), None)
    return (mod, getattr(mod, cls_name)) if cls_name else None


def run_worker(source_name: str, config: dict, profile: dict, since: str | None, refresh: bool,
               result_path: Path, keywords: dict[str, str | None] | None = None) -> None:
    """Inside a source's own process: run that one source (Adzuna: on `keywords`, each with its day last searched;
    a source with `requests_per_run`: on `keywords`, its searches in order, each with its day last read in full; InfoJobs through Apify: on the `keywords` list) and write its outcome to `result_path`
    (jobs, fetch_completed, page_limit_reached, spend_events, adzuna_from_cache, searches_not_fetched,
    received, asked_since, searches_run, searches_done, searches_tried, empty_answers, dropped, job_pages, not_run, error). While it runs, the source writes the jobs of each ended search to partial_path(result_path).
    Writes nothing else."""
    result = {"jobs": None, "error": None, "fetch_completed": False, "page_limit_reached": False,
              "spend_events": [], "adzuna_from_cache": False, "searches_not_fetched": [],
              "received": None, "asked_since": None, "searches_run": [], "searches_done": [], "searches_tried": [], "empty_answers": [], "dropped": {},
              "job_pages": {}, "not_run": None}
    plugin = _load_plugin(source_name)
    if plugin is None:
        result["error"] = "plugin not found"
    else:
        try:
            source = plugin[1](config)
        except Exception as e:
            result["error"] = f"failed to instantiate -- {e}"
        else:
            source.profile_name = profile["_name"]   # cache files are per profile
            source.partial_path = partial_path(result_path)
            if refresh:
                try:
                    cache_path = source._cache_path()
                    if cache_path.exists():
                        cache_path.unlink()
                except Exception:
                    pass
            # The day of this profile's last complete fetch of this source: a source that supports
            # it fetches from that day on (that day included, so nothing published since is missed).
            source.since_date = date.fromisoformat(since) if since else None
            if keywords is not None:
                source.keywords_today = keywords
            # Adzuna serves a same-day rerun from its cache file without calling the API — checked
            # before running so quota tracking only counts real API calls.
            if source_name == "adzuna":
                try:
                    result["adzuna_from_cache"] = source._load_cache() is not None
                except Exception:
                    pass
            try:
                result["jobs"] = source.run(profile)
            except Exception as e:
                result["error"] = str(e) or type(e).__name__
            result["fetch_completed"] = bool(getattr(source, "fetch_completed", False))
            result["page_limit_reached"] = bool(getattr(source, "page_limit_reached", False))
            result["spend_events"] = list(getattr(source, "spend_events", []) or [])
            result["searches_not_fetched"] = list(getattr(source, "searches_not_fetched", []) or [])
            result["received"] = getattr(source, "received", None)
            asked_since = getattr(source, "asked_since", None)
            result["asked_since"] = asked_since.isoformat() if asked_since else None
            result["searches_run"] = list(getattr(source, "searches_run", []) or [])
            result["searches_done"] = list(getattr(source, "searches_done", []) or [])
            result["searches_tried"] = list(getattr(source, "searches_tried", []) or [])
            result["empty_answers"] = list(getattr(source, "empty_answers", []) or [])
            result["dropped"] = dict(getattr(source, "dropped", {}) or {})
            result["job_pages"] = {"opened": getattr(source, "_detail_loaded", 0),
                                   "reused": getattr(source, "_detail_reused", 0)}
            result["not_run"] = getattr(source, "not_run_reason", None)
    tmp = result_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, default=str), encoding="utf-8")
    tmp.replace(result_path)


def _read_result(path: Path) -> dict | None:
    """A source process's outcome, or None when it wrote none (it crashed or was killed)."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def partial_path(result_path: Path) -> Path:
    """The file a source's process writes the jobs of each ended search to while it runs."""
    return result_path.with_suffix(".partial.json")


def source_outcome(result_path: Path, returncode) -> dict:
    """What one source's process left: status (OK, EMPTY, PARTIAL, ERR, NOT RUN), jobs,
    searches_not_fetched ({"search", "reason"}), note, error (None when it ended without one), and its
    result's fetch_completed, spend_events, adzuna_from_cache, received, dropped, searches_done, searches_tried. A source with a search not
    fetched is PARTIAL with the jobs of its ended searches (for one crashed or ended in error: its partial file)
    when it has some, else ERR. With every search fetched: EMPTY when the site sent 0 records, else OK (0 jobs
    kept included); the note says what was received, kept and dropped (_status_note). A source that did not run
    (base.py not_run) is NOT RUN, its note what is missing."""
    result = _read_result(result_path)
    outcome = {"jobs": [], "searches_not_fetched": [], "error": None, "note": "", "fetch_completed": False,
               "spend_events": list((result or {}).get("spend_events") or []), "adzuna_from_cache": False,
               "received": None, "dropped": {}, "searches_done": (result or {}).get("searches_done") or [],
               "searches_tried": (result or {}).get("searches_tried") or []}
    if result is not None and not result.get("error") and result.get("not_run"):
        outcome.update(status="NOT RUN", note=result["not_run"])
        return outcome
    if result is not None and not result.get("error"):
        jobs = result.get("jobs") or []
        searches = result.get("searches_not_fetched") or []
        received = result.get("received")
        outcome.update(jobs=jobs, searches_not_fetched=searches, note=_status_note(result, len(jobs)),
                       fetch_completed=bool(result.get("fetch_completed")),
                       adzuna_from_cache=bool(result.get("adzuna_from_cache")),
                       received=received, dropped=result.get("dropped") or {},
                       status="PARTIAL" if searches and jobs else "ERR" if searches
                       else "OK" if jobs or received else "EMPTY")
        if outcome["status"] == "ERR":
            outcome["error"] = outcome["note"] = (f"0 jobs, {len(searches)} searches not fetched "
                                                  f"(listed at the end)")
        return outcome
    partial = _read_result(partial_path(result_path)) or {}
    searches = list((result or {}).get("searches_not_fetched") or partial.get("searches_not_fetched") or [])
    if result is None:
        stop = f"the source's process stopped without a result (exit code {returncode})"
        outcome["error"] = outcome["note"] = stop
    else:
        stop = outcome["error"] = outcome["note"] = result["error"]
    if partial.get("running"):
        searches.append({"search": partial["running"],
                         "reason": f"{stop} during this search; later searches not run"})
    jobs = partial.get("jobs") or []
    outcome.update(jobs=jobs, searches_not_fetched=searches,
                   status="PARTIAL" if jobs else "ERR")
    return outcome


def print_searches_not_fetched(items: list[tuple[str, dict]]) -> None:
    """The end-of-run list of each search not fetched: source, search, reason."""
    if not items:
        return
    print("Searches not fetched (fetch not complete; the next run fetches the same days again):")
    for source, search in items:
        print(f"  {source}  {search['search']}  {search['reason']}")


def _status_note(result: dict, kept: int) -> str:
    """The run-status note of a source that ended without an error: the records the site sent (since the day
    asked for, when there is one), the jobs kept and each reason for the others; with 0 records, each search
    run and what it returned, with the kind of each of its answers that held no job (empty_answers; one outside
    any search run is listed after them); "page limit reached" when the fetch stopped there; the job pages opened and
    reused from an earlier run, when there is one.
    E.g. "40 received since 2026-12-10, 0 kept; dropped: 32 outside the profile's places or remote rules"."""
    parts = []
    received = result.get("received")
    if received is not None:
        since = f" since {result['asked_since']}" if result.get("asked_since") else ""
        if received:
            dropped = ", ".join(f"{n} {why}" for why, n in (result.get("dropped") or {}).items())
            parts.append(f"{received} received{since}, {kept} kept" + (f"; dropped: {dropped}" if dropped else ""))
        else:
            kinds: dict[str, list[str]] = {}
            for empty in result.get("empty_answers") or []:
                kinds.setdefault(empty["search"], [])
                if empty["kind"] not in kinds[empty["search"]]:
                    kinds[empty["search"]].append(empty["kind"])
            said = [f"{s['search']} {s['received'] if s['received'] is not None else '(count not given)'}"
                    + (f" ({', '.join(kinds[s['search']])})" if s["search"] in kinds else "")
                    for s in result.get("searches_run") or []]
            run = {s["search"] for s in result.get("searches_run") or []}
            said += [f"{search} ({', '.join(kind)})" for search, kind in kinds.items() if search not in run]
            searches = ", ".join(said)
            parts.append(f"0 received{since}, no error" + (f"; searches: {searches}" if searches else ""))
    if result.get("page_limit_reached"):
        parts.append("page limit reached")
    pages = result.get("job_pages") or {}
    if any(pages.values()):
        parts.append(f"job pages: {pages['opened']} opened, {pages['reused']} reused")
    return "; ".join(parts)


def _record_status(path: Path, source: str, status: str, jobs: int, seconds: float, note: str,
                   searches_not_fetched: list[dict] | None = None, received: int | None = None,
                   dropped: dict[str, int] | None = None) -> None:
    """Write one source's result (status, jobs kept, records received, dropped per reason, seconds, time, note,
    searches not fetched) into the run-status file, so afterwards every source that ran is on record — even
    with 0 jobs."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        data[source] = {"status": status, "jobs": jobs, "received": received, "dropped": dropped or {},
                        "seconds": round(seconds, 1),
                        "finished_at": datetime.now().isoformat(timespec="seconds"), "note": note,
                        "searches_not_fetched": searches_not_fetched or []}
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"  WARN: could not write the run-status file ({e})")


def _save_run_result(profile_name: str, run_started_at: str, source: str, status: str, jobs: int,
                     note: str) -> None:
    """One source's result of this run, in Turso (the site's last-run panel; _on_turso). A Turso that cannot be
    written gives a warning; the run goes on."""
    try:
        _on_turso(source, lambda conn: db.record_run_result(conn, profile_name, run_started_at, source, status,
                                                            jobs, note))
    except (Exception, SystemExit) as e:
        print(f"  WARN [{source}]: result not saved in Turso ({e})")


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
    add_profile_argument(parser, "Profile name from config/profiles.yaml; a run never guesses whose search it is")
    parser.add_argument("--refresh", action="store_true",
                        help="Bypass cache — force re-fetch all sources")
    parser.add_argument("--source", metavar="NAME",
                        help="Run only this one source")
    parser.add_argument("--sequential", action="store_true",
                        help="Run one source at a time (same as limits.sources_at_once: 1)")
    # Used by the run itself to start one source in its own process
    parser.add_argument("--worker", metavar="NAME", help=argparse.SUPPRESS)
    parser.add_argument("--result-file", help=argparse.SUPPRESS)
    parser.add_argument("--since", help=argparse.SUPPRESS)
    parser.add_argument("--keywords", help=argparse.SUPPRESS)
    parser.add_argument("--search", help=argparse.SUPPRESS)
    args = parser.parse_args()

    # Every line shows up at once even when the output goes to a file; a character the console
    # cannot show is replaced instead of stopping the run
    try:
        sys.stdout.reconfigure(line_buffering=True, errors="replace")
    except Exception:
        pass

    use_own_certificates()

    # Config + profile
    try:
        config = load_config()
    except FileNotFoundError as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    try:
        profile = get_profile(config, args.profile)
        if args.worker:
            search = json.loads(args.search) if args.search else None
            profile = apply_search(profile, search) if search else profile
        else:
            profile, search = _with_search(profile)
        check_settings(config)   # a setting every plugin reads, missing from config/settings.yaml, stops the run
        if args.worker:
            profile = without_unknown_cities(profile)[0]
        else:
            update_places(config["reuse_saved"]["places_days"], config["waits"]["website_seconds"])
            profile = _skip_unknown_cities(profile, search)
        profile_languages(profile)   # a profile with no languages stops the run
    except (ValueError, RuntimeError, SystemExit) as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    profile_name = profile["_name"]
    if not args.worker:
        print(f"Profile {profile_name}: {residence(profile)}")

    # Point cache at absolute path so plugins resolve it correctly wherever cwd is
    config["cache_dir"] = str(CACHE_DIR)

    data_dir = raw_jobs_dir(profile_name)          # this profile's own folder
    today = date.today().isoformat()
    out_path = data_dir / f"jobs_{today}.json"
    # Plugins reuse the description of a job already collected instead of loading its detail page
    # again. --refresh turns that off, like it does for the cache.
    # (a job's description is the same whoever searches, so every profile's master is read)
    config["known_jobs_files"] = [] if args.refresh else (
        [str(p) for p in sorted(RAW_JOBS_ROOT.glob("*/jobs_master.json"))] + [str(out_path)])

    if args.worker:
        run_worker(args.worker, config, profile, args.since, args.refresh, Path(args.result_file),
                   json.loads(args.keywords) if args.keywords else None)
        return

    print(f"Profile:   {profile_name}")
    print(f"Search:    {'saved in Turso' if search else 'config/profiles.yaml'}")
    print(f"Keywords:  {profile.get('keywords', [])}")
    print(f"Locations: {profile.get('locations', [])}")
    print()

    all_plugins = load_plugins()
    rotation = profile.get("test_rotation")
    rotation_listed = list(config.get("test_rotation_sources") or [])
    test_passes: dict[str, str] | None = None
    picked = None
    if rotation:
        try:
            test_passes = _test_passes()
        except SystemExit as e:
            if not args.source:
                print(f"ERROR: {e}")
                sys.exit(1)
            print(f"WARN: {e}; no test rotation count")
        if not args.source:
            picked = rotation_pick(rotation_listed, test_passes, int(rotation))
    try:
        all_plugins = select_plugins(all_plugins, profile, args.source, config.get("sources") or {}, picked)
    except ValueError as e:
        print(f"ERROR: {e}")
        sys.exit(1)
    if rotation and not args.source:
        print(f"Sources:   {len(all_plugins)} by test rotation "
              f"({', '.join(source_name(m, c) for m, c in all_plugins)})")
    elif profile.get("sources") and not args.source:
        print(f"Sources:   {len(all_plugins)} listed in the profile "
              f"({', '.join(source_name(m, c) for m, c in all_plugins)})")
    left_out: list[tuple[str, str]] = []
    if not (rotation or profile.get("sources") or args.source):
        all_plugins, left_out = split_by_fit(all_plugins, profile, config.get("sources") or {},
                                             [cc for _, cc in city_countries(profile)])
        print(f"Sources:   {len(all_plugins)} enabled in config/sources.yaml that fit the profile")
        left_out = [(name, f"does not fit the profile's "
                           f"{ {'language': 'languages', 'country': 'countries', 'sector': 'sectors'}[why]}")
                    for name, why in left_out]
        for name, why in left_out:
            print(f"  NOT RUN {name}: {why}")

    # Today's file is updated after every source, so a crash or a stop part-way through a run
    # keeps everything fetched so far. Check it is readable now, before hours of fetching.
    data_dir.mkdir(parents=True, exist_ok=True)
    status_path = CACHE_DIR / f"run_status_{today}_{profile_slug(profile_name)}.json"
    run_started_at = datetime.now(timezone.utc).isoformat()

    def record(source: str, status: str, jobs: int, seconds: float, note: str,
               searches: list[dict] | None = None, received: int | None = None,
               dropped: dict[str, int] | None = None) -> None:
        """One source's result: in the run-status file and in Turso."""
        _record_status(status_path, source, status, jobs, seconds, note, searches, received, dropped)
        _save_run_result(profile_name, run_started_at, source, status, jobs, note)

    for name, why in left_out:
        record(name, "NOT RUN", 0, 0.0, why)

    try:
        _read_today(out_path)
    except ValueError as e:
        print(f"ERROR: {e}")
        sys.exit(1)
    max_concurrent = 1 if args.sequential else max(1, int(config["limits"]["sources_at_once"]))

    sources_run = 0
    not_run: list[tuple[str, str]] = list(left_out)   # (source, why it did not run)
    sources_failed = 0
    not_fetched: list[tuple[str, dict]] = []   # (source, search not fetched)
    seen_hashes: set[str] = set()
    passed_now: set[str] = set()       # sources of the test rotation that passed in this run
    duplicates = 0
    fetched_new = 0
    final_count = len(_read_today(out_path))
    run_started = time.monotonic()
    total = len(all_plugins)
    work_dir = Path(tempfile.mkdtemp(prefix="scout_run_"))   # each source's result and log files

    tasks: list[SourceTask] = []
    adzuna_keywords: dict[str, str | None] = {}   # the keywords Adzuna searches in this run: day last searched
    apify_keywords: dict[str, list[str]] = {}      # source -> the keywords it searches through Apify in this run
    turns = {name for name, entry in (config.get("sources") or {}).items() if entry.get("requests_per_run")}
    for position, (mod, cls) in enumerate(all_plugins, start=1):
        name = source_name(mod, cls)
        needs_browser = getattr(mod, "NEEDS_BROWSER", False)
        if needs_browser and not _browser_available():
            why = "browser missing: Playwright cannot launch Chromium here"
            print(f"[{position}/{total}] NOT RUN {name}: {why} (pip install playwright && playwright install chromium)")
            not_run.append((name, why))
            record(name, "NOT RUN", 0, 0.0, why)
            continue
        try:
            since = _last_complete_date(profile_name, name)
        except LastDateUnknown as e:
            print(f"[{position}/{total}] ERR {name}: not run, last-run date not read from Turso ({e})")
            sources_failed += 1
            record(name, "ERR", 0, 0.0, f"last-run date not read from Turso: {e}")
            continue
        result_path = work_dir / f"{name}.json"
        cmd = [sys.executable, str(Path(__file__).resolve()), "--profile", profile_name,
               "--worker", name, "--result-file", str(result_path)]
        if args.refresh:
            cmd.append("--refresh")
        if search:
            cmd += ["--search", json.dumps(search)]
        if since:
            cmd += ["--since", since.isoformat()]
        if name == "adzuna":
            try:
                adzuna_keywords = _adzuna_plan(config, profile)
            except (Exception, SystemExit) as e:
                print(f"[{position}/{total}] ERR {name}: not run, keywords searched not read from Turso ({e})")
                sources_failed += 1
                record(name, "ERR", 0, 0.0, f"keywords searched not read from Turso: {e}")
                continue
            if not adzuna_keywords:
                why = no_keyword_reason(profile, config)
                print(f"[{position}/{total}] NOT RUN {name}: {why} (adzuna_daily_calls, adzuna.daily_calls)")
                not_run.append((name, why))
                record(name, "NOT RUN", 0, 0.0, why)
                continue
            print(f"[{position}/{total}] {name} searches today: {', '.join(adzuna_keywords)}")
            cmd += ["--keywords", json.dumps(adzuna_keywords)]
        if _uses_apify(config, profile, cls):
            try:
                apify_keywords[name] = _apify_plan(config, profile, name, cls)
            except (Exception, SystemExit) as e:
                print(f"[{position}/{total}] ERR {name}: not run, keywords searched or Apify spend not read from Turso ({e})")
                sources_failed += 1
                record(name, "ERR", 0, 0.0, f"keywords searched or Apify spend not read from Turso: {e}")
                continue
            if not apify_keywords[name]:
                why = "no Apify budget left today for this profile"
                print(f"[{position}/{total}] NOT RUN {name}: {why} (its apify.shares of apify_daily_usd)")
                not_run.append((name, why))
                record(name, "NOT RUN", 0, 0.0, why)
                continue
            print(f"[{position}/{total}] {name} searches today: {', '.join(apify_keywords[name])}")
            cmd += ["--keywords", json.dumps(apify_keywords[name])]
        if name in turns:
            try:
                plan = _turns_plan(profile, name, cls)
            except (Exception, SystemExit) as e:
                print(f"[{position}/{total}] ERR {name}: not run, searches done not read from Turso ({e})")
                sources_failed += 1
                record(name, "ERR", 0, 0.0, f"searches done not read from Turso: {e}")
                continue
            cmd += ["--keywords", json.dumps(plan)]
        tasks.append(SourceTask(name, position, cmd, result_path,
                                work_dir / f"{name}.log", needs_browser,
                                SAME_SITE.get(name)))

    if max_concurrent > 1 and len(tasks) > 1:
        print(f"Running {max_concurrent} sources at a time (one browser source at a time); "
              f"each source's lines are printed when it finishes.")
        print()

    def on_start(task: SourceTask) -> None:
        print(f"[{task.position}/{total}] START {task.name}  ({task.started_at})")

    def on_finish(task: SourceTask, seconds: float) -> None:
        nonlocal sources_run, sources_failed, duplicates, fetched_new, final_count
        print(f"[{task.position}/{total}] {task.name}  (started {task.started_at}, {seconds:.0f}s)")
        try:
            log = task.log_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            log = ""
        for line in log.splitlines():
            print(line)

        outcome = source_outcome(task.result_path, task.proc.returncode)
        status, jobs, note = outcome["status"], outcome["jobs"], outcome["note"]
        if status == "NOT RUN":   # its log above already says why (base.py not_run)
            not_run.append((task.name, note))
            record(task.name, status, 0, seconds, note)
            return
        searches = outcome["searches_not_fetched"]
        not_fetched.extend((task.name, s) for s in searches)
        if outcome["error"]:
            print(f"  ERR {task.name}: {outcome['error']}  ({seconds:.0f}s)")
            sources_failed += 1
        else:
            sources_run += 1
        _store_outcome(profile_name, task.name, outcome)   # an ERR source may have spent money too
        _record_searches(profile, task.name, outcome)
        if status == "ERR":
            record(task.name, status, 0, seconds, note, searches, outcome["received"], outcome["dropped"])
            return

        count = len(jobs)
        suffix = f" — {note}" if note else ""
        if status == "PARTIAL":
            print(f"  PARTIAL {task.name}: {count} jobs from the searches that ended, {len(searches)} "
                  f"not fetched (listed at the end), fetch not complete  ({seconds:.0f}s){suffix}")
        elif status == "EMPTY":
            print(f"  EMPTY {task.name}: the site sent 0 records  ({seconds:.0f}s){suffix}")
        else:
            print(f"  OK {task.name}: {count} jobs  ({seconds:.0f}s){suffix}")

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

        if _record_test_pass(config, profile, task.name, status, count):
            passed_now.add(task.name)

        # Counted even when 0 jobs are kept — the API calls still happened.
        if task.name == "adzuna" and not outcome["error"] and not outcome["adzuna_from_cache"]:
            _record_adzuna_quota(config, profile, list(adzuna_keywords), searched=not searches)
        if apify_keywords.get(task.name) and not outcome["error"] and not searches:
            _record_keywords_searched(profile, task.name, apify_keywords[task.name])

        # Save now, not at the end of the run: merged with what is already collected today, so
        # a single-source run or a source that returns nothing never wipes earlier jobs; a partial
        # fetch, or one of a source whose runs ask different searches, adds its jobs to the source's earlier ones.
        final_count, _ = write_today(out_path, new_jobs, config["waits"],
                                     replace=status != "PARTIAL" and task.name not in turns)
        record(task.name, status, count, seconds, note, searches, outcome["received"], outcome["dropped"])
        print(f"  saved: {final_count:,} jobs in today's file")

    try:
        run_parallel(tasks, max_concurrent, on_start, on_finish, config["waits"])
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

    print()
    print("-" * 45)
    print(f"Sources run:        {sources_run:>6}")
    print(f"Sources not run:    {len(not_run):>6}")
    for name, why in not_run:
        print(f"  {name}: {why}")
    print(f"Sources failed:     {sources_failed:>6}")
    print(f"Jobs fetched:       {fetched_new + duplicates:>6,}")
    print(f"Duplicates removed: {duplicates:>6,}")
    print(f"Jobs in today file: {final_count:>6,}  ->  {out_path}")
    print(f"Per-source results: {status_path}")
    print(f"Sources at a time:  {max_concurrent:>6}")
    print(f"Total time:         {(time.monotonic() - run_started) / 60:>6.1f} min")
    print("-" * 45)
    if test_passes is not None:
        print_test_rotation(rotation_listed, set(test_passes) | passed_now)
    print_searches_not_fetched(not_fetched)


if __name__ == "__main__":
    main()
