import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts" / "run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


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
