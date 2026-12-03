"""Tests for scripts/turso_init.py: the tables of src/db.py, created empty."""

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

import turso_init  # noqa: E402


def test_creates_all_tables_empty(tmp_path):
    conn = sqlite3.connect(tmp_path / "turso.db")
    turso_init.create_tables(conn, per_request=100)
    turso_init.create_tables(conn, per_request=100)
    assert turso_init.row_counts(conn) == {
        "account": 0, "api_quota_usage": 0, "jobs": 0, "pipeline_history": 0, "run_results": 0, "session": 0,
        "source_runs": 0, "spend_log": 0, "test_rotation": 0, "user": 0, "verification": 0,
    }


def test_user_has_role_and_required_profile(tmp_path):
    conn = sqlite3.connect(tmp_path / "turso.db")
    turso_init.create_tables(conn, per_request=100)
    columns = {row[1]: row[3] for row in conn.execute('PRAGMA table_info("user")')}
    assert "role" in columns
    assert columns["profile"] == 1


def test_an_older_jobs_table_gets_the_new_columns_filled(tmp_path):
    conn = sqlite3.connect(tmp_path / "turso.db")
    conn.execute("CREATE TABLE jobs (id INTEGER PRIMARY KEY, dedup_hash TEXT, profile TEXT, title TEXT, "
                 "location TEXT, remote INTEGER, description TEXT, last_seen_at TEXT)")
    conn.executemany("INSERT INTO jobs (id, title, remote, description) VALUES (?, ?, ?, ?)",
                     [(1, "Hybrid PM", 0, "x"), (2, "PM", 1, None), (3, "PM", 0, "presencial")])
    turso_init.create_tables(conn, per_request=2)
    assert conn.execute("SELECT id, has_description, work_modes FROM jobs ORDER BY id").fetchall() == [
        (1, 1, '["hybrid"]'), (2, 0, '["remote"]'), (3, 1, '["onsite"]')]
