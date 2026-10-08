"""scripts/migrate_to_convex.py — one JSONL file per table for Convex: a NULL is a missing field, remote 0/1 is
false/true, the SQLite id is dropped, a line separator inside a text stays on its line; a row in pipeline_history
stops the export."""

import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest

import db

spec = importlib.util.spec_from_file_location("migrate_to_convex", Path(__file__).parent.parent / "scripts" / "migrate_to_convex.py")
mc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mc)


def make_db(path):
    conn = sqlite3.connect(path)
    db.init_schema(conn)
    conn.execute("INSERT INTO jobs (dedup_hash, title, remote, salary_min, first_seen_at, last_seen_at) "
                 "VALUES ('h1', ?, 1, NULL, '2026-10-01', '2026-10-02')", ("Analyst Ops",))
    conn.commit()
    return conn


def test_job_line(tmp_path):
    make_db(tmp_path / "scout.db").close()
    counts = mc.export(tmp_path / "scout.db", tmp_path / "out")
    text = (tmp_path / "out" / "jobs.jsonl").read_text(encoding="utf-8")
    assert counts["jobs"] == 1 and text.count("\n") == 1 and " " not in text
    assert json.loads(text) == {"dedup_hash": "h1", "title": "Analyst Ops", "remote": True, "stage": "Saved",
                                "first_seen_at": "2026-10-01", "last_seen_at": "2026-10-02"}
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [f"{t}.jsonl" for t in sorted(mc.TABLES)]


def test_pipeline_history_stops(tmp_path):
    conn = make_db(tmp_path / "scout.db")
    conn.execute("INSERT INTO pipeline_history (job_id, to_stage, changed_at) VALUES (1, 'Applied', '2026-10-03')")
    conn.commit()
    conn.close()
    with pytest.raises(SystemExit, match="pipeline_history"):
        mc.export(tmp_path / "scout.db", tmp_path / "out")
    assert not (tmp_path / "out").exists()
