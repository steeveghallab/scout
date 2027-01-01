"""run_jobs.py takes the test profile's sources by rotation and counts the ones that returned a job, in Turso (V10.10, V17)."""

import importlib.util
import sqlite3
from datetime import date
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts/run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)

LISTED = ["arbeitnow", "ashby", "greenhouse", "himalayas", "remotive"]
PROFILE = {"_name": "SG_test", "test_rotation": 3}
CONFIG = {"test_rotation_sources": LISTED}


@pytest.fixture
def turso(tmp_path, monkeypatch):
    """A local database with the tables of src/storage/db.py, standing in for Turso: a new connection per call."""
    path = tmp_path / "turso.db"
    conn = sqlite3.connect(path)
    conn.executescript(rj.db.SCHEMA)
    conn.close()
    monkeypatch.setattr(rj, "_turso", lambda target=None: sqlite3.connect(path))
    return lambda: sqlite3.connect(path)


def test_rotation_picks_never_passed_sources_first_then_oldest_pass():
    passes = {"arbeitnow": "2026-10-10", "ashby": "2026-10-01", "greenhouse": "2026-10-05"}
    assert rj.rotation_pick(LISTED, passes, 3) == ["himalayas", "remotive", "ashby"]
    assert rj.rotation_pick(LISTED, passes, 4) == ["himalayas", "remotive", "ashby", "greenhouse"]


def test_rotation_never_picks_a_source_outside_the_list():
    passes = {"linkedin": "2026-01-01", "adzuna": "2026-01-01"}
    assert rj.rotation_pick(LISTED, passes, 10) == LISTED


def test_rotation_records_date_and_count_for_a_source_with_jobs(turso):
    conn = turso()
    conn.execute("INSERT INTO test_rotation (source, last_passed, passes) VALUES ('remotive', '2026-10-01', 1)")
    conn.commit()
    conn.close()
    assert rj._record_test_pass(CONFIG, PROFILE, "remotive", "OK", 3) is True
    assert rj._record_test_pass(CONFIG, PROFILE, "ashby", "OK", 3) is True
    rows = turso().execute("SELECT source, last_passed, passes FROM test_rotation ORDER BY source").fetchall()
    assert rows == [("ashby", date.today().isoformat(), 1), ("remotive", date.today().isoformat(), 2)]


def test_rotation_reads_passes_from_the_database(turso):
    conn = turso()
    conn.executemany("INSERT INTO test_rotation (source, last_passed, passes) VALUES (?, ?, ?)",
                     [("arbeitnow", "2026-10-10", 3), ("ashby", "2026-10-01", 1)])
    conn.commit()
    conn.close()
    assert rj._test_passes() == {"arbeitnow": "2026-10-10", "ashby": "2026-10-01"}


def test_rotation_does_not_count_a_source_with_0_jobs_or_an_error(turso):
    for status in ("EMPTY", "ERR", "PARTIAL"):
        assert rj._record_test_pass(CONFIG, PROFILE, "remotive", status, 0) is False
    assert rj._record_test_pass(CONFIG, PROFILE, "remotive", "OK", 0) is False   # records received, none kept
    assert rj._record_test_pass(CONFIG, PROFILE, "linkedin", "OK", 3) is False
    assert rj._record_test_pass(CONFIG, {"_name": "SG"}, "remotive", "OK", 3) is False
    assert turso().execute("SELECT COUNT(*) FROM test_rotation").fetchone()[0] == 0
