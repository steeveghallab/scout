"""run_jobs.py saves each source's result of a run in Turso (`run_results`), for the site's last-run panel (V6.2)."""

import importlib.util
import sqlite3
from pathlib import Path

from storage import db

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts/run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


def test_one_row_per_source_of_the_run(tmp_path, monkeypatch):
    path = tmp_path / "turso.db"
    sqlite3.connect(path).executescript(db.SCHEMA)
    monkeypatch.setattr(rj, "_turso", lambda target=None: sqlite3.connect(path))
    started = "2026-12-03T08:00:00.000000+00:00"
    for source, status, jobs, note in (("remoteok", "OK", 5, ""), ("adzuna", "PARTIAL", 2, "page limit reached"),
                                       ("linkedin", "ERR", 0, "site answered 500"), ("jobicy", "EMPTY", 0, ""),
                                       ("glassdoor", "SKIPPED", 0, "no browser")):
        rj._save_run_result("SG_test", started, source, status, jobs, note)
    rows = sqlite3.connect(path).execute(
        "SELECT profile, run_started_at, source, status, jobs, note, finished_at FROM run_results ORDER BY source"
    ).fetchall()
    assert [r[:6] for r in rows] == [
        ("SG_test", started, "adzuna", "PARTIAL", 2, "page limit reached"),
        ("SG_test", started, "glassdoor", "SKIPPED", 0, "no browser"),
        ("SG_test", started, "jobicy", "EMPTY", 0, ""),
        ("SG_test", started, "linkedin", "ERR", 0, "site answered 500"),
        ("SG_test", started, "remoteok", "OK", 5, ""),
    ]
    assert all(r[6] >= started for r in rows)


def test_turso_write_error_warns_and_the_run_goes_on(monkeypatch, capsys):
    def unreachable(target=None):
        raise RuntimeError("Turso unreachable")

    monkeypatch.setattr(rj, "_turso", unreachable)
    rj._save_run_result("SG_test", "2026-12-03T08:00:00.000000+00:00", "remoteok", "OK", 5, "")
    assert "result not saved in Turso (Turso unreachable)" in capsys.readouterr().out
