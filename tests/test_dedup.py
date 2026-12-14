"""One job per offer (S66): the records of the same offer found by several sources are one job in jobs_master.json,
holding every source; in Turso its source names them all."""

import importlib.util
import json
import sqlite3
from datetime import date
from pathlib import Path

import db


def _script(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parent.parent / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cj = _script("consolidate_jobs")
sj = _script("send_jobs_to_turso")

TODAY = date(2026, 12, 14)


def job(source, ext_id, title="Senior Revenue Ops", company="Alan", location="Remote", found="2026-12-10", **fields):
    return {"source": source, "external_id": ext_id, "dedup_hash": f"{source}-{ext_id}", "title": title,
            "company_name": company, "location": location, "date_found": found, "url": f"https://{source}/{ext_id}",
            "raw_data": {"id": ext_id}, **fields}


def master_of(tmp_path, *days):
    """jobs_master.json after the daily files `days` ([(day, records)]) are consolidated."""
    for day, records in days:
        (tmp_path / f"jobs_{day}.json").write_text(json.dumps(records), encoding="utf-8")
    cj.consolidate(tmp_path, TODAY)
    return json.loads((tmp_path / "jobs_master.json").read_text(encoding="utf-8"))


def test_same_title_and_company_from_two_sources_with_their_own_ids_give_one_job_holding_both_sources(tmp_path):
    master = master_of(tmp_path, ("2026-12-10", [job("arbeitnow", "a1"), job("ashby", "b7", found="2026-12-11")]))
    assert len(master) == 1
    assert master[0]["source"] == "arbeitnow"
    assert master[0]["sources"] == ["arbeitnow", "ashby"]
    other = master[0]["also_found"][0]
    assert (other["source"], other["external_id"], other["url"], other["raw_data"]) == (
        "ashby", "b7", "https://ashby/b7", {"id": "b7"})


def test_a_job_merged_stays_one_job_on_the_next_merge_its_first_finder_first(tmp_path):
    master_of(tmp_path, ("2026-12-10", [job("ashby", "b7", found="2026-12-11"), job("arbeitnow", "a1")]))
    master = master_of(tmp_path, ("2026-12-12", [job("ashby", "b7", found="2026-12-12")]))
    assert [(j["source"], j["sources"]) for j in master] == [("arbeitnow", ["arbeitnow", "ashby"])]


def test_its_latest_publication_date_wins(tmp_path):
    master = master_of(tmp_path, ("2026-12-10", [job("arbeitnow", "a1", date_posted="2026-12-01"),
                                                 job("ashby", "b7", date_posted="2026-12-05")]))
    assert master[0]["date_posted"] == "2026-12-05"


def test_two_ids_of_one_source_stay_two_jobs(tmp_path):
    assert len(master_of(tmp_path, ("2026-12-10", [job("adzuna", "1"), job("adzuna", "2")]))) == 2


def test_a_source_listing_the_title_twice_merges_none_of_its_records(tmp_path):
    records = [job("greenhouse", "1", location="Remote, Germany"), job("greenhouse", "2", location="Remote, Canada"),
               job("arbeitnow", "9")]
    assert len(master_of(tmp_path, ("2026-12-10", records))) == 3


def test_a_job_with_no_company_name_is_never_merged(tmp_path):
    records = [job("tecnoempleo", "1", company=""), job("landing_jobs", "2", company=None)]
    assert len(master_of(tmp_path, ("2026-12-10", records))) == 2


def test_places_in_countries_none_shared_stay_two_jobs(tmp_path):
    records = [job("weworkremotely", "1", location="United States"), job("jobspresso", "2", location="Canada")]
    assert len(master_of(tmp_path, ("2026-12-10", records))) == 2


def test_a_place_naming_no_country_or_the_whole_world_fits_any_place(tmp_path):
    records = [job("arbeitnow", "1", location="Remote"), job("greenhouse", "2", location="Remote, Canada"),
               job("nodesk", "3", location="Worldwide")]
    assert len(master_of(tmp_path, ("2026-12-10", records))) == 1


def test_turso_gets_one_row_its_source_naming_every_source(tmp_path):
    master_of(tmp_path, ("2026-12-14", [job("arbeitnow", "a1"), job("ashby", "b7")]))
    conn = sqlite3.connect(tmp_path / "turso.db")
    conn.executescript(db.SCHEMA)
    counts = sj.send(tmp_path, "SG", conn, TODAY, 10)
    assert counts["inserted"] == 1 and counts["not in master"] == 0
    assert conn.execute("SELECT source, external_id FROM jobs").fetchall() == [("arbeitnow, ashby", "a1")]


def test_a_job_page_saved_under_another_source_of_the_job_is_reused(source, tmp_path):
    master = tmp_path / "jobs_master.json"
    master.write_text(json.dumps([{**job("arbeitnow", "a1", description="Saved text"),
                                   "sources": ["arbeitnow", "ashby"],
                                   "also_found": [job("ashby", "b7", description="Ashby text")]}]), encoding="utf-8")
    source.config["known_jobs_files"] = [str(master)]
    assert source._known_description("https://ashby/b7") == "Ashby text"


AD = "We are looking for a Senior Revenue Ops to join our team in Barcelona and build our sales tools. " * 5


def test_the_same_ad_put_online_again_by_one_source_is_one_job_with_its_latest_date(tmp_path):
    records = [job("adzuna", "1", location="Barcelona, Spain", description=AD, date_posted="2026-12-01"),
               job("adzuna", "2", location="Barcelona, Spain", description=AD.replace("tools.", "tools!") + " Apply now",
                   date_posted="2026-12-08", found="2026-12-11")]
    master = master_of(tmp_path, ("2026-12-10", records))
    assert [(j["sources"], j["date_posted"], len(j["also_found"])) for j in master] == [(["adzuna"], "2026-12-08", 1)]


def test_the_same_ad_in_two_cities_is_two_jobs(tmp_path):
    records = [job("adzuna", "1", location="Barcelona, Spain", description=AD),
               job("adzuna", "2", location="Madrid, Spain", description=AD)]
    assert len(master_of(tmp_path, ("2026-12-10", records))) == 2


def test_two_sources_with_two_cities_are_two_jobs(tmp_path):
    records = [job("arbeitnow", "1", location="Barcelona, Spain"), job("ashby", "2", location="Madrid, Spain")]
    assert len(master_of(tmp_path, ("2026-12-10", records))) == 2


def test_two_different_ads_of_one_source_stay_two_jobs(tmp_path):
    records = [job("adzuna", "1", location="Barcelona, Spain", description=AD),
               job("adzuna", "2", location="Barcelona, Spain", description="Another team, another job entirely. " * 20)]
    assert len(master_of(tmp_path, ("2026-12-10", records))) == 2


def test_one_ad_listed_for_one_city_and_for_a_list_holding_it_on_two_sources_is_one_job(tmp_path):
    records = [job("ashby", "p", location="Barcelona, Spain", description=AD),
               job("ashby", "all", location="Madrid, Spain; Barcelona, Spain", description=AD + " #LI-DNP"),
               job("arbeitnow", "a", location="Madrid, Spain; Barcelona, Spain", description=AD.replace(",", ""))]
    master = master_of(tmp_path, ("2026-12-10", records))
    assert [sorted(j["sources"]) for j in master] == [["arbeitnow", "ashby"]]
    assert len(master[0]["also_found"]) == 2
