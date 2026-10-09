"""run_jobs.py reads the last complete date from Convex and writes the run outcome to Convex and data/scout.db (V4.5)."""

import importlib.util
from datetime import date
from pathlib import Path

import db

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts" / "run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


class FakeConvex:
    """The runState functions of convex/runState.ts: last complete dates by (profile, source),
    each mutation recorded."""

    def __init__(self, days=None):
        self.days = dict(days or {})
        self.mutations = []

    def query(self, name, args):
        assert name == "runState:getLastCompleteDate"
        return self.days.get((args["profile"], args["source"]))

    def mutation(self, name, args):
        self.mutations.append((name, args))


class Unreachable:
    def query(self, name, args):
        raise RuntimeError("Convex unreachable")

    def mutation(self, name, args):
        raise RuntimeError("Convex unreachable")


class FakeSource:
    def __init__(self, completed, events=()):
        self.fetch_completed = completed
        self.spend_events = list(events)


def use_temp_db(tmp_path, monkeypatch, client):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(rj, "_convex_client", client)


def store(profile, source, day):
    conn = db.get_connection()
    db.set_last_complete_date(conn, profile, source, day)
    conn.close()


def test_last_date_read_from_convex(tmp_path, monkeypatch):
    use_temp_db(tmp_path, monkeypatch, FakeConvex({("SG_test", "adzuna"): "2026-10-01"}))
    store("SG_test", "adzuna", "2026-09-23")
    store("SG_test", "remoteok", "2026-09-23")
    assert rj._last_complete_date("SG_test", "adzuna") == date(2026, 10, 1)
    assert rj._last_complete_date("SG_test", "remoteok") is None      # none in Convex: scout.db not read


def test_outcome_written_to_convex(tmp_path, monkeypatch):
    client = FakeConvex()
    use_temp_db(tmp_path, monkeypatch, client)
    today = date.today().isoformat()
    ev = {"service": "apify", "jobs": 40, "cost_usd": 0.07, "cost_kind": "measured",
          "account_month_usd": None, "account_limit_usd": 5.0, "cycle_end": "2026-10-16T23:59:59.999Z"}
    rj._record_run_outcome("SG_test", "infojobs_api", FakeSource(True, [ev]))
    rj._record_adzuna_quota({"adzuna": {"app_id": "a", "app_key": "k", "countries": ["es"]}},
                            {"keywords": ["ops"]})
    iso_year, iso_week, _ = date.today().isocalendar()
    assert client.mutations == [
        ("runState:setLastCompleteDate", {"profile": "SG_test", "source": "infojobs_api", "day": today}),
        ("runState:recordSpend", {"profile": "SG_test", "service": "apify", "run_date": today, "jobs": 40,
                                  "cost_usd": 0.07, "cost_kind": "measured", "account_limit_usd": 5.0,
                                  "cycle_end": "2026-10-16T23:59:59.999Z"}),
        ("runState:recordApiCall", {"source": "adzuna", "period_type": "daily", "period_key": today,
                                    "calls": 2, "quota_limit": 250}),
        ("runState:recordApiCall", {"source": "adzuna", "period_type": "weekly",
                                    "period_key": f"{iso_year}-W{iso_week:02d}", "calls": 2, "quota_limit": 1000}),
        ("runState:recordApiCall", {"source": "adzuna", "period_type": "monthly",
                                    "period_key": date.today().strftime("%Y-%m"), "calls": 2, "quota_limit": 2500}),
    ]
    conn = db.get_connection()                                         # still in scout.db, read by quota_status.py
    assert db.get_last_complete_date(conn, "SG_test", "infojobs_api") == today
    assert conn.execute("SELECT COUNT(*) FROM spend_log").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM api_quota_usage").fetchone()[0] == 3
    conn.close()


def test_convex_error_warns(tmp_path, monkeypatch, capsys):
    use_temp_db(tmp_path, monkeypatch, Unreachable())
    store("SG_test", "adzuna", "2026-09-23")
    assert rj._last_complete_date("SG_test", "adzuna") == date(2026, 9, 23)    # read from scout.db
    rj._record_run_outcome("SG_test", "remoteok", FakeSource(True))
    rj._record_adzuna_quota({"adzuna": {"app_id": "a", "app_key": "k", "countries": ["es"]}},
                            {"keywords": ["ops"]})
    conn = db.get_connection()
    assert db.get_last_complete_date(conn, "SG_test", "remoteok") == date.today().isoformat()
    conn.close()
    assert capsys.readouterr().out.count("WARN") == 3

    def no_settings():
        raise SystemExit("convex.dev_url is empty")
    monkeypatch.setattr(rj, "_convex_client", None)
    monkeypatch.setattr(rj, "dev_client", no_settings)
    assert rj._last_complete_date("SG_test", "adzuna") == date(2026, 9, 23)    # no settings: the run goes on
    assert "convex.dev_url is empty" in capsys.readouterr().out
