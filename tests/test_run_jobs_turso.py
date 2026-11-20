"""run_jobs.py reads the last complete date from Turso and writes the run outcome to Turso and data/scout.db (V13)."""

import importlib.util
import sqlite3
from datetime import date
from pathlib import Path

import db

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts" / "run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


class FakeSource:
    def __init__(self, completed, events=()):
        self.fetch_completed = completed
        self.spend_events = list(events)


def use_temp_dbs(tmp_path, monkeypatch, turso=None):
    """data/scout.db and Turso as two local SQLite files; `turso` replaces the Turso connection."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "scout.db")
    path = tmp_path / "turso.db"
    sqlite3.connect(path).executescript(db.SCHEMA)
    monkeypatch.setattr(rj, "_turso", turso or (lambda: sqlite3.connect(path)))
    return path


def store(conn, profile, source, day):
    db.set_last_complete_date(conn, profile, source, day)
    conn.close()


def unreachable():
    raise RuntimeError("Turso unreachable")


def test_last_date_read_from_turso(tmp_path, monkeypatch):
    path = use_temp_dbs(tmp_path, monkeypatch)
    store(sqlite3.connect(path), "SG_test", "adzuna", "2026-10-01")
    store(db.get_connection(), "SG_test", "adzuna", "2026-09-23")
    store(db.get_connection(), "SG_test", "remoteok", "2026-09-23")
    assert rj._last_complete_date("SG_test", "adzuna") == date(2026, 10, 1)
    assert rj._last_complete_date("SG_test", "remoteok") is None      # none in Turso: scout.db not read


def test_outcome_written_to_turso_and_scout_db(tmp_path, monkeypatch):
    path = use_temp_dbs(tmp_path, monkeypatch)
    today = date.today().isoformat()
    ev = {"service": "apify", "jobs": 40, "cost_usd": 0.07, "cost_kind": "measured",
          "account_month_usd": None, "account_limit_usd": 5.0, "cycle_end": "2026-10-16T23:59:59.999Z"}
    rj._record_run_outcome("SG_test", "infojobs_api", FakeSource(True, [ev]))
    rj._record_adzuna_quota({"adzuna": {"app_id": "a", "app_key": "k", "countries": ["es"]}},
                            {"keywords": ["ops"]})
    for conn in (sqlite3.connect(path), db.get_connection()):
        assert db.get_last_complete_date(conn, "SG_test", "infojobs_api") == today
        assert [tuple(r) for r in conn.execute("SELECT profile, service, run_date, jobs, cost_usd, "
                                               "account_limit_usd FROM spend_log")] == [("SG_test", "apify", today, 40, 0.07, 5.0)]
        assert [tuple(r) for r in conn.execute("SELECT period_type, calls_used, quota_limit "
                                               "FROM api_quota_usage ORDER BY period_type")] == [
            ("daily", 2, 250), ("monthly", 2, 2500), ("weekly", 2, 1000)]
        conn.close()


def test_turso_error_warns_and_the_run_goes_on(tmp_path, monkeypatch, capsys):
    use_temp_dbs(tmp_path, monkeypatch, unreachable)
    store(db.get_connection(), "SG_test", "adzuna", "2026-09-23")
    assert rj._last_complete_date("SG_test", "adzuna") == date(2026, 9, 23)    # read from scout.db
    rj._record_run_outcome("SG_test", "remoteok", FakeSource(True))
    rj._record_adzuna_quota({"adzuna": {"app_id": "a", "app_key": "k", "countries": ["es"]}},
                            {"keywords": ["ops"]})
    conn = db.get_connection()
    assert db.get_last_complete_date(conn, "SG_test", "remoteok") == date.today().isoformat()
    conn.close()
    assert capsys.readouterr().out.count("WARN") == 3

    def no_settings():
        raise SystemExit("turso.database is 'real'")
    monkeypatch.setattr(rj, "_turso", no_settings)
    assert rj._last_complete_date("SG_test", "adzuna") == date(2026, 9, 23)    # no settings: the run goes on
    assert "turso.database is 'real'" in capsys.readouterr().out
