"""S83.5: the doubtful jobs of a profile are asked about once, and the result is saved with each one."""

import importlib.util
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from storage import db
from conftest import with_settings
from offer.place_check import MODE, doubts
from ai.place_ai import Answer, Found, Match, Mode

_SPEC = importlib.util.spec_from_file_location("check_places", Path(__file__).parent.parent / "scripts/check_places.py")
cp = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cp)

BARCELONA = {"locations": ["Barcelona, Spain"], "nearby_km": 30, "check_places": True}
MADRID = {**BARCELONA, "locations": ["Madrid, Spain"]}
AD = "Trabajarás en Madrid o Barcelona. Oficina en Madrid."
FAR = Found([("Madrid", "Spain")], "Oficina en Madrid")
CHOICE = Found([("Madrid", "Spain"), ("Barcelona", "Spain")], "en Madrid o Barcelona")


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Runs check_places.py; `run.answers` holds the pretend AI's town answer by title, `run.modes` its work mode answer
    and `run.matches` its answer on the search (none: no answer), `run.asked` the titles it was asked the town of, in
    order, `run.asked_modes` the work mode of, `run.asked_search` the search, `run.order` each subject asked."""
    def connect(config=None, target="test"):
        conn = sqlite3.connect(tmp_path / f"{target or 'test'}.db")
        conn.executescript(db.SCHEMA)
        return conn

    def ask(job, config, asked, subject):
        titles, answers = {"place": (run.asked, run.answers), "work mode": (run.asked_modes, run.modes),
                           "search": (run.asked_search, run.matches)}[subject]
        titles.append(job["title"])
        run.order.append(subject)
        asked["cloudflare"] = asked.get("cloudflare", 0) + 1
        found = answers.get(job["title"])
        return Answer({subject: found}, "cloudflare", 5.0) if found else Answer(None)

    def run(profile=BARCELONA, *flags, most=100, keys=None):
        config = with_settings({"profiles": {"p": profile}, "cloudflare": {"account_id": "a", "api_token": "t"}
                                if keys is None else keys})
        config["place_ai"]["services"] = [{**config["place_ai"]["services"][0], "daily_questions": most}]
        monkeypatch.setattr(cp, "load_config", lambda: config)
        monkeypatch.setattr(cp.sys, "argv", ["check_places.py", "--profile", "p", *flags])
        run.asked, run.asked_modes, run.asked_search, run.order = [], [], [], []
        cp.main()
        return run.asked

    monkeypatch.setattr(cp.turso_db, "connect", connect)
    monkeypatch.setattr(cp, "add_profile_argument", lambda parser, text: parser.add_argument("--profile"))
    monkeypatch.setattr(cp, "ask", ask)
    monkeypatch.setattr(cp, "use_own_certificates", lambda: None)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    run.answers, run.modes, run.matches, run.connect = {}, {}, {}, connect
    return run


def save(conn, *titles, **fields):
    db.upsert_jobs(conn, [{"source": "s", "external_id": t, "dedup_hash": t, "profile": "p", "title": t,
                           "location": "Barcelona, Spain", "description": AD, **fields} for t in titles], 10)
    conn.commit()


def saved(conn):
    return {r[0]: r[1:] for r in conn.execute(
        "SELECT title, result, town, round(km), words, service FROM job_checks JOIN jobs ON jobs.id = job_id")}


def test_a_weird_job_is_marked_once(run):
    """Marked with its values and not asked twice; no answer: asked again; seen again: the marks stay; the towns decide
    again for another city, with no question."""
    conn = run.connect()
    save(conn, "far", "choice", "silent", "applied", "old")
    save(conn, "sure", description="Oficina en Barcelona.")
    conn.execute("UPDATE jobs SET stage = 'Applied' WHERE title = 'applied'")
    conn.execute("UPDATE jobs SET last_seen_at = ? WHERE title = 'old'",
                 ((datetime.now(timezone.utc) - timedelta(days=20)).isoformat(),))
    conn.commit()
    run.answers = {"far": FAR, "choice": CHOICE}

    assert run(BARCELONA, "--show-only") == [] and saved(conn) == {}
    assert run({**BARCELONA, "check_places": False}) == [] and saved(conn) == {}

    assert run() == ["silent", "choice", "far"]          # newest first
    marks = {"far": ("Too far", "Madrid", 504, FAR.words, "cloudflare"),
             "choice": ("Fine", "Barcelona", 0, CHOICE.words, "cloudflare"),
             "silent": ("To ask again", None, None, None, None)}
    assert saved(conn) == marks
    assert all(km == round(km, 1) for km, in conn.execute("SELECT km FROM job_checks WHERE km IS NOT NULL"))
    assert conn.execute("SELECT COUNT(*) FROM job_checks WHERE checked_at IS NULL").fetchone()[0] == 0

    save(conn, "far")
    db.save_checks(conn, {1: {"place": ["another reason"]}}, 10)
    conn.commit()
    assert run() == ["silent"] and saved(conn) == marks

    assert run(MADRID) == []                             # "silent" is placed too far from Madrid: no longer doubtful
    assert saved(conn)["far"][:3] == ("Fine", "Madrid", 0) and saved(conn)["choice"][:3] == ("Fine", "Madrid", 0)
    run()
    assert saved(conn)["far"] == marks["far"]

    save(conn, "far", description="Oferta nueva.")        # the ad no longer holds the words: the result stays
    run()
    assert saved(conn)["far"] == marks["far"]


def test_the_daily_maximum_stops_the_questions(run, capsys):
    """The questions of the day in the test and prod databases count together."""
    conn, prod = run.connect(), run.connect(target="prod")
    save(conn, "a", "b", "c")
    today = datetime.now(timezone.utc).date().isoformat()
    db.record_api_call(prod, "cloudflare", "daily", today, 8, 10)
    prod.commit()
    assert run(most=10) == ["c", "b"]
    assert "1 job left" in capsys.readouterr().out and "a" in saved(conn) and saved(conn)["a"][0] is None
    assert db.get_calls_used(conn, "cloudflare", "daily", today) == 2
    assert run(most=10) == []


@pytest.mark.parametrize("other, kept", [("Too far", "Too far"), ("Fine", None), (None, None)])
def test_merged_jobs_stay_too_far_only_when_each_was(run, other, kept):
    conn = run.connect()
    same = {"title": "Recepcionista", "company_name": "Hotel"}
    save(conn, "1", **same)
    save(conn, "2", **same, source="t")
    db.save_checks(conn, {1: {"place": ["r"]}, 2: {"place": ["r"]}}, 10)
    for job_id, result in ((1, "Too far"), (2, other)):
        db.save_result(conn, job_id, "place", {"result": result, "town": "Madrid", "towns": json.dumps(FAR.towns)})
    assert len(db.merge_same_offers(conn, "p", 10)) == 1
    assert conn.execute("SELECT job_id, result, town FROM job_checks").fetchall() == [(1, kept, kept and "Madrid")]


def test_a_database_without_the_new_columns_has_no_result():
    conn = sqlite3.connect(":memory:")
    assert db.get_checks(conn, "p", "place") == {}
    conn.execute("CREATE TABLE job_checks (job_id INTEGER, subject TEXT, reasons TEXT, picked_at TEXT)")
    assert db.get_checks(conn, "p", "place") == {}


def test_a_check_with_no_key_ends_without_an_error(run, capsys):
    conn = run.connect()
    save(conn, "a", "b")
    assert run(keys={}) == []
    out = capsys.readouterr().out
    assert "key missing" in out and "2 jobs left" in out and "Places: 0" in out


def test_the_check_stops_after_its_minutes(run, capsys, monkeypatch):
    """No ad is asked about once the minutes of the settings are over; the ones left are for the next run."""
    conn = run.connect()
    save(conn, "a", "b", "c")
    clock = iter([0, 0, 599, 600])
    monkeypatch.setattr(cp.time, "monotonic", lambda: next(clock))
    assert run() == ["c", "b"]
    out = capsys.readouterr().out
    assert "10 minutes" in out and "1 job left" in out and "To ask again: 2" in out and "Too far: 0" in out


def label(mode, description, title="Recepcionista", location="Barcelona, Spain"):
    return {"title": title, "location": location, "description": description, "work_modes": json.dumps([mode]),
            "remote": int(mode == "remote")}


@pytest.mark.parametrize("job, picked", [
    (label("remote", "Ubicación del trabajo: Empleo presencial"), True),          # the label against the ad
    (label("onsite", "Trabajo presencial. Modalidad de trabajo remoto."), True),
    (label("hybrid", "Trabajarás en remoto desde España."), True),
    (label("unknown", "Modelo de trabajo remoto desde España."), True),           # unknown, a word in the ad
    (label("unknown", "Modalidad mixta."), True),
    (label("unknown", "Puesto sin teletrabajo."), True),
    (label("unknown", "Contrato indefinido en Barcelona."), False),               # no such word
    (label("remote", "Contrato indefinido."), False),
    (label("hybrid", "Modelo híbrido: 2 días de teletrabajo, 3 presenciales."), False),      # the ad agrees
    (label("hybrid", "Contrato indefinido.", location="Barcelona, Spain (hybrid)"), False),
    (label("remote", "100% remoto. No se requiere asistencia presencial."), False),
    (label("onsite", "Trabajo presencial, sin teletrabajo."), False),
])
def test_a_doubtful_work_mode_is_picked(job, picked):
    """S84"""
    assert any(d.subject == MODE for d in doubts(job, BARCELONA, [])) is picked


def results(conn, subject):
    return dict(conn.execute("SELECT title, result FROM job_checks JOIN jobs ON jobs.id = job_id WHERE subject = ?",
                             (subject,)).fetchall())


def test_words_absent_from_the_ad_keep_the_label(run):
    """S84: the work mode is saved with its words, asked once; words the ad does not hold: Unsure."""
    conn = run.connect()
    save(conn, "said", "invented", "silent", "nothing", description="Modelo de trabajo remoto desde España.")
    run.modes = {"said": Mode("Remote", "trabajo remoto"), "invented": Mode("Remote", "100% en casa"),
                 "nothing": Mode("Not said", "")}
    run()
    assert run.asked == [] and run.asked_modes == ["nothing", "silent", "invented", "said"]
    assert results(conn, MODE) == {"said": "Remote", "invented": "Unsure", "silent": "To ask again", "nothing": "Not said"}
    run()
    assert run.asked_modes == ["silent"]


def test_a_job_that_becomes_remote_loses_too_far(run):
    """S84: its place is no longer checked, now and when it is sent again."""
    conn = run.connect()
    save(conn, "far", description=AD)
    run.answers = {"far": FAR}
    run()
    assert results(conn, "place") == {"far": "Too far"}
    save(conn, "far", description=AD + " Modelo de trabajo remoto.")
    run.modes = {"far": Mode("Remote", "Modelo de trabajo remoto")}
    run()
    assert results(conn, "place") == {} and results(conn, MODE) == {"far": "Remote"}
    assert run() == [] and run.asked_modes == [] and results(conn, "place") == {}


def test_a_job_that_becomes_on_site_has_its_place_checked(run):
    """S84: placed in a far town: too far with no question about the town; an ad that names a far one: asked."""
    conn = run.connect()
    text = "Puesto en oficina. Empleo presencial."
    save(conn, "placed far", location="Madrid, MD, Spain", description=text, remote=True)
    save(conn, "ad far", description=f"{text} {AD}", remote=True)
    save(conn, "near", description=text, remote=True)
    save(conn, "both", location="Madrid, MD, Spain", description=text, remote=True)
    conn.execute("UPDATE jobs SET work_modes = '[\"remote\"]'")
    conn.commit()
    run.modes = {t: Mode("On-site", "Empleo presencial") for t in ("placed far", "ad far", "near")}
    run.modes["both"] = Mode("Not clear", "Empleo presencial")
    run.answers = {"ad far": FAR}
    assert run() == ["ad far"]
    assert results(conn, "place") == {"placed far": "Too far", "ad far": "Too far"}
    assert saved_place(conn, "placed far") == ("Madrid", 504)
    assert run() == [] and run.asked_modes == []
    run(MADRID)
    assert results(conn, "place").get("placed far") != "Too far"


def saved_place(conn, title):
    return conn.execute("SELECT town, round(km) FROM job_checks JOIN jobs ON jobs.id = job_id "
                        "WHERE title = ? AND subject = 'place'", (title,)).fetchone()


SEARCHED = {**BARCELONA, "keywords": ["recepcionista", "auxiliar administrativo"]}
HOTEL = "Hotel de Barcelona busca una persona para cocinar cada noche."


def test_a_job_outside_the_search_is_marked(run):
    """S85.2: saved with the ad's words and the keywords asked with, asked once; a title of the search is not asked."""
    conn = run.connect()
    save(conn, "Cocinero/a", "Contable", "Recepcionista", description=HOTEL)
    run.matches = {"Cocinero/a": Match("no", "para cocinar cada noche"), "Contable": Match("yes", "Hotel de Barcelona")}
    run(SEARCHED)
    assert run.asked_search == ["Contable", "Cocinero/a"]
    assert results(conn, "search") == {"Cocinero/a": "Outside the search", "Contable": "Fine"}
    assert conn.execute("SELECT DISTINCT words, service, keywords FROM job_checks WHERE result = 'Outside the search'"
                        ).fetchall() == [("para cocinar cada noche", "cloudflare", '["auxiliar administrativo", "recepcionista"]')]
    run(SEARCHED)
    assert run.order == []


def test_unsure_or_words_absent_from_the_ad_keep_the_job(run):
    """S85.2: only a "no" whose words the ad holds is outside the search."""
    conn = run.connect()
    save(conn, "unsure", "invented", "no words", "silent", description=HOTEL)
    run.matches = {"unsure": Match("unsure", "para cocinar"), "invented": Match("no", "jefe de cocina"),
                   "no words": Match("no", "")}
    run(SEARCHED)
    assert results(conn, "search") == {"unsure": "Unsure", "invented": "Unsure", "no words": "Unsure",
                                       "silent": "To ask again"}
    run(SEARCHED)
    assert run.asked_search == ["silent"]


def test_changed_keywords_ask_again(run):
    """S85.2: the old result stays until the new answer; a title the new keywords hold loses its row, and no other."""
    conn = run.connect()
    save(conn, "Cocinero/a", "Pintor/a", description=HOTEL)
    run.matches = {t: Match("no", "para cocinar cada noche") for t in ("Cocinero/a", "Pintor/a")}
    run(SEARCHED)
    outside = {"Cocinero/a": "Outside the search", "Pintor/a": "Outside the search"}
    run({**SEARCHED, "keywords": ["Auxiliar  administrativo", "recepcionista"]})      # the same, in another order
    assert run.asked_search == [] and results(conn, "search") == outside

    db.save_checks(conn, {2: {"search": ["r"], "place": ["r"]}}, 10)
    conn.commit()
    run.matches = {}
    painters = {**SEARCHED, "keywords": ["pintor", "camarero"]}
    run(painters)
    assert run.asked_search == ["Cocinero/a"] and results(conn, "search") == {"Cocinero/a": "Outside the search"}
    assert "Pintor/a" in results(conn, "place")
    run.matches = {"Cocinero/a": Match("yes", "Hotel de Barcelona")}
    run(painters)
    assert run.asked_search == ["Cocinero/a"] and results(conn, "search") == {"Cocinero/a": "Fine"}


def test_only_the_doubtful_subjects_are_asked(run):
    """S85.2: the town and the work mode of every job come before the search."""
    conn = run.connect()
    save(conn, "Cocinero/a", description=HOTEL)
    save(conn, "Recepcionista", "Pintor/a")                                    # their ad names a far town
    save(conn, "Vendedor/a", description="Modelo de trabajo remoto desde España.")
    run(SEARCHED)
    assert run.asked == ["Pintor/a", "Recepcionista"] and run.asked_modes == ["Vendedor/a"]
    assert run.asked_search == ["Vendedor/a", "Pintor/a", "Cocinero/a"]
    assert run.order[-3:] == ["search"] * 3
