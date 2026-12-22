import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "consolidate_jobs", Path(__file__).parent.parent / "scripts/consolidate_jobs.py")
cj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(cj)

TODAY = date(2026, 9, 24)


def job(source, ext_id, found="2026-09-20"):
    return {"source": source, "external_id": ext_id, "title": f"{source}-{ext_id}", "date_found": found}


def write(path: Path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records), encoding="utf-8")


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def keys(records):
    return {(r["source"], r["external_id"]) for r in records}


def test_merge_adds_to_existing_master_and_archives_old_files(tmp_path):
    write(tmp_path / "jobs_master.json", [job("a", 1)])
    write(tmp_path / "jobs_2026-09-20.json", [job("a", 1), job("b", 2)])
    write(tmp_path / "jobs_2026-09-24.json", [job("c", 3, "2026-09-24")])

    r = cj.consolidate(tmp_path, TODAY)

    assert keys(read(tmp_path / "jobs_master.json")) == {("a", 1), ("b", 2), ("c", 3)}
    assert r["duplicates"] == 1
    assert (tmp_path / "archived" / "2026-09-20" / "jobs_2026-09-20.json").exists()
    assert not (tmp_path / "jobs_2026-09-20.json").exists()
    assert (tmp_path / "jobs_2026-09-24.json").exists()  # today's file stays


def test_second_merge_same_day_keeps_history(tmp_path):
    write(tmp_path / "jobs_master.json", [job("a", 1)])
    write(tmp_path / "jobs_2026-09-20.json", [job("b", 2)])
    write(tmp_path / "jobs_2026-09-24.json", [job("c", 3, "2026-09-24")])
    cj.consolidate(tmp_path, TODAY)

    r = cj.consolidate(tmp_path, TODAY)

    assert keys(read(tmp_path / "jobs_master.json")) == {("a", 1), ("b", 2), ("c", 3)}
    assert r["archived"] == []


def test_earliest_sighting_wins(tmp_path):
    write(tmp_path / "jobs_master.json", [job("a", 1, "2026-09-10")])
    write(tmp_path / "jobs_2026-09-20.json", [job("a", 1, "2026-09-20")])

    cj.consolidate(tmp_path, TODAY)

    assert read(tmp_path / "jobs_master.json")[0]["date_found"] == "2026-09-10"


@pytest.mark.parametrize("saved, seen_later, expected", [
    ("2026-09-10", "2026-09-28", "2026-09-28"),   # re-published / refreshed: the later date wins
    ("2026-09-28", "2026-09-10", "2026-09-28"),   # an older date never replaces a later one
    (None, "2026-09-15", "2026-09-15"),           # a date seen later fills a missing one
    ("2026-09-10", None, "2026-09-10"),           # a later sighting without a date changes nothing
])
def test_the_latest_publication_date_wins(tmp_path, saved, seen_later, expected):
    write(tmp_path / "jobs_master.json", [{**job("a", 1, "2026-09-10"), "date_posted": saved}])
    write(tmp_path / "jobs_2026-09-20.json", [{**job("a", 1, "2026-09-20"), "date_posted": seen_later}])

    cj.consolidate(tmp_path, TODAY)

    master = read(tmp_path / "jobs_master.json")[0]
    assert master["date_posted"] == expected
    assert master["date_found"] == "2026-09-10"   # the first sighting's date_found stays
    # only a date that moved forward means re-published (filling a missing date does not)
    assert ("republished" in (master.get("tags") or [])) == bool(saved and expected != saved)


def test_republished_tag_is_added_once(tmp_path):
    write(tmp_path / "jobs_master.json", [{**job("a", 1), "date_posted": "2026-09-01", "tags": ["hybrid"]}])
    write(tmp_path / "jobs_2026-09-20.json", [{**job("a", 1), "date_posted": "2026-09-15", "tags": ["hybrid"]}])
    write(tmp_path / "jobs_2026-09-21.json", [{**job("a", 1), "date_posted": "2026-09-19", "tags": ["hybrid"]}])

    cj.consolidate(tmp_path, TODAY)

    master = read(tmp_path / "jobs_master.json")[0]
    assert master["date_posted"] == "2026-09-19"
    assert master["tags"] == ["hybrid", "republished"]


def test_todays_file_is_archived_the_next_day(tmp_path):
    write(tmp_path / "jobs_2026-09-24.json", [job("c", 3, "2026-09-24")])
    cj.consolidate(tmp_path, TODAY)

    cj.consolidate(tmp_path, date(2026, 9, 25))

    assert (tmp_path / "archived" / "2026-09-24" / "jobs_2026-09-24.json").exists()
    assert keys(read(tmp_path / "jobs_master.json")) == {("c", 3)}


def test_archive_never_overwrites_a_different_file(tmp_path):
    write(tmp_path / "archived" / "2026-09-20" / "jobs_2026-09-20.json", [job("x", 9)])
    write(tmp_path / "jobs_2026-09-20.json", [job("b", 2)])

    cj.consolidate(tmp_path, TODAY)

    folder = tmp_path / "archived" / "2026-09-20"
    assert keys(read(folder / "jobs_2026-09-20.json")) == {("x", 9)}
    assert keys(read(folder / "jobs_2026-09-20_2.json")) == {("b", 2)}


def test_baseline_keeps_master_only_jobs_for_rebuild(tmp_path):
    # "old" exists only in the master — its daily file is long gone.
    write(tmp_path / "jobs_master.json", [job("old", 0)])
    write(tmp_path / "jobs_2026-09-20.json", [job("b", 2)])
    r = cj.consolidate(tmp_path, TODAY)
    assert r["baseline_saved"] == 1

    cj.consolidate(tmp_path, TODAY, rebuild=True)

    assert keys(read(tmp_path / "jobs_master.json")) == {("old", 0), ("b", 2)}


def test_rebuild_refuses_to_shrink_the_master(tmp_path):
    write(tmp_path / "archived" / cj.BASELINE_NAME, [])
    write(tmp_path / "jobs_master.json", [job("a", 1), job("b", 2)])

    with pytest.raises(cj.RebuildWouldLoseJobs):
        cj.consolidate(tmp_path, TODAY, rebuild=True)

    assert keys(read(tmp_path / "jobs_master.json")) == {("a", 1), ("b", 2)}


def test_a_job_saved_before_profiles_existed_is_not_doubled_by_a_tagged_run(tmp_path):
    """The committed master has no `profile` field; the same job in a later run has one."""
    write(tmp_path / "jobs_master.json", [job("reed", 1)])
    write(tmp_path / "jobs_2026-09-20.json", [{**job("reed", 1), "profile": "SG"}])

    r = cj.consolidate(tmp_path, TODAY)

    assert len(read(tmp_path / "jobs_master.json")) == 1
    assert r["duplicates"] == 1


def test_a_job_found_again_takes_its_latest_fields(tmp_path):
    """Its fields are the latest sighting's; its date_found the first one's, its date_posted the latest one, and the
    "republished" tag stays."""
    write(tmp_path / "jobs_master.json", [{
        **job("a", 1, "2026-09-10"), "dedup_hash": "h1", "location": "Rubí", "tags": ["unknown", "republished"],
        "date_posted": "2026-09-15", "description": "old"}])
    again = {**job("a", 1, "2026-09-20"), "dedup_hash": "h1", "location": "Rubí, Barcelona", "tags": ["onsite"],
             "date_posted": "2026-09-12", "description": "new", "title": "Administrativo/a"}
    write(tmp_path / "jobs_2026-09-20.json", [again])

    cj.consolidate(tmp_path, TODAY)

    assert read(tmp_path / "jobs_master.json") == [{
        **again, "date_found": "2026-09-10", "date_posted": "2026-09-15", "tags": ["onsite", "republished"]}]


def test_a_job_found_again_in_another_place_is_a_second_job(tmp_path):
    """The same source and id in a place that is not the job's (places_fit): a job of its own, with its own
    dedup_hash, which stays the same each time it is found again there."""
    madrid = {**job("a", 1, "2026-09-10"), "dedup_hash": "h1", "location": "Madrid"}
    write(tmp_path / "jobs_master.json", [madrid])
    write(tmp_path / "jobs_2026-09-20.json", [{**madrid, "date_found": "2026-09-20", "location": "Barcelona"}])
    cj.consolidate(tmp_path, TODAY)
    barcelona_hash = next(r["dedup_hash"] for r in read(tmp_path / "jobs_master.json") if r["location"] == "Barcelona")
    write(tmp_path / "jobs_2026-09-21.json", [{**madrid, "date_found": "2026-09-21", "location": "Barcelona"},
                                              {**madrid, "date_found": "2026-09-21", "description": "new"}])

    cj.consolidate(tmp_path, TODAY)

    master = {r["location"]: r for r in read(tmp_path / "jobs_master.json")}
    assert set(master) == {"Madrid", "Barcelona"}
    assert master["Madrid"]["dedup_hash"] == "h1" and master["Madrid"]["description"] == "new"
    assert master["Barcelona"]["dedup_hash"] == barcelona_hash not in (None, "h1")
    assert master["Barcelona"]["date_found"] == "2026-09-20"
