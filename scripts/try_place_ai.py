"""
scripts/try_place_ai.py — how often the AI (src/ai/place_ai.py) finds the town an ad's work is in, on doubtful on-site and
hybrid jobs of a profile saved in the prod Turso database, which it only reads.

Without --unchecked: each service of `place_ai.services` (config/settings.yaml), or only --service, is asked about the same
200 ads of <folder>/s83_hand_checked.json, read by hand: the far ones and doubtful good ones. It prints its counts, whether
it passes (the right town for 8 far ads out of 10, at most 1 good ad out of 100 judged too far), then each wrong answer.
--work-mode: the same about the work mode, on the ads of <folder>/s84_hand_checked.json (id, the right answers); it passes with
at most 1 ad out of 100 given a wrong work mode. An ad whose label stays though it says a work mode is counted as missed.
--search: the same about the profile's search, on the ads of <folder>/s85_hand_checked.json (id, outside: true or false); it
passes with 8 ads outside the search out of 10 found, and at most 1 good ad out of 100 judged outside.
--unchecked: the first service, or --service, is asked about the doubtful jobs the file does not hold; each answer is
printed, to be read by hand.

Each answer is saved in <folder>/place_ai_answers.json (--work-mode: work_mode_ai_answers.json, --search:
search_ai_answers.json) and only the missing ones are asked. A service stops when its
free daily amount is used up: run it again the next day. After a change of the question, delete the answers.

Usage:
    python scripts/try_place_ai.py --profile colombiana
    python scripts/try_place_ai.py --profile colombiana --service groq
    python scripts/try_place_ai.py --profile colombiana --work-mode
    python scripts/try_place_ai.py --profile colombiana --search
    python scripts/try_place_ai.py --profile colombiana --unchecked
    python scripts/try_place_ai.py --profile colombiana --folder C:/scout/data/analysis
"""

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from storage import db  # noqa: E402
from storage import turso_db  # noqa: E402
from certificates import use_own_certificates  # noqa: E402
from config import add_profile_argument, get_profile, load_config  # noqa: E402
from offer.place_check import (FINE, MODE, NOT_SAID, OUTSIDE, PLACE, SEARCH, TOO_FAR, UNSURE, Decision, decide,  # noqa: E402
                               decide_mode, decide_search, doubtful_jobs, searched_profile, without_hybrid_mark)
from offer.places import same_place  # noqa: E402
from ai.place_ai import ask  # noqa: E402

_ADS = 200
# The groups of the hand-checked file whose far ads are asked: on-site and hybrid, the far town not named only in passing.
_FAR_GROUPS = ("1", "2", "3")
# The good ads are taken in this order: no town, a far town named by the ad, in passing, then only a region.
_GOOD_GROUPS = ("1", "3", "5", "2")
_RIGHT_TOWNS, _GOOD_HIDDEN = 0.8, 0.01     # the pass mark; _GOOD_HIDDEN is the search's too
_OUTSIDE_FOUND = 0.8                       # the pass mark of the search
_WRONG_MODES = 0.01                        # the pass mark of the work mode
# Subject -> the name of what the AI says in a saved answer
_SAID = {PLACE: "towns", MODE: "mode", SEARCH: "match"}


def read_answers(file: Path) -> dict[str, dict[str, dict]]:
    """The saved answers, by model then job id: {_SAID (None when it could not be read), "words", "units", "seconds"}."""
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def ask_missing(ads: list[dict], service: dict, config: dict, file: Path, subject: str = PLACE) -> bool:
    """Ask one service about each ad with no saved answer, and save each answer as it comes, under its model. True when
    none is missing at the end; False when its free amount is used up or a question got no answer."""
    model, most = service["model"], service["daily_questions"]
    config = {**config, "place_ai": {**config["place_ai"], "services": [{**service, "subjects": [subject]}]}}
    answers = read_answers(file)
    counts: dict[str, int] = {}

    def used_up() -> bool:
        return most is not None and counts.get(service["name"], 0) >= most

    def one(job: dict):
        if used_up():
            return None
        start = time.monotonic()
        answer = ask(job, config, counts, subject)
        return answer, time.monotonic() - start

    missing = [job for job in ads if str(job["id"]) not in answers.get(model, {})]
    left = len(missing)
    with ThreadPoolExecutor(service["questions_at_once"]) as pool:
        asked = {pool.submit(one, job): job for job in missing}
        for done in as_completed(asked):
            if done.result() is None:
                continue
            answer, seconds = done.result()
            if answer.units is None:
                continue
            said, words = answer.found[subject] if answer.found else (None, "")
            answers.setdefault(model, {})[str(asked[done]["id"])] = {
                _SAID[subject]: said, "words": words, "units": answer.units, "seconds": round(seconds, 1)}
            file.write_text(json.dumps(answers, ensure_ascii=False, indent=1), encoding="utf-8")
            left -= 1
    print(f"{service['name']}: asked {len(missing):,}   still missing: {left:,}"
          f"{'   its free daily amount is used up: run again tomorrow' if used_up() else ''}")
    return not left


def _decision(job: dict, answer: dict, profile: dict) -> Decision:
    return decide(job, profile, [tuple(t) for t in answer["towns"] or []], answer["words"])


def _names(answer: dict, town: str) -> bool:
    """True when the answer holds this town, or one at the same place."""
    return any(name.casefold() == town.casefold() or same_place(f"{name}, {country}", f"{town}, {country}")
               for name, country in answer["towns"] or [])


def _given(ads: list[dict], answers: dict[str, dict]) -> list[tuple[dict, dict]]:
    """Each ad answered, with its answer."""
    return [(job, answers[str(job["id"])]) for job in ads if str(job["id"]) in answers]


def _per_ad(given: list[tuple[dict, dict]]) -> dict:
    """The seconds and units an ad took on average."""
    return {f"{name} per ad": round(sum(a[name] for _, a in given) / len(given), 1) if given else 0
            for name in ("seconds", "units")}


def score(ads: list[dict], answers: dict[str, dict], profile: dict) -> tuple[dict, list[tuple[dict, dict]]]:
    """One model's counts on the ads it answered, and its wrong answers (ad, answer): a far ad without its town or
    judged Fine, a good ad judged too far."""
    counts = dict.fromkeys(("far ads", "right town", "far ads judged too far", "good ads", "good ads judged too far",
                            "unsure", "wrong town", "unreadable"), 0)
    wrong = []
    given = _given(ads, answers)
    for job, answer in given:
        result = _decision(job, answer, profile).result
        too_far = result == TOO_FAR
        counts["unreadable"] += answer["towns"] is None
        counts["unsure"] += answer["towns"] is not None and result == UNSURE
        if job["far_town"]:
            right = _names(answer, job["far_town"]) and result != FINE
            counts["far ads"] += 1
            counts["right town"] += right
            counts["wrong town"] += bool(answer["towns"]) and not right
            counts["far ads judged too far"] += too_far
        else:
            right = not too_far
            counts["good ads"] += 1
            counts["good ads judged too far"] += too_far
        if not right:
            wrong.append((job, answer))
    return {**counts, **_per_ad(given)}, wrong


def score_modes(ads: list[dict], answers: dict[str, dict]) -> tuple[dict, list[tuple[dict, dict, str]]]:
    """One model's counts on the ads it answered, each with its right `modes`, and its answers not right (ad, answer,
    result): a wrong work mode, or none given to an ad that says one."""
    counts = dict.fromkeys(("ads", "right", "wrong work mode", "missed", "unreadable"), 0)
    not_right = []
    given = _given(ads, answers)
    for job, answer in given:
        result = UNSURE if answer["mode"] is None else decide_mode(job, answer["mode"], answer["words"])
        kept = result in (UNSURE, NOT_SAID)
        right = result in job["modes"] or kept and NOT_SAID in job["modes"]
        counts["ads"] += 1
        counts["unreadable"] += answer["mode"] is None
        counts["right" if right else "missed" if kept else "wrong work mode"] += 1
        if not right:
            not_right.append((job, answer, result))
    return {**counts, **_per_ad(given)}, not_right


def score_search(ads: list[dict], answers: dict[str, dict]) -> tuple[dict, list[tuple[dict, dict, str]]]:
    """One model's counts on the ads it answered, each with `outside` (True or False), and its wrong answers (ad, answer,
    result): an ad outside the search not found, a good one judged outside."""
    counts = dict.fromkeys(("outside", "outside found", "good", "good judged outside", "unsure", "unreadable"), 0)
    wrong = []
    given = _given(ads, answers)
    for job, answer in given:
        result = UNSURE if answer["match"] is None else decide_search(job, answer["match"], answer["words"])
        found = result == OUTSIDE
        counts["outside" if job["outside"] else "good"] += 1
        counts["outside found" if job["outside"] else "good judged outside"] += found
        counts["unreadable"] += answer["match"] is None
        counts["unsure"] += answer["match"] is not None and result == UNSURE
        if found != job["outside"]:
            wrong.append((job, answer, result))
    return {**counts, **_per_ad(given)}, wrong


def search_passes(counts: dict) -> bool:
    return (counts["outside found"] >= _OUTSIDE_FOUND * counts["outside"]
            and counts["good judged outside"] <= _GOOD_HIDDEN * counts["good"])


def modes_pass(counts: dict) -> bool:
    return counts["wrong work mode"] <= _WRONG_MODES * counts["ads"]


def passes(counts: dict) -> bool:
    return (counts["right town"] >= _RIGHT_TOWNS * counts["far ads"]
            and counts["good ads judged too far"] <= _GOOD_HIDDEN * counts["good ads"])


def checked_ads(checked: list[dict], jobs: dict[int, dict], doubtful: set[int]) -> list[dict]:
    """The _ADS ads asked: every far one of _FAR_GROUPS, then doubtful good ones in the order of _GOOD_GROUPS."""
    known = [c for c in checked if c["id"] in jobs]
    far = [c for c in known if c["really_far"] and c["group"][0] in _FAR_GROUPS]
    good = [c for group in _GOOD_GROUPS for c in known
            if c["group"][0] == group and not c["really_far"] and c["id"] in doubtful]
    return [{**jobs[c["id"]], "far_town": c["town"] if c["really_far"] else None}
            for c in (far + good)[:_ADS]]


def print_counts(model: str, passed: bool, counts: dict) -> None:
    print(f"\n{model}: {'passes' if passed else 'does not pass'}")
    for name, value in counts.items():
        print(f"  {name:<26} {value}")


def print_not_right(job: dict, answer: dict, subject: str, result: str, right: str) -> None:
    print(f"  {job['id']} {job['title']} | {job['company_name']} | {job['location']}")
    print(f"    right: {right}   answer: {answer[_SAID[subject]]} -> {result}")
    print(f"    words: {answer['words']}")


def print_answer(job: dict, answer: dict, profile: dict) -> None:
    result, town, km = _decision(job, answer, profile)
    towns = "cannot be read" if answer["towns"] is None else ", ".join(t[0] for t in answer["towns"]) or "no town"
    print(f"  {job['id']} {job['title']} | {job['company_name']} | {job['location']}")
    right = (job["far_town"] or "near") if "far_town" in job else "not checked"
    print(f"    right: {right}"
          f"   answer: {towns} -> {result}{f', {town}' if town else ''}{f', {km:.0f} km' if km is not None else ''}")
    print(f"    words: {answer['words']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Try the AI that reads an ad's town on saved jobs.")
    add_profile_argument(parser, "Profile whose saved jobs are asked about")
    parser.add_argument("--service", help="Only this service of place_ai.services")
    parser.add_argument("--work-mode", action="store_true", help="Try the question about the work mode")
    parser.add_argument("--search", action="store_true", help="Try the question about the profile's search")
    parser.add_argument("--unchecked", action="store_true",
                        help="Ask the first service, or --service, about the jobs whose place is doubtful and no one has checked")
    parser.add_argument("--folder", type=Path, default=Path(__file__).parent.parent / "data/analysis",
                        help="Folder of s83_hand_checked.json and of the answers (default data/analysis)")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    use_own_certificates()
    config = load_config()
    services = [s for s in config["place_ai"]["services"] if args.service in (None, s["name"])]
    if not services:
        parser.error(f"--service {args.service} is not in place_ai.services of config/settings.yaml")
    if args.work_mode:
        conn = turso_db.connect(config, target="prod")
        try:
            jobs = {job["id"]: job for job in db.jobs_to_check(conn, args.profile)}
        finally:
            conn.close()
        checked = json.loads((args.folder / "s84_hand_checked.json").read_text(encoding="utf-8"))
        ads = [{**without_hybrid_mark(jobs[c["id"]]), "modes": c["modes"]} for c in checked if c["id"] in jobs]
        file = args.folder / "work_mode_ai_answers.json"
        for service in services:
            ask_missing(ads, service, config, file, MODE)
            counts, not_right = score_modes(ads, read_answers(file).get(service["model"], {}))
            print_counts(service["model"], modes_pass(counts), counts)
            for job, answer, result in not_right:
                print_not_right(job, answer, MODE, result, " or ".join(job["modes"]))
        return
    if args.search:
        conn = turso_db.connect(config, target="prod")
        try:
            searches = searched_profile(get_profile(config, args.profile),
                                        db.get_profile_search(conn, args.profile))["keywords"]
            jobs = {job["id"]: job for job in db.jobs_to_check(conn, args.profile)}
        finally:
            conn.close()
        checked = json.loads((args.folder / "s85_hand_checked.json").read_text(encoding="utf-8"))
        ads = [{**jobs[c["id"]], "outside": c["outside"], "searches": searches} for c in checked if c["id"] in jobs]
        file = args.folder / "search_ai_answers.json"
        for service in services:
            ask_missing(ads, service, config, file, SEARCH)
            counts, wrong = score_search(ads, read_answers(file).get(service["model"], {}))
            print_counts(service["model"], search_passes(counts), counts)
            for job, answer, result in wrong:
                print_not_right(job, answer, SEARCH, result, OUTSIDE if job["outside"] else FINE)
        return
    checked = json.loads((args.folder / "s83_hand_checked.json").read_text(encoding="utf-8"))
    file = args.folder / "place_ai_answers.json"
    conn = turso_db.connect(config, target="prod")
    try:
        profile = searched_profile(get_profile(config, args.profile), db.get_profile_search(conn, args.profile))
        jobs = {job["id"]: job for job in db.jobs_to_check(conn, args.profile)}
        doubtful = {i for i, reasons in doubtful_jobs(profile, list(jobs.values()), db.get_checks(conn, args.profile, MODE),
                                                      config["search_check"]["general_words"]).items() if PLACE in reasons}
    finally:
        conn.close()

    if args.unchecked:
        model = services[0]["model"]
        ads = [jobs[i] for i in sorted(doubtful - {c["id"] for c in checked})]
        ask_missing(ads, services[0], config, file)
        answers = read_answers(file).get(model, {})
        print(f"{model}: {len(ads):,} jobs whose place is doubtful and no one has checked")
        for job in ads:
            if str(job["id"]) in answers:
                print_answer(job, answers[str(job["id"])], profile)
        return

    ads = checked_ads(checked, jobs, doubtful)
    for service in services:
        model = service["model"]
        ask_missing(ads, service, config, file)
        counts, wrong = score(ads, read_answers(file).get(model, {}), profile)
        print_counts(model, passes(counts), counts)
        for job, answer in wrong:
            print_answer(job, answer, profile)


if __name__ == "__main__":
    main()
