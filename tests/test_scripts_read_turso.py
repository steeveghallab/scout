"""query_jobs.py and quota_status.py read Turso (V18.2)."""

import importlib.util
import sqlite3
import sys
from pathlib import Path

import db
import turso_db

ROOT = Path(__file__).parent.parent


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def use_temp_dbs(tmp_path, monkeypatch):
    """Turso as a local SQLite path holding one job of SG_test and one Adzuna count."""
    path = tmp_path / "turso.db"
    conn = sqlite3.connect(path)
    conn.executescript(db.SCHEMA)
    db.upsert_job(conn, {"dedup_hash": "h1", "profile": "SG_test", "source": "reed", "external_id": "1",
                         "title": "Turso job", "company_name": "Acme", "date_found": "2026-11-20"})
    db.record_api_call(conn, "adzuna", "daily", "2026-11-20", 2, 250)
    conn.close()

    def connect(*_args, **_kwargs):
        c = sqlite3.connect(path)
        c.row_factory = sqlite3.Row
        return c
    monkeypatch.setattr(turso_db, "connect", connect)
    return path


def test_query_jobs_reads_turso(tmp_path, monkeypatch, capsys):
    use_temp_dbs(tmp_path, monkeypatch)
    monkeypatch.setattr(sys, "argv", ["query_jobs.py", "--profile", "SG_test"])
    load_script("query_jobs").main()
    assert "Turso job" in capsys.readouterr().out


def test_quota_status_reads_turso(tmp_path, monkeypatch, capsys):
    use_temp_dbs(tmp_path, monkeypatch)
    load_script("quota_status").main()
    out = capsys.readouterr().out
    assert "adzuna" in out and "2026-11-20" in out
