"""S83.5: the doubtful jobs of a profile are asked about once, and the result is saved with each one."""

import importlib.util
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import db
from conftest import with_settings
from place_ai import Answer, Found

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
    """Runs check_places.py; `run.answers` holds the pretend AI's answer by title (none: no answer), `run.asked` the
    titles it was asked about, in order."""
    def connect(config=None, target="test"):
        conn = sqlite3.connect(tmp_path / f"{target or 'test'}.db")
        conn.executescript(db.SCHEMA)
        return conn

    def ask(job, config, asked):
        run.asked.append(job["title"])
        asked["cloudflare"] = asked.get("cloudflare", 0) + 1
        found = run.answers.get(job["title"])
        return Answer({"place": found}, "cloudflare", 5.0) if found else Answer(None)

    def run(profile=BARCELONA, *flags, most=100, keys=None):
        config = with_settings({"profiles": {"p": profile}, "cloudflare": {"account_id": "a", "api_token": "t"}
                                if keys is None else keys})
        config["place_ai"]["services"] = [{**config["place_ai"]["services"][0], "daily_questions": most}]
        monkeypatch.setattr(cp, "load_config", lambda: config)
        monkeypatch.setattr(cp.sys, "argv", ["check_places.py", "--profile", "p", *flags])
        run.asked = []
        cp.main()
        return run.asked

    monkeypatch.setattr(cp.turso_db, "connect", connect)
    monkeypatch.setattr(cp, "add_profile_argument", lambda parser, text: parser.add_argument("--profile"))
    monkeypatch.setattr(cp, "ask", ask)
    monkeypatch.setattr(cp, "use_own_certificates", lambda: None)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    run.answers, run.connect = {}, connect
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
    assert "key missing" in out and "2 jobs left" in out and "Asked: 0" in out


def test_the_check_stops_after_its_minutes(run, capsys, monkeypatch):
    """No ad is asked about once the minutes of the settings are over; the ones left are for the next run."""
    conn = run.connect()
    save(conn, "a", "b", "c")
    clock = iter([0, 0, 599, 600])
    monkeypatch.setattr(cp.time, "monotonic", lambda: next(clock))
    assert run() == ["c", "b"]
    out = capsys.readouterr().out
    assert "10 minutes" in out and "1 job left" in out and "To ask again: 2" in out and "Too far: 0" in out
