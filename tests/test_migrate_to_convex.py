"""scripts/migrate_to_convex.py — one JSONL file per table for Convex: a NULL is a missing field, remote 0/1 is
false/true, the SQLite id is dropped, a line separator inside a text stays on its line; a row in pipeline_history
stops the export. Each file is imported with --replace, then each profile's and table's count is compared with Convex's;
CONVEX_DEPLOY_KEY set stops it before any import."""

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


def fake_convex(monkeypatch, remote):
    """Replace the Convex CLI: record each call, answer migration:counts with `remote`."""
    calls = []

    def npx(args, capture=False):
        calls.append(args)
        return json.dumps(remote) if args[0] == "run" else ""

    monkeypatch.setattr(mc, "npx", npx)
    monkeypatch.delenv("CONVEX_DEPLOY_KEY", raising=False)
    return calls


def test_counts_ok(tmp_path, monkeypatch, capsys):
    make_db(tmp_path / "scout.db").close()
    calls = fake_convex(monkeypatch, {"jobs": {"no profile": 1}, "pipeline_history": 0, "api_quota_usage": 0,
                                      "source_runs": 0, "spend_log": 0})
    assert mc.migrate(tmp_path / "scout.db") == 0
    imports = [c for c in calls if c[0] == "import"]
    assert [c[:5] for c in imports] == [["import", "--table", t, "--replace", "-y"] for t in mc.TABLES]
    assert [Path(c[5]).name for c in imports] == [f"{t}.jsonl" for t in mc.TABLES]
    assert calls[-1] == ["run", "migration:counts"]
    lines = [line for line in capsys.readouterr().out.splitlines() if line.endswith(("OK", "MISMATCH"))]
    assert len(lines) == 5 and all(line.endswith("OK") for line in lines)


def test_counts_mismatch(tmp_path, monkeypatch, capsys):
    make_db(tmp_path / "scout.db").close()
    fake_convex(monkeypatch, {"jobs": {"no profile": 2, "SG": 1}, "pipeline_history": 0, "api_quota_usage": 0,
                              "source_runs": 0})
    mc.migrate(tmp_path / "scout.db")
    out = capsys.readouterr().out
    assert "jobs no profile: scout.db 1, Convex 2  MISMATCH" in out
    assert "jobs SG: scout.db -, Convex 1  MISMATCH" in out
    assert "spend_log: scout.db 0, Convex -  MISMATCH" in out
    assert "source_runs: scout.db 0, Convex 0  OK" in out


def test_deploy_key_stops(tmp_path, monkeypatch):
    make_db(tmp_path / "scout.db").close()
    calls = fake_convex(monkeypatch, {})
    monkeypatch.setenv("CONVEX_DEPLOY_KEY", "prod:x")
    with pytest.raises(SystemExit, match="CONVEX_DEPLOY_KEY"):
        mc.migrate(tmp_path / "scout.db")
    assert calls == []
