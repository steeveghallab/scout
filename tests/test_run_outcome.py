import importlib.util
import sqlite3
from datetime import date
from pathlib import Path

from storage import db

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts/run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


class FakeSource:
    def __init__(self, completed, events=()):
        self.fetch_completed = completed
        self.spend_events = list(events)


def use_temp_db(tmp_path, monkeypatch):
    """Turso as a local SQLite file."""
    path = tmp_path / "turso.db"
    sqlite3.connect(path).executescript(db.SCHEMA)
    monkeypatch.setattr(rj, "_turso", lambda target=None: sqlite3.connect(path))


def test_a_completed_fetch_moves_the_last_run_day_per_profile(tmp_path, monkeypatch):
    use_temp_db(tmp_path, monkeypatch)
    assert rj._last_complete_date("ADMIN", "infojobs_api") is None
    rj._record_run_outcome("ADMIN", "infojobs_api", FakeSource(True))
    assert rj._last_complete_date("ADMIN", "infojobs_api") == date.today()
    assert rj._last_complete_date("SG", "infojobs_api") is None      # another profile: untouched


def test_an_incomplete_fetch_leaves_the_last_run_day_alone(tmp_path, monkeypatch):
    use_temp_db(tmp_path, monkeypatch)
    conn = rj._turso()
    db.set_last_complete_date(conn, "ADMIN", "infojobs_api", "2026-09-23")
    conn.commit()
    conn.close()
    rj._record_run_outcome("ADMIN", "infojobs_api", FakeSource(False))
    assert rj._last_complete_date("ADMIN", "infojobs_api") == date(2026, 9, 23)


def test_spend_is_stored_per_profile_and_reported(tmp_path, monkeypatch, capsys):
    use_temp_db(tmp_path, monkeypatch)
    ev = {"service": "apify", "jobs": 40, "cost_usd": 0.07, "cost_kind": "measured",
          "account_month_usd": 0.55, "account_limit_usd": 5.0, "cycle_end": "2026-10-16T23:59:59.999Z"}
    rj._record_run_outcome("ADMIN", "infojobs_api", FakeSource(True, [ev]))
    rj._record_run_outcome("SG", "infojobs_api", FakeSource(True, [{**ev, "jobs": 10, "cost_usd": 0.02}]))
    conn = rj._turso()
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT profile, cost_usd FROM spend_log ORDER BY profile").fetchall()
    assert [(r[0], r[1]) for r in rows] == [("ADMIN", 0.07), ("SG", 0.02)]
    import importlib
    qs = importlib.util.spec_from_file_location("quota_status", Path(__file__).parent.parent / "scripts/quota_status.py")
    mod = importlib.util.module_from_spec(qs)
    qs.loader.exec_module(mod)
    mod._print_spend(conn)
    out = capsys.readouterr().out
    assert "ADMIN" in out and "0.0700" in out and "$4.45 left" in out and "2026-10-16" in out


def test_a_database_write_failure_never_stops_the_run(tmp_path, monkeypatch, capsys):
    def no_turso():
        raise RuntimeError("no Turso in unit tests")
    monkeypatch.setattr(rj, "_turso", no_turso)
    rj._record_run_outcome("ADMIN", "infojobs_api", FakeSource(True))
    assert "WARN" in capsys.readouterr().out


def test_a_source_ending_in_error_still_stores_its_spend(tmp_path, monkeypatch):
    """P541: before, a source with 0 jobs and every search not fetched (ERR) stored no spend, though Apify billed it."""
    import json
    use_temp_db(tmp_path, monkeypatch)
    result = tmp_path / "infojobs_api.json"
    result.write_text(json.dumps({"jobs": [], "error": None, "fetch_completed": False, "page_limit_reached": False,
                                  "adzuna_from_cache": False,
                                  "searches_not_fetched": [{"search": "'a' fully remote", "reason": "failed"}],
                                  "spend_events": [{"service": "apify", "jobs": 3, "cost_usd": 0.00324,
                                                    "cost_kind": "measured"}]}), encoding="utf-8")
    outcome = rj.source_outcome(result, 0)
    assert outcome["status"] == "ERR"
    rj._store_outcome("ADMIN", "infojobs_api", outcome)
    conn = rj._turso()
    assert conn.execute("SELECT profile, jobs, cost_usd FROM spend_log").fetchall() == [("ADMIN", 3, 0.00324)]
    assert rj._last_complete_date("ADMIN", "infojobs_api") is None
