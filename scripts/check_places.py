"""
scripts/check_places.py — ask an AI (src/ai/place_ai.py) the work mode of each job of a profile whose label is doubtful, then in
which town the work of each on-site or hybrid job whose place is doubtful is, then whether each job whose title is doubtful
matches the profile's search, and save in job_checks (src/storage/db.py) the work mode, whether the job is too far and whether it is
outside the search. For a profile with `check_places: true` (config/profiles.yaml), on
the Turso database the run uses (src/storage/turso_db.py). No job is changed or deleted.

The jobs: at stage Saved, seen in the last `place_ai.seen_within_days` days (config/settings.yaml), doubtful
(doubtful_jobs of src/offer/place_check.py), with no result or "To ask again"; newest first. Each answer is saved as
it comes: the result, the town that decides and its distance, every town of the ad, its words, the service, the date.
With no answer: "To ask again". The work mode found decides whether the place is checked: a remote job has no result on its
place; a job kept as remote, found on-site or hybrid and placed far is too far with no question. A job whose towns are known is decided again with no question, with the profile's
cities and distance of today, as long as its ad still holds the words.
The search is asked last, with the profile's keywords, saved beside the result: when they change, the job is asked again and
keeps its result until the new answer; a job whose title holds a word of the new ones loses its row.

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

from storage import db  # noqa: E402
from storage import turso_db  # noqa: E402
from certificates import use_own_certificates  # noqa: E402
from config import add_profile_argument, get_profile, load_config  # noqa: E402
from offer.place_check import (FINE, MODE, NOT_SAID, OUTSIDE, PLACE, PLACED_FAR, SEARCH, SHOWN_MODES, TOO_FAR,  # noqa: E402
                               UNSURE, decide, decide_mode, decide_search, doubtful_jobs, placed_towns, reasons_of,
                               says, searched_profile, without_hybrid_mark)
from ai.place_ai import ask, why_none  # noqa: E402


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


def _placed(job: dict, profile: dict, towns: list, words: str) -> dict:
    return {**_decided(job, profile, towns, words), "towns": json.dumps(towns, ensure_ascii=False), "words": words}


def _keywords(profile: dict) -> str:
    """The profile's keywords as saved beside a result on SEARCH: the same whatever their order, case and spaces."""
    return json.dumps(sorted({" ".join(k.lower().split()) for k in profile.get("keywords") or []}), ensure_ascii=False)


def _found(job: dict, profile: dict, subject: str, said, words: str) -> dict:
    """What to save of the AI's answer on the subject."""
    if subject == PLACE:
        return _placed(job, profile, said, words)
    if subject == MODE:
        return {"result": decide_mode(job, said, words), "words": words}
    return {"result": decide_search(job, said, words), "words": words, "keywords": _keywords(profile)}


def check_job(job: dict, profile: dict, config: dict, asked: dict[str, int], day: str, subject: str,
              keep: bool = False) -> str:
    """Ask about one job on one subject, save the answer and the questions it took at once, and return the result. `keep`:
    with no answer, the result already saved stays."""
    before = dict(asked)
    if subject == MODE:
        job = without_hybrid_mark(job)
    elif subject == SEARCH:
        job = {**job, "searches": profile["keywords"]}
    answer = ask(job, config, asked, subject)
    now = datetime.now(timezone.utc).isoformat()
    found = {"result": db.TO_ASK_AGAIN, "checked_at": now}
    if answer.found:
        said, words = answer.found[subject]
        found = {**_found(job, profile, subject, said, words), "service": answer.service, "checked_at": now}
    most = {s["name"]: s["daily_questions"] for s in config["place_ai"]["services"]}

    def write(conn):
        if answer.found or not keep:
            db.save_result(conn, job["id"], subject, found)
        for service, count in asked.items():
            if count > before.get(service, 0):
                db.record_api_call(conn, service, "daily", day, count - before.get(service, 0), most[service])

    _on_turso(config, lambda conn: db.write_once(conn, f"check_places {job['id']} {subject} {now}", write))
    return found["result"]


def _line(job: dict) -> str:
    return f"  {job['id']} {job['title']} | {job['company_name']} | {job['location']}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask an AI the work mode of a profile's doubtful jobs, and which are too far or "
                                                 "outside its search.")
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
    general_words = config["search_check"]["general_words"]
    now = datetime.now(timezone.utc)
    seen_since = (now - timedelta(days=config["place_ai"]["seen_within_days"])).isoformat()

    def read(conn):
        jobs = db.jobs_to_check(conn, args.profile, seen_since, "Saved")
        checks = {subject: db.get_checks(conn, args.profile, subject) for subject in (MODE, PLACE, SEARCH)}
        searched = searched_profile(profile, db.get_profile_search(conn, args.profile))
        return searched, jobs, doubtful_jobs(searched, jobs, checks[MODE], general_words), checks

    searched, jobs, reasons, checks = _on_turso(config, read)
    doubtful = {i: r for i, r in reasons.items() if r}
    again = decided_again(jobs, checks[PLACE], searched)
    keywords = _keywords(searched)
    now_inside = [i for i, r in reasons.items() if SEARCH not in r and i in checks[SEARCH]]

    def unanswered(job: dict, subject: str, job_reasons: dict) -> bool:
        check = checks[subject].get(job["id"]) or {}
        return subject in job_reasons and (check.get("result") in (None, db.TO_ASK_AGAIN)
                                           or subject == SEARCH and check["keywords"] != keywords)

    to_ask = [job for job in reversed(jobs) if any(unanswered(job, s, reasons[job["id"]]) for s in checks)]
    print(f"Doubtful jobs: {len(doubtful):,} of {len(jobs):,}   to ask: {len(to_ask):,}   "
          f"decided again with no question: {len(again):,}")
    if args.show_only:
        for job in to_ask:
            print(_line(job))
            for subject, why in doubtful[job["id"]].items():
                print(f"    {subject}: {', '.join(why)}")
        for job in jobs:
            if job["id"] in again:
                print(f"{_line(job)}\n    {checks[PLACE][job['id']]['result']} -> {again[job['id']]['result']}")
        return

    def prepare(conn):
        db.save_checks(conn, doubtful, config["turso"]["jobs_per_request"])
        db.delete_checks(conn, now_inside, SEARCH, config["turso"]["jobs_per_request"])
        for job_id, new in again.items():
            db.save_result(conn, job_id, PLACE, new)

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
    results = {MODE: Counter(dict.fromkeys((*SHOWN_MODES, NOT_SAID, UNSURE, db.TO_ASK_AGAIN), 0)),
               PLACE: Counter(dict.fromkeys((TOO_FAR, FINE, UNSURE, db.TO_ASK_AGAIN), 0)),
               SEARCH: Counter(dict.fromkeys((OUTSIDE, FINE, UNSURE, db.TO_ASK_AGAIN), 0))}
    minutes = config["place_ai"]["minutes"]
    end = time.monotonic() + minutes * 60
    left, whys = set(), []

    def can_ask(subject: str) -> bool:
        none = why_none(config, asked, subject)
        why = (f"No AI can be asked now about the {subject} ({none})" if none
               else f"Stopped after {minutes} minutes" if time.monotonic() >= end else None)
        if why and why not in whys:
            whys.append(why)
        return why is None

    def one(job: dict) -> bool:
        """Checks one job's work mode and place; False when a question waits for the next run."""
        done, mode, job_reasons = True, (checks[MODE].get(job["id"]) or {}).get("result"), reasons[job["id"]]
        if unanswered(job, MODE, job_reasons):
            done = can_ask(MODE)
            if done:
                mode = check_job(job, searched, config, asked, day, MODE)
                results[MODE][mode] += 1
                now_doubtful = reasons_of(job, searched, mode, general_words)
                if now_doubtful != job_reasons:
                    job_reasons = now_doubtful
                    _on_turso(config, lambda conn: db.save_checks(conn, {job["id"]: job_reasons}, 1))
        if not unanswered(job, PLACE, job_reasons):
            return done
        if job_reasons[PLACE] == [PLACED_FAR]:
            found = {**_placed(job, searched, placed_towns(job["location"]), job["location"]),
                     "checked_at": datetime.now(timezone.utc).isoformat()}
            _on_turso(config, lambda conn: db.save_result(conn, job["id"], PLACE, found))
            results[PLACE][found["result"]] += 1
            return done
        if not can_ask(PLACE):
            return False
        results[PLACE][check_job(job, searched, config, asked, day, PLACE)] += 1
        return done

    for job in to_ask:
        if not one(job):
            left.add(job["id"])
    for job in to_ask:
        if unanswered(job, SEARCH, reasons[job["id"]]):
            if can_ask(SEARCH):
                keep = (checks[SEARCH].get(job["id"]) or {}).get("result") is not None
                results[SEARCH][check_job(job, searched, config, asked, day, SEARCH, keep)] += 1
            else:
                left.add(job["id"])
    if left:
        print(f"{'; '.join(whys)}: {len(left):,} job{'s' if len(left) > 1 else ''} left for the next run")
    for subject, name in ((MODE, "Work modes"), (PLACE, "Places"), (SEARCH, "Search")):
        print(f"{name}: {results[subject].total():,}   "
              + "   ".join(f"{result}: {count:,}" for result, count in results[subject].items()))
    for service in config["place_ai"]["services"]:
        most = service["daily_questions"]
        print(f"  {service['name']}: {asked[service['name']]:,} of {'no maximum' if most is None else f'{most:,}'} "
              "questions today")


if __name__ == "__main__":
    main()
