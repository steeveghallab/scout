"""The shared "since last run" helper (BaseSource.fetch_since / mark_fetch_complete / days_since /
pick_window) with the real run_jobs.py read and write of the last-run day, on a temporary database."""
import importlib.util
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from storage import db
from conftest import with_settings
from fetch.base import BaseSource

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts/run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)

TODAY = date.today()


class FakePlugin(BaseSource):
    """Reads its start day from the helper; marks the fetch complete only when told every page was read."""
    SOURCE_NAME = "fake"

    def __init__(self, config, read_every_page=True):
        super().__init__(config)
        self.read_every_page = read_every_page
        self.asked_from = None

    def fetch(self, profile):
        self.asked_from = self.fetch_since()
        if self.read_every_page:
            self.mark_fetch_complete()
        return []

    def normalize(self, raw):
        return {}


def run_once(profile, config=None, read_every_page=True):
    """What run_jobs.py does around a source: read the last-run day, run, record the outcome."""
    src = FakePlugin(with_settings({"cache_dir": "unused", **(config or {})}), read_every_page)
    src.since_date = rj._last_complete_date(profile, "fake")
    src.run({"_name": profile})
    rj._record_run_outcome(profile, "fake", src)
    return src


def use_temp_db(tmp_path, monkeypatch):
    """Turso as a local SQLite file."""
    path = tmp_path / "turso.db"
    sqlite3.connect(path).executescript(db.SCHEMA)
    monkeypatch.setattr(rj, "_turso", lambda target=None: sqlite3.connect(path))


def store(profile, day):
    conn = rj._turso()
    db.set_last_complete_date(conn, profile, "fake", day)
    conn.commit()
    conn.close()


def test_first_run_reaches_30_days_back_and_a_complete_fetch_saves_today(tmp_path, monkeypatch, capsys):
    use_temp_db(tmp_path, monkeypatch)
    src = run_once("SG")
    assert src.asked_from == TODAY - timedelta(days=30)
    assert "first run: 30 days back" in capsys.readouterr().out
    assert rj._last_complete_date("SG", "fake") == TODAY


def test_first_run_days_comes_from_the_config(tmp_path, monkeypatch):
    use_temp_db(tmp_path, monkeypatch)
    src = run_once("SG", {"first_run": {"days_back": 7}})
    assert src.asked_from == TODAY - timedelta(days=7)


def test_a_stored_day_is_used_and_kept_when_the_fetch_is_not_complete(tmp_path, monkeypatch, capsys):
    use_temp_db(tmp_path, monkeypatch)
    store("SG", "2026-09-23")
    src = run_once("SG", read_every_page=False)
    assert src.asked_from == date(2026, 9, 23)
    assert "jobs from 2026-09-23 (last complete run)" in capsys.readouterr().out
    assert rj._last_complete_date("SG", "fake") == date(2026, 9, 23)


def test_a_rerun_after_a_complete_run_starts_today(tmp_path, monkeypatch):
    use_temp_db(tmp_path, monkeypatch)
    store("SG", "2026-09-23")
    run_once("SG")
    src = run_once("SG")
    assert src.asked_from == TODAY
    assert rj._last_complete_date("colombiana", "fake") is None   # another profile: untouched


def plugin_since(days_back):
    src = FakePlugin(with_settings({"cache_dir": "unused"}))
    src.since_date = TODAY - timedelta(days=days_back)
    return src


def test_days_since_counts_the_stored_day_in():
    assert plugin_since(0).days_since() == 1
    assert plugin_since(1).days_since() == 2
    assert plugin_since(6).days_since() == 7
    assert FakePlugin(with_settings({"cache_dir": "unused"})).days_since() == 31        # no stored day: 30 days back


def test_pick_window_takes_the_smallest_choice_that_reaches_the_day():
    choices = [1, 7, 15]
    assert plugin_since(0).pick_window(choices) == 1
    assert plugin_since(1).pick_window(choices) == 7
    assert plugin_since(6).pick_window(choices) == 7
    assert plugin_since(7).pick_window(choices) == 15
    assert plugin_since(14).pick_window(choices) == 15
    assert plugin_since(15).pick_window(choices) is None   # older than the largest: no filter
    assert plugin_since(3).pick_window((30, 3, 14)) == 14  # order of the choices does not matter


def test_one_search_counts_back_to_its_own_last_day(capsys):
    """P003: before, the day to fetch from was the source's only: a plugin whose searches run on different days
    (adzuna's keywords) could not ask each one from its own last day."""
    src = plugin_since(1)
    assert src.days_since("Jira", TODAY - timedelta(days=3)) == 4         # the search's day, not the source's
    assert src.days_since("Product Ops", None) == 31                      # never searched: 30 days back
    out = capsys.readouterr().out
    assert f"'Jira': jobs from {(TODAY - timedelta(days=3)).isoformat()} (last searched)" in out
    assert "'Product Ops': jobs from" in out and "(first run: 30 days back)" in out


def test_the_date_line_is_printed_once_per_search(capsys):
    """P536: before, each call printed the line again: a plugin asking for both the day and the window
    (infojobs_api) printed it twice."""
    src = plugin_since(1)
    src.fetch_since()
    src.pick_window([1, 7])
    src.days_since()
    src.days_since("Jira", TODAY - timedelta(days=3))
    src.days_since("Jira", TODAY - timedelta(days=3))
    src.days_since("Product Ops", None)
    out = capsys.readouterr().out
    assert out.count("jobs from") == 3
    assert out.count(f"] jobs from {(TODAY - timedelta(days=1)).isoformat()} (last complete run)") == 1
    assert out.count("'Jira': jobs from") == 1
    assert out.count("'Product Ops': jobs from") == 1
