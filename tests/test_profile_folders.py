import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import pytest

import db
import paths
import turso_db


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parent.parent / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_each_profile_has_its_own_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "RAW_JOBS_ROOT", tmp_path)
    assert paths.raw_jobs_dir("SG") == tmp_path / "SG"
    assert paths.raw_jobs_dir("colombiana") == tmp_path / "colombiana"
    assert paths.raw_jobs_dir("a b/c") == tmp_path / "a_b_c"          # safe in a file name


def test_the_database_loader_tags_old_jobs_with_the_given_profile(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "RAW_JOBS_ROOT", tmp_path / "raw")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    folder = paths.raw_jobs_dir("SG")
    folder.mkdir(parents=True)
    old = {"dedup_hash": "h1", "source": "reed", "external_id": "1", "title": "x"}          # no profile field
    tagged = {"dedup_hash": "h2", "source": "reed", "external_id": "2", "title": "y", "profile": "SG"}
    (folder / "jobs_master.json").write_text(json.dumps([old, tagged]), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["build_jobs_db.py", "--profile", "SG"])
    load_script("build_jobs_db").main()
    rows = db.get_connection().execute("SELECT profile, COUNT(*) FROM jobs GROUP BY profile").fetchall()
    assert [tuple(r) for r in rows] == [("SG", 2)]


def test_the_loader_reads_only_the_profiles_own_master(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "RAW_JOBS_ROOT", tmp_path / "raw")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    for name, h in (("SG", "h1"), ("colombiana", "h2")):
        folder = paths.raw_jobs_dir(name)
        folder.mkdir(parents=True)
        (folder / "jobs_master.json").write_text(json.dumps(
            [{"dedup_hash": h, "source": "reed", "external_id": h, "title": name, "profile": name}]), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["build_jobs_db.py", "--profile", "colombiana"])
    load_script("build_jobs_db").main()
    rows = db.get_connection().execute("SELECT profile FROM jobs").fetchall()
    assert [r[0] for r in rows] == ["colombiana"]                    # SG's master was not read


@pytest.mark.parametrize("script", ["consolidate_jobs", "build_jobs_db", "query_jobs", "export_jobs_xlsx"])
def test_a_run_without_a_profile_is_refused(monkeypatch, script):
    monkeypatch.setattr(sys, "argv", [script + ".py"])
    try:
        mod = load_script(script)
    except ModuleNotFoundError:          # export_jobs_xlsx needs openpyxl, which is optional
        pytest.skip("openpyxl not installed")
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 2


def test_query_lists_only_the_asked_profile(monkeypatch, tmp_path, capsys):
    conn = sqlite3.connect(tmp_path / "t.db")
    conn.executescript(db.SCHEMA)
    conn.row_factory = sqlite3.Row
    monkeypatch.setattr(turso_db, "connect", lambda *_a, **_k: conn)
    for h, prof in (("h1", "SG"), ("h2", "colombiana")):
        db.upsert_job(conn, {"dedup_hash": h, "profile": prof, "source": "reed", "external_id": h,
                             "title": f"job of {prof}", "date_found": "2026-09-26"})
    conn.commit()
    monkeypatch.setattr(sys, "argv", ["query_jobs.py", "--profile", "colombiana"])
    load_script("query_jobs").main()
    out = capsys.readouterr().out
    assert "job of colombiana" in out and "job of SG" not in out


def test_a_missing_profile_lists_the_profiles_that_exist(monkeypatch, capsys):
    import argparse
    import config
    monkeypatch.setattr(config, "load_config", lambda path=None: {"profiles": {"SG": {}, "colombiana": {}}})
    parser = argparse.ArgumentParser(prog="run_jobs.py")
    config.add_profile_argument(parser)
    with pytest.raises(SystemExit) as exc:
        parser.parse_args([])
    err = capsys.readouterr().err
    assert exc.value.code == 2
    assert "Available profiles: SG, colombiana" in err and "python scripts/run_jobs.py --profile SG" in err


def test_an_unknown_profile_is_refused_with_the_list(monkeypatch, capsys):
    import argparse
    import config
    monkeypatch.setattr(config, "load_config", lambda path=None: {"profiles": {"SG": {}, "colombiana": {}}})
    parser = argparse.ArgumentParser(prog="query_jobs.py")
    config.add_profile_argument(parser)
    with pytest.raises(SystemExit):
        parser.parse_args(["--profile", "colombina"])
    assert "'colombina' is not a profile. Available profiles: SG, colombiana" in capsys.readouterr().err
    assert config.add_profile_argument and parser.parse_args(["--profile", "SG"]).profile == "SG"
