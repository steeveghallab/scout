"""Send the jobs found today to Turso, each with its master record and its first-seen and last-seen dates (V13),
in packs of a few requests each (V20)."""

import importlib.util
import json
import sqlite3
from datetime import date
from pathlib import Path

from storage import db

_SPEC = importlib.util.spec_from_file_location(
    "send_jobs_to_turso", Path(__file__).parent.parent / "scripts/send_jobs_to_turso.py")
sj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(sj)

TODAY = date(2026, 10, 9)


def turso(tmp_path):
    """A local SQLite database with the tables of src/storage/db.py, as Turso holds them."""
    conn = sqlite3.connect(tmp_path / "turso.db")
    conn.executescript(db.SCHEMA)
    return conn


def job(ext_id, **fields):
    return {"source": "s", "external_id": ext_id, "dedup_hash": f"h{ext_id}", "title": f"t{ext_id}", **fields}


def write(path: Path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records), encoding="utf-8")


def rows(conn):
    return conn.execute("SELECT external_id, profile, title, remote, tags, stage, first_seen_at, last_seen_at "
                        "FROM jobs ORDER BY external_id").fetchall()


def test_only_today_jobs_sent(tmp_path):
    write(tmp_path / "jobs_master.json", [job("1"), job("2"), job("3"), job("4")])
    write(tmp_path / "jobs_2026-10-09.json", [job("1")])
    write(tmp_path / "jobs_2026-10-09_2.json", [job("2")])
    write(tmp_path / "jobs_2026-10-08.json", [job("3")])
    conn = turso(tmp_path)
    sj.send(tmp_path, "SG_test", conn, today=TODAY, per_request=100)
    assert [r[0] for r in rows(conn)] == ["1", "2"]


def test_master_record_sent(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "_now", lambda: "2026-10-09T08:00:00+00:00")
    master = job("1", dedup_hash="first", remote=None, tags=["a"], profile=None, raw_data={"x": 1})
    write(tmp_path / "jobs_master.json", [master, {**job("2"), "dedup_hash": None}])
    write(tmp_path / "jobs_2026-10-09.json", [job("1", dedup_hash="again", title="new"), job("2"), job("9")])
    conn = turso(tmp_path)
    counts = sj.send(tmp_path, "SG_test", conn, today=TODAY, per_request=100)
    assert rows(conn) == [("1", "SG_test", "t1", 0, '["a"]', "Saved",
                           "2026-10-09T08:00:00+00:00", "2026-10-09T08:00:00+00:00")]
    assert counts == {"inserted": 1, "updated": 0, "no dedup_hash": 1, "not in master": 1}


def test_a_saved_job_has_its_description_flag_and_work_modes(tmp_path):
    write(tmp_path / "jobs_master.json", [
        job("1", remote=True, location="Madrid (on-site)", description="Puesto HÍBRIDO de nóminas"),
        job("2", description="hybridization of teams"), job("3", description="")])
    write(tmp_path / "jobs_2026-10-09.json", [job("1", location="Madrid (on-site)"), job("2"), job("3")])
    conn = turso(tmp_path)
    sj.send(tmp_path, "SG_test", conn, today=TODAY, per_request=100)
    assert conn.execute("SELECT external_id, has_description, work_modes FROM jobs ORDER BY external_id").fetchall() \
        == [("1", 1, '["hybrid"]'), ("2", 1, '["unknown"]'), ("3", 0, '["unknown"]')]


def test_a_job_seen_again_keeps_its_first_seen_date_and_stage(tmp_path, monkeypatch):
    write(tmp_path / "jobs_master.json", [job("1")])
    write(tmp_path / "jobs_2026-10-09.json", [job("1")])
    write(tmp_path / "jobs_2026-10-10.json", [job("1")])
    conn = turso(tmp_path)
    monkeypatch.setattr(db, "_now", lambda: "2026-10-09T08:00:00+00:00")
    sj.send(tmp_path, "SG_test", conn, today=TODAY, per_request=100)
    conn.execute("UPDATE jobs SET stage = 'Applied'")
    monkeypatch.setattr(db, "_now", lambda: "2026-10-10T08:00:00+00:00")
    counts = sj.send(tmp_path, "SG_test", conn, today=date(2026, 10, 10), per_request=100)
    assert counts["updated"] == 1 and counts["inserted"] == 0
    assert rows(conn)[0][5:] == ("Applied", "2026-10-09T08:00:00+00:00", "2026-10-10T08:00:00+00:00")



class Counted:
    """A connection that counts the statements sent to the database."""

    def __init__(self, conn):
        self.conn, self.statements = conn, 0

    def execute(self, *args):
        self.statements += 1
        return self.conn.execute(*args)

    def commit(self):
        self.conn.commit()


def test_jobs_saved_in_packs(tmp_path):
    jobs = [job(str(i)) for i in range(250)]
    write(tmp_path / "jobs_master.json", jobs)
    write(tmp_path / "jobs_2026-10-09.json", jobs[:50])
    conn = turso(tmp_path)
    sj.send(tmp_path, "SG_test", conn, today=TODAY, per_request=100)
    write(tmp_path / "jobs_2026-10-09.json", jobs)
    counted = Counted(conn)
    counts = sj.send(tmp_path, "SG_test", counted, today=TODAY, per_request=100)
    assert counted.statements == 6
    assert counts["inserted"] == 200 and counts["updated"] == 50
    assert len(rows(conn)) == 250


def test_same_dedup_hash_twice_counts_one_inserted_one_updated(tmp_path):
    write(tmp_path / "jobs_master.json", [job("1", dedup_hash="same"), job("2", dedup_hash="same")])
    write(tmp_path / "jobs_2026-10-09.json", [job("1"), job("2")])
    conn = turso(tmp_path)
    counts = sj.send(tmp_path, "SG_test", conn, today=TODAY, per_request=100)
    assert counts["inserted"] == 1 and counts["updated"] == 1
    assert [r[:3] for r in rows(conn)] == [("2", "SG_test", "t2")]


def test_the_database_printed_is_the_one_the_run_uses(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "p"
    folder.mkdir()
    (folder / "jobs_master.json").write_text("[]", encoding="utf-8")
    monkeypatch.setenv("SCOUT_TURSO_DATABASE", "prod")
    monkeypatch.setattr(sj, "load_config", lambda: {"turso": {"database": "test", "jobs_per_request": 50},
                                                   "profiles": {"p": {}}})
    monkeypatch.setattr(sj, "raw_jobs_dir", lambda profile: folder)
    monkeypatch.setattr(sj.turso_db, "connect", lambda config: turso(tmp_path))
    monkeypatch.setattr(sj.sys, "argv", ["send_jobs_to_turso.py", "--profile", "p"])
    monkeypatch.setattr(sj, "add_profile_argument", lambda parser, help_text: parser.add_argument("--profile"))
    sj.main()
    assert "Turso database: prod" in capsys.readouterr().out


def test_a_job_found_in_another_place_is_sent_as_its_own_row(tmp_path):
    """The master holds the same source and id in two places, each a job of its own: today's sighting sends the one
    of its place."""
    write(tmp_path / "jobs_master.json", [job("1", location="Barcelona", dedup_hash="h1-barcelona"),
                                          job("1", location="Madrid")])
    write(tmp_path / "jobs_2026-10-09.json", [job("1", location="Barcelona")])
    conn = turso(tmp_path)
    sj.send(tmp_path, "SG_test", conn, today=TODAY, per_request=100)
    assert conn.execute("SELECT dedup_hash, location FROM jobs").fetchall() == [("h1-barcelona", "Barcelona")]


def run_main(tmp_path, monkeypatch, profile, records=(), *flags):
    """send_jobs_to_turso.py run for profile "p" with `records` as today's jobs; the database it wrote."""
    write(tmp_path / "jobs_master.json", list(records))
    write(tmp_path / f"jobs_{date.today().isoformat()}.json", list(records))
    monkeypatch.setattr(sj, "load_config", lambda: {"turso": {"database": "test", "jobs_per_request": 2},
                                                   "search_check": {"general_words": []},
                                                   "profiles": {"p": profile}})
    monkeypatch.setattr(sj, "raw_jobs_dir", lambda profile: tmp_path)
    monkeypatch.setattr(sj.turso_db, "connect", lambda config: turso(tmp_path))
    monkeypatch.setattr(sj, "add_profile_argument", lambda parser, help_text: parser.add_argument("--profile"))
    monkeypatch.setattr(sj.sys, "argv", ["send_jobs_to_turso.py", "--profile", "p", *flags])
    sj.main()
    return turso(tmp_path)


def checks(conn):
    return {row[0]: row[1:] for row in conn.execute(
        "SELECT external_id, subject, reasons, picked_at FROM job_checks JOIN jobs ON jobs.id = job_id")}


BARCELONA = {"locations": ["Barcelona, Spain"], "nearby_km": 30, "check_places": True}
NOT_FOUND = '["its place is not found"]'


def test_a_doubtful_job_is_saved_with_its_reasons(tmp_path, monkeypatch, capsys):
    """One row per doubtful job of the first run, whenever it was saved; sent again: the same date, its reasons
    refreshed; no longer doubtful: no row; --show-only writes nothing."""
    old = job("old", location="Spain")
    run_main(tmp_path, monkeypatch, {**BARCELONA, "check_places": False}, [old])
    assert checks(turso(tmp_path)) == {}
    doubtful, fixed, fine = job("1", location="Spain"), job("2", location="Spain"), job("3", location="Barcelona, Spain")
    run_main(tmp_path, monkeypatch, BARCELONA, [], "--show-only")
    assert "Doubtful jobs: 1" in capsys.readouterr().out and checks(turso(tmp_path)) == {}

    first = checks(run_main(tmp_path, monkeypatch, BARCELONA, [doubtful, fixed, fine]))
    assert {k: v[:2] for k, v in first.items()} == {k: ("place", NOT_FOUND) for k in ("old", "1", "2")}
    assert "Doubtful jobs: 3" in capsys.readouterr().out

    conn = turso(tmp_path)
    conn.execute("UPDATE job_checks SET reasons = '[]'")
    conn.commit()
    again = checks(run_main(tmp_path, monkeypatch, BARCELONA, [doubtful, {**fixed, "location": "Barcelona, Spain"}, fine]))
    assert again == {"1": first["1"], "old": ("place", "[]", first["old"][2])}


def test_a_job_merged_into_another_leaves_no_check(tmp_path, monkeypatch):
    ad = "Gestionar las nóminas y los contratos del equipo de la oficina, atender llamadas y archivar documentos."
    same = {"title": "Recepcionista", "company_name": "Hotel", "location": "Spain", "description": ad}
    run_main(tmp_path, monkeypatch, BARCELONA, [job("1", **same)])
    conn = run_main(tmp_path, monkeypatch, BARCELONA, [job("2", **{**same, "source": "t"})])
    assert list(checks(conn)) == ["1"]
    assert conn.execute("SELECT COUNT(*) FROM job_checks").fetchone()[0] == 1


def test_the_place_check_uses_the_search_saved_in_turso(tmp_path, monkeypatch):
    conn = turso(tmp_path)
    conn.execute("INSERT INTO profile_search (profile, keywords, locations, nearby_km, languages) VALUES "
                 "('p', '[]', '[\"Barcelonaa, Spain\", \"Barcelona, Spain\"]', 30, '[]')")
    conn.commit()
    conn = run_main(tmp_path, monkeypatch, {**BARCELONA, "locations": ["Nowhere, Spain"]}, [job("1", location="Spain")])
    assert list(checks(conn)) == ["1"]
