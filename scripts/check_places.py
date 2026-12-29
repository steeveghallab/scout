"""
scripts/check_places.py — ask an AI (src/place_ai.py) in which town the work of each doubtful job of a profile is, and
save in job_checks (src/db.py) whether it is too far. For a profile with `check_places: true` (config/profiles.yaml), on
the Turso database the run uses (src/turso_db.py). No job is changed or deleted.

The jobs: at stage Saved, seen in the last `place_ai.seen_within_days` days (config/settings.yaml), doubtful
(doubtful_jobs of src/discovery/place_check.py), with no result or "To ask again"; newest first. Each answer is saved as
it comes: the result, the town that decides and its distance, every town of the ad, its words, the service, the date.
With no answer: "To ask again". A job whose towns are known is decided again with no question, with the profile's
cities and distance of today, as long as its ad still holds the words.

The questions of the day (UTC) are counted per service in api_quota_usage, added up over the test and prod databases (the
same accounts); when no service can be asked, or after `place_ai.minutes`, the jobs left wait for the next run.

--show-only: asks nothing and writes nothing; prints the jobs it would ask about and those whose result would change.

Usage:
    python scripts/check_places.py --profile colombiana
    python scripts/check_places.py --profile colombiana --show-only
"""

import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402
import turso_db  # noqa: E402
from certificates import use_own_certificates  # noqa: E402
from config import add_profile_argument, get_profile, load_config  # noqa: E402
from discovery.place_check import decide, doubtful_jobs, says, searched_profile  # noqa: E402
from place_ai import ask, why_none  # noqa: E402

_SUBJECT = "place"


def _on_turso(config: dict, send, target: str | None = None):
    """`send(conn)` on a new connection, committed, sent once more after a lost connection: a connection left idle while
    the AI answers can expire."""
    def once():
        conn = turso_db.connect(config, target)
        try:
            result = send(conn)
            conn.commit()
            return result
        finally:
            conn.close()
    return turso_db.send_retrying(once, "check_places")


def _decided(job: dict, profile: dict, towns: list, words: str) -> dict:
    result, town, km = decide(job, profile, [tuple(t) for t in towns], words)
    # Turso does not give back every decimal of a number: a rounded one is the same when read again
    return {"result": result, "town": town, "km": None if km is None else round(km, 1)}


def decided_again(jobs: list[dict], checks: dict[int, dict], profile: dict) -> dict[int, dict]:
    """The new result of each job whose known towns give another one today, by job id."""
    changed = {}
    for job in jobs:
        check = checks.get(job["id"]) or {}
        towns = json.loads(check.get("towns") or "[]")
        if towns and says(job, check["words"]):
            new = _decided(job, profile, towns, check["words"])
            if any(new[k] != check[k] for k in new):
                changed[job["id"]] = new
    return changed


def check_job(job: dict, profile: dict, config: dict, asked: dict[str, int], day: str) -> str:
    """Ask about one job, save the answer and the questions it took at once, and return the result."""
    before = dict(asked)
    answer = ask(job, config, asked)
    now = datetime.now(timezone.utc).isoformat()
    found = {"result": db.TO_ASK_AGAIN, "checked_at": now}
    if answer.found:
        towns, words = answer.found[_SUBJECT]
        found = {**_decided(job, profile, towns, words), "towns": json.dumps(towns, ensure_ascii=False), "words": words,
                 "service": answer.service, "checked_at": now}
    most = {s["name"]: s["daily_questions"] for s in config["place_ai"]["services"]}

    def write(conn):
        db.save_result(conn, job["id"], _SUBJECT, found)
        for service, count in asked.items():
            if count > before.get(service, 0):
                db.record_api_call(conn, service, "daily", day, count - before.get(service, 0), most[service])

    _on_turso(config, lambda conn: db.write_once(conn, f"check_places {job['id']} {now}", write))
    return found["result"]


def _line(job: dict) -> str:
    return f"  {job['id']} {job['title']} | {job['company_name']} | {job['location']}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask an AI which doubtful jobs of a profile are too far.")
    add_profile_argument(parser, "Profile whose jobs are checked")
    parser.add_argument("--show-only", action="store_true",
                        help="Ask nothing, write nothing: print the jobs it would ask about")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)   # a run cut off keeps its lines
    config = load_config()
    profile = get_profile(config, args.profile)
    print(f"Profile: {args.profile}   Turso database: {turso_db.database(config)}")
    if not profile.get("check_places"):
        print("Its places are not checked: check_places is not true in config/profiles.yaml")
        return
    use_own_certificates()
    now = datetime.now(timezone.utc)
    seen_since = (now - timedelta(days=config["place_ai"]["seen_within_days"])).isoformat()

    def read(conn):
        jobs = db.jobs_to_check(conn, args.profile, seen_since, "Saved")
        return (searched_profile(conn, profile), jobs, doubtful_jobs(conn, profile, jobs),
                db.get_checks(conn, args.profile, _SUBJECT))

    searched, jobs, reasons, checks = _on_turso(config, read)
    doubtful = {i: r for i, r in reasons.items() if _SUBJECT in r}
    again = decided_again(jobs, checks, searched)
    to_ask = [job for job in reversed(jobs) if job["id"] in doubtful
              and (checks.get(job["id"]) or {}).get("result") in (None, db.TO_ASK_AGAIN)]
    print(f"Doubtful jobs: {len(doubtful):,} of {len(jobs):,}   to ask: {len(to_ask):,}   "
          f"decided again with no question: {len(again):,}")
    if args.show_only:
        for job in to_ask:
            print(f"{_line(job)}\n    {', '.join(doubtful[job['id']][_SUBJECT])}")
        for job in jobs:
            if job["id"] in again:
                print(f"{_line(job)}\n    {checks[job['id']]['result']} -> {again[job['id']]['result']}")
        return

    def prepare(conn):
        db.save_checks(conn, doubtful, config["turso"]["jobs_per_request"])
        for job_id, new in again.items():
            db.save_result(conn, job_id, _SUBJECT, new)

    _on_turso(config, prepare)
    if not to_ask:
        return
    day = now.date().isoformat()
    services = [s["name"] for s in config["place_ai"]["services"]]
    asked = dict.fromkeys(services, 0)
    for target in turso_db.DATABASES:
        for name, used in _on_turso(config, lambda conn: {s: db.get_calls_used(conn, s, "daily", day) for s in services},
                                    target).items():
            asked[name] += used
    results = Counter({result: 0 for result in ("Too far", "Fine", "Unsure", db.TO_ASK_AGAIN)})
    minutes = config["place_ai"]["minutes"]
    end = time.monotonic() + minutes * 60
    for job in to_ask:
        none = why_none(config, asked)
        if none or time.monotonic() >= end:
            left = len(to_ask) - results.total()
            why = f"No AI can be asked now ({none})" if none else f"Stopped after {minutes} minutes"
            print(f"{why}: {left:,} job{'s' if left > 1 else ''} left for the next run")
            break
        results[check_job(job, searched, config, asked, day)] += 1
    print(f"Asked: {results.total():,}   " + "   ".join(f"{result}: {count:,}" for result, count in results.items()))
    for service in config["place_ai"]["services"]:
        most = service["daily_questions"]
        print(f"  {service['name']}: {asked[service['name']]:,} of {'no maximum' if most is None else f'{most:,}'} "
              "questions today")


if __name__ == "__main__":
    main()
