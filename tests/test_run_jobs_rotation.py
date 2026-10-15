"""run_jobs.py takes the test profile's sources by rotation and counts the ones that returned a job (V10.10)."""

import importlib.util
from datetime import date
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts" / "run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)

LISTED = ["arbeitnow", "ashby", "greenhouse", "himalayas", "remotive"]
PROFILE = {"_name": "SG_test", "test_rotation": 3}
CONFIG = {"test_rotation_sources": LISTED}


class FakeConvex:
    def __init__(self):
        self.mutations = []

    def mutation(self, name, args):
        self.mutations.append((name, args))


def test_rotation_picks_never_passed_sources_first_then_oldest_pass():
    passes = {"arbeitnow": "2026-10-10", "ashby": "2026-10-01", "greenhouse": "2026-10-05"}
    assert rj.rotation_pick(LISTED, passes, 3) == ["himalayas", "remotive", "ashby"]
    assert rj.rotation_pick(LISTED, passes, 4) == ["himalayas", "remotive", "ashby", "greenhouse"]


def test_rotation_never_picks_a_source_outside_the_list():
    passes = {"linkedin": "2026-01-01", "adzuna": "2026-01-01"}
    assert rj.rotation_pick(LISTED, passes, 10) == LISTED


def test_rotation_records_date_and_count_for_a_source_with_jobs(monkeypatch):
    client = FakeConvex()
    monkeypatch.setattr(rj, "_convex_client", client)
    assert rj._record_test_pass(CONFIG, PROFILE, "remotive", "OK") is True
    assert client.mutations == [("runState:recordTestPass",
                                 {"source": "remotive", "day": date.today().isoformat()})]


def test_rotation_does_not_count_a_source_with_0_jobs_or_an_error(monkeypatch):
    client = FakeConvex()
    monkeypatch.setattr(rj, "_convex_client", client)
    for status in ("SUSPECT", "ERR", "TIMEOUT", "PARTIAL"):
        assert rj._record_test_pass(CONFIG, PROFILE, "remotive", status) is False
    assert rj._record_test_pass(CONFIG, PROFILE, "linkedin", "OK") is False
    assert rj._record_test_pass(CONFIG, {"_name": "SG"}, "remotive", "OK") is False
    assert client.mutations == []
