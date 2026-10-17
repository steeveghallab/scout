import importlib.util
from datetime import date
from pathlib import Path

import pytest

from conftest import with_settings
from discovery.base import BaseSource, profile_slug

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts" / "run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


class Fake(BaseSource):
    def fetch(self, profile):
        return []

    def normalize(self, raw):
        return raw


def plugin(name):
    mod = type("M", (), {"SOURCE_NAME": name})
    cls = type(name, (), {})
    return (mod, cls)


PLUGINS = [plugin("reed"), plugin("jobfluent"), plugin("tecnoempleo")]


def names(plugins):
    return [m.SOURCE_NAME for m, _ in plugins]


def test_no_sources_field_runs_every_source():
    assert names(rj.select_plugins(PLUGINS, {"_name": "SG"}, None)) == ["reed", "jobfluent", "tecnoempleo"]


def test_sources_field_runs_only_those():
    got = rj.select_plugins(PLUGINS, {"_name": "colombiana", "sources": ["tecnoempleo", "jobfluent"]}, None)
    assert names(got) == ["jobfluent", "tecnoempleo"]          # plugin order, not list order


def test_a_name_that_matches_no_plugin_stops_the_run():
    with pytest.raises(ValueError, match="no such source: jobfluen"):
        rj.select_plugins(PLUGINS, {"_name": "colombiana", "sources": ["jobfluen"]}, None)


def test_dash_dash_source_wins_over_the_profile_list():
    got = rj.select_plugins(PLUGINS, {"_name": "colombiana", "sources": ["jobfluent"]}, "reed")
    assert names(got) == ["reed"]


def test_cache_files_are_per_profile(tmp_path):
    a, b, none = Fake(with_settings({"cache_dir": str(tmp_path)})), Fake(with_settings({"cache_dir": str(tmp_path)})), Fake(with_settings({"cache_dir": str(tmp_path)}))
    a.profile_name, b.profile_name = "SG", "colombiana"
    day = date.today().isoformat()
    assert a._cache_path().name.endswith(f"_SG_{day}.json")
    assert b._cache_path().name.endswith(f"_colombiana_{day}.json")
    assert none._cache_path().name.endswith(f"_{day}.json") and "_SG_" not in none._cache_path().name


def test_one_profile_never_reads_the_other_profiles_cache(tmp_path):
    a, b = Fake(with_settings({"cache_dir": str(tmp_path)})), Fake(with_settings({"cache_dir": str(tmp_path)}))
    a.profile_name, b.profile_name = "SG", "colombiana"
    a._save_cache([{"x": 1}])
    assert a._load_cache() == [{"x": 1}]
    assert b._load_cache() is None


def test_profile_names_are_safe_in_file_names():
    assert profile_slug("colombiana") == "colombiana"
    assert profile_slug("Ana María/2") == "Ana_Mar_a_2"


def test_default_profile_keeps_its_hash_and_another_profile_gets_its_own():
    h = "a" * 64
    assert rj.scope_hash(h, "SG", "SG") == h                                   # existing database rows stay valid
    col = rj.scope_hash(h, "colombiana", "SG")
    assert col != h and len(col) == 64
    assert col == rj.scope_hash(h, "colombiana", "SG")                         # stable from run to run
    assert col != rj.scope_hash(h, "other", "SG")
    assert rj.scope_hash(None, "colombiana", "SG") is None
