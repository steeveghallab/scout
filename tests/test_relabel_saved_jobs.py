"""The saved jobs read again with the current rules (S75): src/storage/db.py relabel_jobs, scripts/relabel_saved_jobs.py."""

import json
import re
import sqlite3
from pathlib import Path

from storage import db
from offer.offers import dedup_hash, place_hash, profile_hash
from offer.work_mode import WORDS_FIRST, WORDS_ONLY

PLUGINS = Path(__file__).parent.parent / "src/discovery/sources/passive"
SPLIT = "Ofrecemos 2 días de teletrabajo a la semana."


def saved(conn, ext_id, source="indeed_es", title="PM", company="Acme", location="Vigo, Spain", remote=0, tags=(),
          description="Un trabajo.", **fields):
    """One row as it was saved by the rules of its day; returns its id."""
    row = {"dedup_hash": dedup_hash(title, company, source.split(", ")[0], ext_id), "profile": "SG", "source": source,
           "external_id": ext_id, "title": title, "company_name": company, "location": location, "remote": remote,
           "tags": json.dumps(list(tags)), "description": description, "stage": "Saved", "first_seen_at": "2026-10-01",
           "last_seen_at": "2026-10-02", **fields}
    row["has_description"], row["work_modes"] = db.listing_values(row)
    row.update(fields)
    return conn.execute(f"INSERT INTO jobs ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
                        list(row.values())).lastrowid


def database():
    conn = sqlite3.connect(":memory:")
    conn.executescript(db.SCHEMA)
    return conn


def rows(conn):
    conn.row_factory = sqlite3.Row
    return {r["id"]: dict(r) for r in conn.execute("SELECT * FROM jobs")}


def test_a_saved_job_is_read_again_with_the_current_rules():
    conn = database()
    hybrid = saved(conn, "1", remote=1, tags=["remote", "loose_remote"], description=SPLIT, stage="Applied", notes="call",
                   work_modes='["unknown"]')
    onsite = saved(conn, "2", remote=1, tags=["remote", "loose_remote"], description="Empleo presencial",
                   work_modes='["onsite"]')
    cloud = saved(conn, "3", source="adzuna", tags=["IT", "hybrid"], location="Barcelona (hybrid)",
                  description="La seguridad en nubes públicas, privadas e híbridas. Las mayores compañías.", work_modes='["hybrid"]')
    broken = saved(conn, "4", title="TÃ‰CNICO/A DE COMPRAS", description="decisiÃ³n")
    kept = [saved(conn, "5"), saved(conn, "6", remote=1, tags=["remote", "loose_remote"]),
            saved(conn, "7", source="infojobs_api", tags=["hybrid"], location="Vigo (hybrid)"),
            saved(conn, "8", source="ashby", remote=1, description=SPLIT, work_modes='["hybrid"]')]
    before = rows(conn)

    listed = db.relabel_jobs(conn, per_request=2, apply=False)
    assert {c["row"]["id"] for c in listed} == {hybrid, onsite, cloud, broken}
    assert rows(conn) == before

    assert db.relabel_jobs(conn, per_request=2) == listed
    after = rows(conn)
    assert after.keys() == before.keys()
    assert all(after[i] == before[i] for i in kept)
    unchanged = ("stage", "stage_updated_at", "notes", "first_seen_at", "last_seen_at", "source", "external_id")
    assert all(after[i][k] == before[i][k] for i in after for k in unchanged)

    def label(i):
        return after[i]["remote"], json.loads(after[i]["tags"]), after[i]["location"], after[i]["work_modes"]
    assert label(hybrid) == (0, ["loose_remote", "hybrid"], "Vigo, Spain (hybrid)", '["hybrid"]')
    assert label(onsite) == (0, ["loose_remote", "onsite"], "Vigo, Spain", '["onsite"]')
    assert label(cloud) == (0, ["IT"], "Barcelona", '["unknown"]')
    assert (after[broken]["title"], after[broken]["description"]) == ("TÉCNICO/A DE COMPRAS", "decisión")
    assert after[broken]["dedup_hash"] == dedup_hash("TÉCNICO/A DE COMPRAS", "Acme", "indeed_es", "4")
    assert db.relabel_jobs(conn, per_request=2) == []


def test_a_repaired_job_already_saved_again_keeps_its_own_hash():
    conn = database()
    broken = saved(conn, "1", title="TÃ‰CNICO")
    saved(conn, "1", title="TÉCNICO")
    old = rows(conn)[broken]["dedup_hash"]
    db.relabel_jobs(conn, per_request=2)
    assert rows(conn)[broken]["title"] == "TÉCNICO" and rows(conn)[broken]["dedup_hash"] == old


def test_a_profiles_own_hash_and_a_hash_apart_for_its_place_are_made_again_the_same_way():
    conn = database()
    old, new = (dedup_hash(t, "Acme", "indeed_es", "1") for t in ("TÃ‰CNICO", "TÉCNICO"))
    own = saved(conn, "1", title="TÃ‰CNICO", dedup_hash=profile_hash(old, "SG"))
    apart = saved(conn, "1", title="TÃ‰CNICO", dedup_hash=place_hash(profile_hash(old, "SG"), "Vigo, Spain"))
    db.relabel_jobs(conn, per_request=2)
    assert rows(conn)[own]["dedup_hash"] == profile_hash(new, "SG")
    assert rows(conn)[apart]["dedup_hash"] == place_hash(profile_hash(new, "SG"), "Vigo, Spain")


def _plugin_code(path):
    """A plugin's code, with the code it shares with the other website of its pair."""
    code = path.read_text(encoding="utf-8")
    shared = re.findall(r"^from fetch\.(devjobs|jobcloud) import", code, re.M)
    return "\n".join([code] + [(PLUGINS.parents[2] / "fetch" / f"{name}.py").read_text(encoding="utf-8") for name in shared])


def test_the_sources_whose_ads_words_decide_are_the_plugins_that_read_them_first():
    """ashby's work type and tecnoempleo's card come before the ad's words. jobs_ch reads them first, as jobup_ch does,
    and is not in WORDS_FIRST."""
    reads = {f.stem for f in PLUGINS.glob("*.py")
             if re.search(r"^\s+mode(?:, \w+)? = \(?_?work_mode\(", _plugin_code(f), re.M)}
    assert WORDS_FIRST | WORDS_ONLY == reads - {"ashby", "tecnoempleo", "jobs_ch"}
    assert not WORDS_FIRST & WORDS_ONLY
