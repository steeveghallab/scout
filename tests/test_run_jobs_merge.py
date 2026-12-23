import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts/run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)
WAITS = {"save_retry_seconds": 0}


def job(source, n):
    return {"source": source, "external_id": str(n), "dedup_hash": f"{source}-{n}"}


def ids(jobs):
    return [(j["source"], j["external_id"]) for j in jobs]


def test_single_source_run_keeps_other_sources():
    existing = [job("reed", 1), job("ashby", 2)]
    merged, kept = rj.merge_with_today(existing, [job("infojobs_api", 3)])
    assert ids(merged) == [("reed", "1"), ("ashby", "2"), ("infojobs_api", "3")]
    assert kept == 2


def test_rerun_of_a_source_replaces_its_earlier_jobs():
    existing = [job("reed", 1), job("ashby", 2)]
    merged, _ = rj.merge_with_today(existing, [job("reed", 9)])
    assert ids(merged) == [("ashby", "2"), ("reed", "9")]


def test_source_returning_nothing_keeps_earlier_jobs():
    existing = [job("reed", 1)]
    merged, kept = rj.merge_with_today(existing, [])
    assert ids(merged) == [("reed", "1")]
    assert kept == 1


def test_no_file_yet():
    merged, kept = rj.merge_with_today([], [job("reed", 1)])
    assert ids(merged) == [("reed", "1")] and kept == 0


def test_duplicates_across_sources_are_dropped():
    existing = [{"source": "a", "external_id": "1", "dedup_hash": "same"}]
    new = [{"source": "b", "external_id": "2", "dedup_hash": "same"}]
    merged, _ = rj.merge_with_today(existing, new)
    assert len(merged) == 1


def test_write_today_saves_each_source_as_it_finishes(tmp_path):
    path = tmp_path / "jobs.json"
    assert rj.write_today(path, [job("reed", 1)], WAITS) == (1, 0)
    assert rj.write_today(path, [job("ashby", 2)], WAITS) == (2, 1)
    assert ids(rj._read_today(path)) == [("reed", "1"), ("ashby", "2")]
    assert not (tmp_path / "jobs.json.tmp").exists()


def test_write_today_with_no_jobs_keeps_the_file(tmp_path):
    path = tmp_path / "jobs.json"
    rj.write_today(path, [job("reed", 1)], WAITS)
    assert rj.write_today(path, [], WAITS)[0] == 1


def test_unreadable_today_file_is_never_overwritten(tmp_path):
    path = tmp_path / "jobs.json"
    path.write_text("{not json", encoding="utf-8")
    try:
        rj.write_today(path, [job("reed", 1)], WAITS)
        assert False, "should have raised"
    except ValueError:
        pass
    assert path.read_text(encoding="utf-8") == "{not json"


def test_record_status_keeps_every_source_even_with_zero_jobs(tmp_path):
    import json
    path = tmp_path / "status.json"
    rj._record_status(path, "reed", "OK", 5, 3.21, "")
    rj._record_status(path, "ageelink", "EMPTY", 0, 1.0, "")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["reed"]["jobs"] == 5 and data["ageelink"]["status"] == "EMPTY"


def pjob(source, n, profile):
    return {**job(source, n), "profile": profile}


def test_another_profile_running_the_same_source_keeps_the_first_profiles_jobs():
    existing = [pjob("jobfluent", 1, "SG"), pjob("reed", 2, "SG")]
    merged, kept = rj.merge_with_today(existing, [pjob("jobfluent", 3, "colombiana")])
    assert ids(merged) == [("jobfluent", "1"), ("reed", "2"), ("jobfluent", "3")]
    assert kept == 2


def test_the_same_profile_rerunning_a_source_still_replaces_its_own_jobs():
    existing = [pjob("jobfluent", 1, "SG"), pjob("jobfluent", 3, "colombiana")]
    merged, _ = rj.merge_with_today(existing, [pjob("jobfluent", 9, "colombiana")])
    assert ids(merged) == [("jobfluent", "1"), ("jobfluent", "9")]


def test_a_job_both_profiles_find_is_stored_once_under_the_first_profile():
    both = {**pjob("jobfluent", 1, "SG")}
    same = {**pjob("jobfluent", 1, "colombiana")}
    merged, _ = rj.merge_with_today([both], [same])
    assert [j["profile"] for j in merged] == ["SG"]


def test_a_job_found_in_another_place_today_is_kept_twice():
    """The same dedup_hash in a place that is not the job's (places_fit): two jobs, in one fetch or two."""
    madrid = {**job("infojobs_api", 1), "location": "Madrid"}
    barcelona = {**job("infojobs_api", 1), "location": "Barcelona"}
    merged, _ = rj.merge_with_today([madrid], [barcelona], replace=False)
    assert [j["location"] for j in merged] == ["Madrid", "Barcelona"]
    merged, _ = rj.merge_with_today([], [madrid, barcelona, {**madrid}])
    assert [j["location"] for j in merged] == ["Madrid", "Barcelona"]
