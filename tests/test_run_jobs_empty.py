"""S6: a source is EMPTY only when the site sent 0 records; records received and all dropped end OK. The
status note says what was received, kept and dropped, and with 0 records each search run."""
import importlib.util
import json
from pathlib import Path

from conftest import with_settings
from discovery.base import OTHER_LANGUAGE, OUTSIDE_PLACES, BaseSource

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts/run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


class ListSource(BaseSource):
    """Sends `records`; a record is kept when its "where" is "in", its language is its "lang"."""
    SOURCE_NAME = "list"

    def __init__(self, config, records):
        super().__init__(config)
        self.records = records

    def fetch(self, profile):
        return self.records

    def normalize(self, raw):
        return {**raw, "date_posted": "2026-12-10"}

    def _matches_profile(self, normalized, profile):
        return normalized.get("where") == "in"

    def _ad_language(self, normalized, profile):
        return normalized.get("lang")


PROFILE = {"_name": "colombiana_test", "languages": ["es"]}


def test_run_counts_records_received_and_each_reason_one_is_dropped(tmp_path):
    records = [{"title": "Administrativo", "where": "in", "lang": "es"},
               {"title": "", "where": "in", "lang": "es"},
               {"title": "Recepcionista", "where": "out", "lang": "es"},
               {"title": "Office manager", "where": "in", "lang": "en"},
               {"title": "Auxiliar", "where": "in", "lang": "es"},
               {"title": "Secretaria", "where": "in", "lang": "es"}]
    source = ListSource(with_settings({"cache_dir": str(tmp_path)}), records)
    jobs = source.run({**PROFILE, "max_jobs_per_source": 2})
    assert [j["title"] for j in jobs] == ["Administrativo", "Auxiliar"]
    assert source.received == 6
    assert source.dropped == {"no title": 1, OUTSIDE_PLACES: 1, OTHER_LANGUAGE: 1,
                              "not read: max_jobs_per_source reached": 1}


def outcome(tmp_path, **result):
    path = tmp_path / "list.json"
    path.write_text(json.dumps({"error": None, "searches_not_fetched": [], **result}), encoding="utf-8")
    return rj.source_outcome(path, 0)


def test_records_received_and_all_dropped_end_ok_with_the_reasons(tmp_path):
    out = outcome(tmp_path, jobs=[], received=40, asked_since="2026-12-10",
                  dropped={OUTSIDE_PLACES: 32, OTHER_LANGUAGE: 8})
    assert out["status"] == "OK" and out["received"] == 40
    assert out["note"] == (f"40 received since 2026-12-10, 0 kept; dropped: 32 {OUTSIDE_PLACES}, "
                           f"8 {OTHER_LANGUAGE}")


def test_zero_records_end_empty_with_each_search_run(tmp_path):
    out = outcome(tmp_path, jobs=[], received=0, asked_since=None,
                  searches_run=[{"search": "'Administrativo' in Barcelona", "received": 0},
                                {"search": "'Recepcionista' in Barcelona", "received": None}])
    assert out["status"] == "EMPTY" and out["error"] is None
    assert out["note"] == ("0 received, no error; searches: 'Administrativo' in Barcelona 0, "
                           "'Recepcionista' in Barcelona (count not given)")


def test_jobs_kept_end_ok_with_the_page_limit_note(tmp_path):
    out = outcome(tmp_path, jobs=[{"title": "Administrativo"}], received=1, page_limit_reached=True)
    assert out["status"] == "OK"
    assert out["note"] == "1 received, 1 kept; page limit reached"


class KeylessSource(ListSource):
    """Needs a key it does not have: does not run."""
    def __init__(self, config):
        super().__init__(config, [])

    def fetch(self, profile):
        return self.not_run("key missing: list.api_key in config/secrets.yaml")


def test_a_source_not_run_for_a_missing_key_ends_not_run_with_the_key(tmp_path, monkeypatch):
    monkeypatch.setattr(rj, "_load_plugin", lambda name: (None, KeylessSource))
    path = tmp_path / "list.json"
    rj.run_worker("list", with_settings({"cache_dir": str(tmp_path)}), PROFILE, None, False, path)
    out = rj.source_outcome(path, 0)
    assert out["status"] == "NOT RUN" and out["error"] is None and out["jobs"] == []
    assert out["note"] == "key missing: list.api_key in config/secrets.yaml"


def test_run_status_file_holds_records_received_and_dropped(tmp_path):
    path = tmp_path / "status.json"
    rj._record_status(path, "list", "OK", 0, 1.0, "", [], 40, {OUTSIDE_PLACES: 40})
    data = json.loads(path.read_text(encoding="utf-8"))["list"]
    assert data["received"] == 40 and data["dropped"] == {OUTSIDE_PLACES: 40}
