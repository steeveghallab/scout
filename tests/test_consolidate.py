import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "consolidate_jobs", Path(__file__).parent.parent / "scripts" / "consolidate_jobs.py")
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


def test_the_same_posting_found_by_two_profiles_is_kept_once_for_each(tmp_path):
    sg = {**job("jobfluent", "x1"), "profile": "SG"}
    col = {**job("jobfluent", "x1"), "profile": "colombiana"}
    write(tmp_path / "jobs_2026-09-20.json", [sg, col, dict(sg)])

    r = cj.consolidate(tmp_path, TODAY)

    master = read(tmp_path / "jobs_master.json")
    assert sorted(j["profile"] for j in master) == ["SG", "colombiana"]
    assert r["duplicates"] == 1                      # only the repeated SG record
