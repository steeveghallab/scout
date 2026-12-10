"""run_jobs.py reads and writes the last complete date, the Adzuna calls and the spend only in Turso (V18.1)."""

import importlib.util
import sqlite3
from datetime import date
from pathlib import Path

import pytest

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
    """Turso as a local SQLite path; `turso` replaces the Turso connection."""
    path = tmp_path / "turso.db"
    sqlite3.connect(path).executescript(db.SCHEMA)
    monkeypatch.setattr(rj, "_turso", turso or (lambda: sqlite3.connect(path)))
    return path


def store(conn, profile, source, day):
    db.set_last_complete_date(conn, profile, source, day)
    conn.close()


def unreachable():
    raise RuntimeError("Turso unreachable")


def no_settings():
    raise SystemExit("turso.database is 'real'")


def test_last_date_read_from_turso(tmp_path, monkeypatch):
    path = use_temp_dbs(tmp_path, monkeypatch)
    store(sqlite3.connect(path), "SG_test", "adzuna", "2026-10-01")
    assert rj._last_complete_date("SG_test", "adzuna") == date(2026, 10, 1)
    assert rj._last_complete_date("SG_test", "remoteok") is None


def test_source_not_run_when_turso_unreadable(tmp_path, monkeypatch):
    for turso, reason in ((unreachable, "Turso unreachable"), (no_settings, "turso.database is 'real'")):
        use_temp_dbs(tmp_path, monkeypatch, turso)
        with pytest.raises(rj.LastDateUnknown, match=reason):
            rj._last_complete_date("SG_test", "adzuna")


def test_outcome_written_only_to_turso(tmp_path, monkeypatch):
    path = use_temp_dbs(tmp_path, monkeypatch)
    today = date.today().isoformat()
    ev = {"service": "apify", "jobs": 40, "cost_usd": 0.07, "cost_kind": "measured",
          "account_month_usd": None, "account_limit_usd": 5.0, "cycle_end": "2026-10-16T23:59:59.999Z"}
    rj._record_run_outcome("SG_test", "infojobs_api", FakeSource(True, [ev]))
    rj._record_adzuna_quota({"adzuna": {"app_id": "a", "app_key": "k", "remote_words": ["remote"], "max_pages": 2},
                             "limits": {"max_pages_per_source": 20},
                             "sources": {"adzuna": {"countries": {"value": ["ES"]}}}},
                            {"keywords": ["ops"], "locations": ["Barcelona, Spain"]})
    conn = sqlite3.connect(path)
    assert db.get_last_complete_date(conn, "SG_test", "infojobs_api") == today
    assert [tuple(r) for r in conn.execute("SELECT profile, service, run_date, jobs, cost_usd, "
                                           "account_limit_usd FROM spend_log")] == [("SG_test", "apify", today, 40, 0.07, 5.0)]
    assert [tuple(r) for r in conn.execute("SELECT period_type, calls_used, quota_limit "
                                           "FROM api_quota_usage ORDER BY period_type")] == [
        ("daily", 2, 250), ("monthly", 2, 2500), ("weekly", 2, 1000)]
    conn.close()


def test_turso_write_error_warns_and_the_run_goes_on(tmp_path, monkeypatch, capsys):
    use_temp_dbs(tmp_path, monkeypatch, unreachable)
    rj._record_run_outcome("SG_test", "remoteok", FakeSource(True))
    rj._record_adzuna_quota({"adzuna": {"app_id": "a", "app_key": "k", "remote_words": ["remote"], "max_pages": 2},
                             "limits": {"max_pages_per_source": 20},
                             "sources": {"adzuna": {"countries": {"value": ["ES"]}}}},
                            {"keywords": ["ops"], "locations": ["Barcelona, Spain"]})
    assert capsys.readouterr().out.count("WARN") == 2
