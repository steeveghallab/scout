"""query_jobs.py and quota_status.py read Turso (V18.2)."""

import importlib.util
import io
import sqlite3
import sys
from pathlib import Path

from storage import db
from storage import turso_db

ROOT = Path(__file__).parent.parent


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def use_temp_dbs(tmp_path, monkeypatch):
    """Turso as a local SQLite path holding one job of SG_test and one Adzuna count."""
    path = tmp_path / "turso.db"
    conn = sqlite3.connect(path)
    conn.executescript(db.SCHEMA)
    db.upsert_jobs(conn, [{"dedup_hash": "h1", "profile": "SG_test", "source": "reed", "external_id": "1",
                           "title": "Turso job", "company_name": "Acme", "date_found": "2026-11-20"}], 1)
    db.record_api_call(conn, "adzuna", "daily", "2026-11-20", 2, 250)
    conn.commit()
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


def test_quota_status_adds_up_every_database(tmp_path, monkeypatch, capsys):
    """P533: before, quota_status showed only the calls of the database the run uses."""
    paths = {target: tmp_path / f"{target}.db" for target in turso_db.DATABASES}
    for calls, path in zip((2, 3), paths.values()):
        conn = sqlite3.connect(path)
        conn.executescript(db.SCHEMA)
        db.record_api_call(conn, "adzuna", "daily", "2026-11-20", calls, 80)
        conn.commit()
        conn.close()

    def connect(config=None, target=None):
        c = sqlite3.connect(paths[target or "test"])
        c.row_factory = sqlite3.Row
        return c
    monkeypatch.setattr(turso_db, "connect", connect)
    load_script("quota_status").main()
    row = next(line for line in capsys.readouterr().out.splitlines() if "2026-11-20" in line)
    assert row.split()[2] == "5"


def test_quota_status_prints_warning_on_cp1252_console(tmp_path, monkeypatch):
    """P534: a period over 80% of its limit stopped quota_status on a cp1252 console."""
    path = tmp_path / "turso.db"
    conn = sqlite3.connect(path)
    conn.executescript(db.SCHEMA)
    db.record_api_call(conn, "adzuna", "daily", "2026-11-20", 90, 100)
    conn.commit()
    conn.close()

    def connect(*_args, **_kwargs):
        c = sqlite3.connect(path)
        c.row_factory = sqlite3.Row
        return c
    monkeypatch.setattr(turso_db, "connect", connect)
    monkeypatch.setattr(turso_db, "DATABASES", ("test",))
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", console)
    load_script("quota_status").main()
    console.flush()
    out = console.buffer.getvalue().decode(console.encoding)
    assert "2026-11-20" in out and "⚠" in out
