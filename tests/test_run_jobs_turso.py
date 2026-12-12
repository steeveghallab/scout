"""run_jobs.py reads and writes the last complete date, the Adzuna calls and the spend only in Turso (V18.1)."""

import importlib.util
import sqlite3
from datetime import date
from pathlib import Path

import pytest

import db

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts/run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


class FakeSource:
    def __init__(self, completed, events=()):
        self.fetch_completed = completed
        self.spend_events = list(events)


def use_temp_dbs(tmp_path, monkeypatch, turso=None):
    """Turso as local SQLite paths: the run's database (test) and prod; `turso` replaces the Turso connection.
    Returns the run's database's path."""
    paths = {target: tmp_path / f"turso_{target}.db" for target in ("test", "prod")}
    for path in paths.values():
        sqlite3.connect(path).executescript(db.SCHEMA)
    monkeypatch.setattr(rj, "_turso", turso or (lambda target=None: sqlite3.connect(paths[target or "test"])))
    return paths["test"]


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
    rj._record_adzuna_quota(ADZUNA, {"_name": "SG_test", "keywords": ["ops"], "locations": ["Barcelona, Spain"]},
                            ["ops"], searched=True)
    conn = sqlite3.connect(path)
    assert db.get_last_complete_date(conn, "SG_test", "infojobs_api") == today
    assert [tuple(r) for r in conn.execute("SELECT profile, service, run_date, jobs, cost_usd, "
                                           "account_limit_usd FROM spend_log")] == [("SG_test", "apify", today, 40, 0.07, 5.0)]
    assert [tuple(r) for r in conn.execute("SELECT period_type, calls_used, quota_limit "
                                           "FROM api_quota_usage ORDER BY period_type")] == [
        ("daily", 2, 80), ("monthly", 2, 2500), ("weekly", 2, 1000)]
    conn.close()


def test_turso_write_error_warns_and_the_run_goes_on(tmp_path, monkeypatch, capsys):
    use_temp_dbs(tmp_path, monkeypatch, unreachable)
    rj._record_run_outcome("SG_test", "remoteok", FakeSource(True))
    rj._record_adzuna_quota(ADZUNA, {"_name": "SG_test", "keywords": ["ops"], "locations": ["Barcelona, Spain"]},
                            ["ops"], searched=True)
    assert capsys.readouterr().out.count("WARN") == 2


ADZUNA = {"adzuna": {"app_id": "a", "app_key": "k", "remote_words": {"en": ["remote"]}, "remote_countries": ["ES"],
                     "daily_calls": 80, "max_pages": 2},
          "limits": {"max_pages_per_source": 20},
          "sources": {"adzuna": {"countries": {"value": ["ES"]}}}}


def test_adzuna_keywords_searched_are_recorded_and_the_next_run_takes_the_others(tmp_path, monkeypatch):
    """L1: before, every run searched the same first 5 keywords and nothing recorded which were searched."""
    path = use_temp_dbs(tmp_path, monkeypatch)
    profile = {"_name": "SG_test", "keywords": ["a", "b", "c"], "locations": ["Barcelona, Spain"],
               "adzuna_daily_calls": 4}
    today = date.today().isoformat()
    assert rj._adzuna_plan(ADZUNA, profile) == {"a": None, "b": None}   # 2 calls a keyword: Barcelona, 2 pages
    rj._record_adzuna_quota(ADZUNA, profile, ["a", "b"], searched=True)
    conn = sqlite3.connect(path)
    assert db.get_keyword_searches(conn, "SG_test", "adzuna") == {"a": today, "b": today}
    assert conn.execute("SELECT calls_used, quota_limit FROM api_quota_usage WHERE period_type = 'daily'").fetchone() == (4, 80)
    conn.close()
    assert rj._adzuna_plan(ADZUNA, profile) == {}               # the profile's share of the day is used
    rj._record_adzuna_quota(ADZUNA, {**profile, "_name": "other"}, ["c"], searched=False)
    assert db.get_keyword_searches(sqlite3.connect(path), "other", "adzuna") == {}   # not fetched: not recorded
    conn = sqlite3.connect(path)
    db.set_keywords_searched(conn, "next", "adzuna", ["a"], "2026-12-01")
    conn.close()
    assert rj._adzuna_plan(ADZUNA, {**profile, "_name": "next", "adzuna_daily_calls": 80}) == {   # P003
        "b": None, "c": None, "a": "2026-12-01"}


def test_apify_keywords_of_the_day_come_from_turso_and_are_recorded_once_searched(tmp_path, monkeypatch):
    """L2: before, every run searched the same first 3 keywords through Apify, whatever was spent that day."""
    path = use_temp_dbs(tmp_path, monkeypatch)
    config = {"infojobs": {"apify_jobs_per_search": 10, "apify_daily_usd": 0.05}}
    profile = {"_name": "SG_test", "keywords": ["a", "b", "c"], "locations": ["Remote"]}   # $0.0108 a keyword
    today = date.today().isoformat()
    assert rj._apify_plan(config, profile) == ["a", "b", "c"]
    conn = sqlite3.connect(path)
    db.record_spend(conn, "SG_test", "apify", today, 30, 0.0324, "measured")
    conn.close()
    assert rj._apify_plan(config, profile) == ["a"]            # $0.0176 left today: one keyword
    rj._record_keywords_searched(profile, "infojobs_api", ["a"])
    assert db.get_keyword_searches(sqlite3.connect(path), "SG_test", "infojobs_api") == {"a": today}
    assert rj._apify_plan(config, {**profile, "_name": "other"}) == ["a", "b", "c"]   # another profile's day


def test_adzuna_calls_of_every_database_count_against_the_day(tmp_path, monkeypatch):
    """P533: before, a run counted only the Adzuna calls recorded in its own database, though test and prod
    runs use the same Adzuna account."""
    use_temp_dbs(tmp_path, monkeypatch)
    today = date.today().isoformat()
    conn = sqlite3.connect(tmp_path / "turso_prod.db")
    db.record_api_call(conn, "adzuna", "daily", today, 78)
    conn.close()
    profile = {"_name": "SG_test", "keywords": ["a", "b"], "locations": ["Barcelona, Spain"], "adzuna_daily_calls": 80}
    assert rj._adzuna_plan(ADZUNA, profile) == {"a": None}   # 80 - 78 = 2 calls left: one keyword


LOST = "request to https://scout-test.turso.io/v3/cursor failed: [Errno 11001] getaddrinfo failed"


def turso_losing(path, monkeypatch, losses, landed=False):
    """The run's Turso, whose first `losses` statements lose the connection; with `landed`, each lost
    statement still reached Turso. No wait before a resend."""
    import turso_serverless
    monkeypatch.setattr(rj.turso_db, "load_config", lambda: {"turso": {"resend_after_seconds": 0}})
    left = [losses]

    class Losing:
        def __init__(self):
            self.conn = sqlite3.connect(path)

        def execute(self, *args):
            if left[0]:
                left[0] -= 1
                if landed:
                    self.conn.execute(*args)
                    self.conn.commit()
                raise turso_serverless.OperationalError(LOST)
            return self.conn.execute(*args)

        def __getattr__(self, name):
            return getattr(self.conn, name)

    return lambda target=None: Losing()


def saved_results(path):
    conn = sqlite3.connect(path)
    rows = [tuple(r) for r in conn.execute("SELECT source, status, jobs FROM run_results")]
    conn.close()
    return rows


def test_result_write_is_sent_once_more_after_a_lost_connection(tmp_path, monkeypatch, capsys):
    path = use_temp_dbs(tmp_path, monkeypatch)
    for losses, landed, rows, warned in ((1, False, [("infojobs_api", "OK", 5)], False),
                                         (1, True, [("infojobs_api", "OK", 5)], False),
                                         (2, False, [], True)):
        sqlite3.connect(path).execute("DELETE FROM run_results").connection.commit()
        monkeypatch.setattr(rj, "_turso", turso_losing(path, monkeypatch, losses, landed))
        rj._save_run_result("colombiana_test", "2026-12-12T08:00:00+00:00", "infojobs_api", "OK", 5, "5 kept")
        out = capsys.readouterr().out
        assert saved_results(path) == rows
        assert "sending once more" in out
        assert ("result not saved in Turso" in out) == warned


def test_result_write_refused_by_turso_is_not_sent_again(tmp_path, monkeypatch, capsys):
    import turso_serverless
    use_temp_dbs(tmp_path, monkeypatch)
    calls = []

    def refused(target=None):
        calls.append(1)
        raise turso_serverless.OperationalError("HTTP status 401")

    monkeypatch.setattr(rj, "_turso", refused)
    rj._save_run_result("colombiana_test", "2026-12-12T08:00:00+00:00", "infojobs_api", "OK", 5, "5 kept")
    out = capsys.readouterr().out
    assert len(calls) == 1
    assert "sending once more" not in out and "result not saved in Turso" in out
