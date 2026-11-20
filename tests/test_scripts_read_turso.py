"""query_jobs.py, set_job_stage.py, generate_viewer.py and quota_status.py read and write Turso (V18.2)."""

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
    """data/scout.db and Turso as two local SQLite paths; Turso holds one job of SG_test and one Adzuna count."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "scout.db")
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
    assert not (tmp_path / "scout.db").exists()


def test_set_job_stage_writes_turso(tmp_path, monkeypatch):
    path = use_temp_dbs(tmp_path, monkeypatch)
    monkeypatch.setattr(sys, "argv", ["set_job_stage.py", "1", "Applied"])
    load_script("set_job_stage").main()
    conn = sqlite3.connect(path)
    assert conn.execute("SELECT stage FROM jobs WHERE id = 1").fetchone()[0] == "Applied"
    assert conn.execute("SELECT from_stage, to_stage FROM pipeline_history").fetchall() == [("Saved", "Applied")]
    assert not (tmp_path / "scout.db").exists()


def test_viewer_reads_turso(tmp_path, monkeypatch):
    use_temp_dbs(tmp_path, monkeypatch)
    mod = load_script("generate_viewer")
    monkeypatch.setattr(mod, "load_config", lambda: {"profiles": {"SG_test": {}}})
    monkeypatch.setattr(mod, "VIEWER_DIR", tmp_path / "viewer")
    (tmp_path / "template.html").write_text("<script>const JOBS = __JOBS_DATA__;</script>", encoding="utf-8")
    monkeypatch.setattr(mod, "TEMPLATE_PATH", tmp_path / "template.html")
    monkeypatch.setattr(sys, "argv", ["generate_viewer.py", "--profile", "SG_test"])
    mod.main()
    assert "Turso job" in (tmp_path / "viewer" / "scout_viewer_SG_test.html").read_text(encoding="utf-8")
    assert not (tmp_path / "scout.db").exists()


def test_quota_status_reads_turso(tmp_path, monkeypatch, capsys):
    use_temp_dbs(tmp_path, monkeypatch)
    load_script("quota_status").main()
    out = capsys.readouterr().out
    assert "adzuna" in out and "2026-11-20" in out
    assert not (tmp_path / "scout.db").exists()
