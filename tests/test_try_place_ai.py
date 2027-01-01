import importlib.util
from pathlib import Path

from conftest import with_settings
from ai.place_ai import Answer, Found

_SPEC = importlib.util.spec_from_file_location("try_place_ai", Path(__file__).parent.parent / "scripts/try_place_ai.py")
try_place_ai = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(try_place_ai)

PROFILE = {"locations": ["Barcelona, Spain"], "nearby_km": 30}
MODELS = ["model-a", "model-b"]
SERVICES = [{"name": m, "model": m, "questions_at_once": 1, "daily_questions": None} for m in MODELS]
CONFIG = with_settings({"place_ai": {"services": SERVICES}})


def ad(number, town, far_town=None):
    return {"id": number, "title": "Recepcionista", "location": "Barcelona", "description": f"Trabajarás en {town}.",
            "far_town": far_town}


ADS = [ad(1, "Girona", "Girona"), ad(2, "Madrid", "Madrid"), ad(3, "Vic", "Vic"), ad(4, "Mos", "Mos"),
       ad(5, "Sabadell"), ad(6, "Madrid o Barcelona"), ad(7, "Barcelona")]
SAID = {1: ["Girona"], 2: ["Barcelona"], 3: ["Madrid"], 4: None, 5: ["Sabadell"], 6: ["Madrid"], 7: []}


def service(asked, used_up_at=None):
    """A pretend place_ai.ask that gives SAID, writes each question in `asked`, and is used up from question `used_up_at`."""
    def ask(job, config, counts, subject):
        one, = config["place_ai"]["services"]
        if used_up_at is not None and len(asked) >= used_up_at:
            return Answer(None)
        asked.append((one["name"], job["id"]))
        towns = SAID[job["id"]]
        words = job["description"].removeprefix("Trabajarás en ").rstrip(".")
        found = None if towns is None else {"place": Found([(t, "Spain") for t in towns], words)}
        return Answer(found, one["name"], 10.0)
    return ask


def ask_all(file):
    return all([try_place_ai.ask_missing(ADS, one, CONFIG, file) for one in SERVICES])


def test_the_trial_counts_right_and_wrong_answers(monkeypatch, tmp_path):
    """S83.4: each model's counts; a stop at the free amount keeps the answers; a second run asks only the missing ads."""
    file, asked = tmp_path / "answers.json", []
    monkeypatch.setattr(try_place_ai, "ask", service(asked, used_up_at=9))
    assert ask_all(file) is False
    assert len(asked) == 9

    monkeypatch.setattr(try_place_ai, "ask", service(asked))
    assert ask_all(file) is True
    assert sorted(asked) == [(m, a["id"]) for m in MODELS for a in ADS]     # each asked once

    answers = try_place_ai.read_answers(file)["model-a"]
    counts, wrong = try_place_ai.score(ADS, answers, PROFILE)
    assert {k: v for k, v in counts.items() if k != "seconds per ad"} == {
        "far ads": 4, "right town": 1, "far ads judged too far": 2, "good ads": 3, "good ads judged too far": 1,
        "unsure": 1, "wrong town": 2, "unreadable": 1, "units per ad": 10.0}
    assert [a["id"] for a, _ in wrong] == [2, 3, 4, 6]
    assert not try_place_ai.passes(counts)
    assert try_place_ai.passes({**counts, "far ads": 10, "right town": 8, "good ads": 100, "good ads judged too far": 1})


def test_an_ad_not_answered_is_asked_again(monkeypatch, tmp_path):
    file = tmp_path / "answers.json"
    monkeypatch.setattr(try_place_ai, "ask", lambda job, config, counts, subject: Answer(None))    # a timeout
    assert ask_all(file) is False
    assert try_place_ai.read_answers(file) == {}


def test_the_trial_counts_right_and_wrong_work_modes():
    """S84: words the ad does not hold keep the label, as in the check: missed, not wrong."""
    ads = [{**ad(i, "Madrid o en remoto, 2 días"), "modes": modes} for i, modes in
           enumerate((["Remote"], ["Remote"], ["Remote"], ["Not said"], ["Not said"], ["Not clear"]), 1)]
    said = [("Remote", "en remoto"), ("Hybrid", "Madrid o en remoto, 2 días"), ("Remote", "100% remoto"), ("Not said", ""),
            ("Remote", "en remoto"), (None, "")]
    answers = {str(i): {"mode": m, "words": w, "units": 9, "seconds": 1} for i, (m, w) in enumerate(said, 1)}
    counts, not_right = try_place_ai.score_modes(ads, answers)
    assert (counts["ads"], counts["right"], counts["wrong work mode"], counts["missed"], counts["unreadable"]) == (6, 2, 2, 2, 1)
    assert [job["id"] for job, *_ in not_right] == [2, 3, 5, 6]
    assert not try_place_ai.modes_pass(counts) and try_place_ai.modes_pass({"ads": 172, "wrong work mode": 1})


def test_the_trial_counts_jobs_judged_outside_the_search():
    """S85.2: 8 jobs outside out of 10 found, at most 1 good one out of 100 judged outside."""
    ads = [{"id": i, "title": "t", "description": "Buscamos cocinero.", "outside": i < 3} for i in range(5)]
    no, bad = {"match": "no", "words": "Buscamos cocinero"}, {"match": "no", "words": "otra cosa"}
    answers = {str(i): {**a, "units": 1, "seconds": 1} for i, a in enumerate(
        (no, bad, {"match": None, "words": ""}, no, {"match": "yes", "words": "Buscamos cocinero"}))}
    counts, wrong = try_place_ai.score_search(ads, answers)
    assert (counts["outside"], counts["outside found"], counts["good"], counts["good judged outside"], counts["unreadable"]
            ) == (3, 1, 2, 1, 1)
    assert [job["id"] for job, *_ in wrong] == [1, 2, 3]
    right = {"outside": 10, "outside found": 8, "good": 100, "good judged outside": 1}
    assert try_place_ai.search_passes(right)
    assert not try_place_ai.search_passes({**right, "good judged outside": 2})
    assert not try_place_ai.search_passes({**right, "outside found": 7})
