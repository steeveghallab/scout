"""Send the jobs found today to Convex, each with its master record (V4.4)."""

import importlib.util
import json
from datetime import date
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "send_jobs_to_convex", Path(__file__).parent.parent / "scripts" / "send_jobs_to_convex.py")
sj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(sj)

TODAY = date(2026, 10, 9)


class FakeClient:
    """Records each mutation; every job is new."""

    def __init__(self):
        self.calls = []

    def mutation(self, name, args):
        self.calls.append((name, args))
        return {"inserted": len(args["jobs"]), "updated": 0}


def job(ext_id, **fields):
    return {"source": "s", "external_id": ext_id, "dedup_hash": f"h{ext_id}", "title": f"t{ext_id}", **fields}


def write(path: Path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records), encoding="utf-8")


def sent(client):
    return [j for _, args in client.calls for j in args["jobs"]]


def test_only_today_jobs_sent(tmp_path):
    write(tmp_path / "jobs_master.json", [job("1"), job("2"), job("3"), job("4")])
    write(tmp_path / "jobs_2026-10-09.json", [job("1")])
    write(tmp_path / "jobs_2026-10-09_2.json", [job("2")])
    write(tmp_path / "jobs_2026-10-08.json", [job("3")])
    client = FakeClient()
    sj.send(tmp_path, "SG_test", client, batch_size=100, today=TODAY)
    assert sorted(j["external_id"] for j in sent(client)) == ["1", "2"]


def test_master_record_sent(tmp_path):
    master = job("1", dedup_hash="first", date_posted="2026-10-09", remote=None, tags=["a"], profile=None,
                 salary_min=None, raw_data={"x": 1})
    write(tmp_path / "jobs_master.json", [master, {**job("2"), "dedup_hash": None}])
    write(tmp_path / "jobs_2026-10-09.json", [job("1", dedup_hash="again", date_posted="2026-10-01"),
                                              job("2"), job("9")])
    client = FakeClient()
    counts = sj.send(tmp_path, "SG_test", client, batch_size=100, today=TODAY)
    assert sent(client) == [{"dedup_hash": "first", "profile": "SG_test", "source": "s", "external_id": "1",
                             "title": "t1", "remote": False, "date_posted": "2026-10-09", "tags": '["a"]'}]
    assert client.calls[0][0] == "jobs:upsert"
    assert counts == {"inserted": 1, "updated": 0, "no dedup_hash": 1, "not in master": 1}


def test_batches(tmp_path):
    jobs = [job(str(n)) for n in range(250)]
    write(tmp_path / "jobs_master.json", jobs)
    write(tmp_path / "jobs_2026-10-09.json", jobs)
    client = FakeClient()
    counts = sj.send(tmp_path, "SG_test", client, batch_size=100, today=TODAY)
    assert [len(args["jobs"]) for _, args in client.calls] == [100, 100, 50]
    assert counts["inserted"] == 250
