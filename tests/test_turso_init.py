"""Tests for scripts/turso_init.py: the tables of src/db.py, created empty."""

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

import turso_init  # noqa: E402


def test_creates_all_tables_empty(tmp_path):
    conn = sqlite3.connect(tmp_path / "turso.db")
    turso_init.create_tables(conn)
    turso_init.create_tables(conn)
    assert turso_init.row_counts(conn) == {
        "api_quota_usage": 0, "jobs": 0, "pipeline_history": 0, "source_runs": 0, "spend_log": 0,
        "test_rotation": 0,
    }
