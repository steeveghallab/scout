"""S5: a source that stops at the page limit says so in the run status. Fake source, no network."""
import importlib.util
import json
from pathlib import Path

from conftest import with_settings
from discovery.base import BaseSource

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts" / "run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


class _Fake(BaseSource):
    stops_at_limit = False

    def fetch(self, profile):
        if self.stops_at_limit:
            self.mark_page_limit_reached()
        return []

    def normalize(self, raw):
        return raw


class _StopsAtLimit(_Fake):
    stops_at_limit = True


def worker_result(tmp_path, monkeypatch, cls):
    monkeypatch.setattr(rj, "_load_plugin", lambda name: (None, cls))
    path = tmp_path / "result.json"
    rj.run_worker("fake", with_settings({"cache_dir": str(tmp_path)}), {"_name": "SG_test"}, None, False, path)
    return json.loads(path.read_text(encoding="utf-8"))


def test_page_limit_reached_in_run_status(tmp_path, monkeypatch, capsys):
    status_path = tmp_path / "run_status.json"
    for name, cls in (("stops", _StopsAtLimit), ("reads_all", _Fake)):
        result = worker_result(tmp_path, monkeypatch, cls)
        rj._record_status(status_path, name, "OK", 1, 1.0, rj._status_note(result, 1))
    status = json.loads(status_path.read_text(encoding="utf-8"))
    assert status["stops"]["note"].endswith("; page limit reached")
    assert "page limit" not in status["reads_all"]["note"]
    assert "page limit" in capsys.readouterr().out
