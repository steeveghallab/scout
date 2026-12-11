"""run_jobs.py runs an enabled source for a profile only when it fits the profile's languages, countries (V22)
and sectors (S53)."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts" / "run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)

SPANISH_IN_SPAIN = {"_name": "colombiana", "languages": ["es"], "locations": ["Barcelona, Spain"]}
SPAIN = ["ES"]


def facts(countries="unknown", market="unknown", languages="unknown", sectors="unknown"):
    def fact(value):
        return value if value == "unknown" else {"value": value, "proof": []}
    return {"enabled": True, "countries": fact(countries), "market": fact(market), "languages": fact(languages),
            "sectors": fact(sectors)}


def test_a_source_in_no_language_of_the_profile_does_not_fit():
    assert rj.source_misfit(facts([], 3, ["en"]), SPANISH_IN_SPAIN, SPAIN) == "language"


def test_a_source_with_any_language_fits():
    assert rj.source_misfit(facts([], 3, []), SPANISH_IN_SPAIN, SPAIN) is None


def test_an_international_source_fits_any_country():
    assert rj.source_misfit(facts([], 3, ["es", "en"]), SPANISH_IN_SPAIN, ["FR"]) is None


def test_a_domestic_source_fits_only_a_profile_with_a_city_in_its_countries():
    assert rj.source_misfit(facts(["ES"], 1, ["es"]), SPANISH_IN_SPAIN, SPAIN) is None
    assert rj.source_misfit(facts(["ES"], 1, ["es"]), SPANISH_IN_SPAIN, ["FR"]) == "country"


def test_a_domestic_source_with_open_remote_jobs_fits_a_profile_that_wants_remote():
    remote = {**SPANISH_IN_SPAIN, "locations": ["Paris, France", "Remote"]}
    assert rj.source_misfit(facts(["CH"], 2, ["es"]), remote, ["FR"]) is None
    assert rj.source_misfit(facts(["CH"], 2, ["es"]), SPANISH_IN_SPAIN, ["FR"]) == "country"
    assert rj.source_misfit(facts(["CH"], 1, ["es"]), remote, ["FR"]) == "country"


def test_an_unknown_fact_fits():
    assert rj.source_misfit(facts(), SPANISH_IN_SPAIN, ["FR"]) is None
    assert rj.source_misfit(facts(["ES"], "unknown", ["es"]), SPANISH_IN_SPAIN, ["FR"]) is None
    assert rj.source_misfit(facts("unknown", 1, ["es"]), SPANISH_IN_SPAIN, ["FR"]) is None


def test_a_source_in_no_sector_of_the_profile_does_not_fit():
    admin = {**SPANISH_IN_SPAIN, "sectors": ["administration"]}
    assert rj.source_misfit(facts(["ES"], 1, ["es"], ["tech"]), admin, SPAIN) == "sector"


def test_a_source_fits_a_profile_with_its_sector_or_with_no_sectors():
    tech = {**SPANISH_IN_SPAIN, "sectors": ["tech"]}
    assert rj.source_misfit(facts(["ES"], 1, ["es"], ["tech"]), tech, SPAIN) is None
    assert rj.source_misfit(facts(["ES"], 1, ["es"], ["tech"]), SPANISH_IN_SPAIN, SPAIN) is None


def test_a_source_with_any_or_unknown_sector_fits_every_profile():
    admin = {**SPANISH_IN_SPAIN, "sectors": ["administration"]}
    assert rj.source_misfit(facts(["ES"], 1, ["es"], []), admin, SPAIN) is None
    assert rj.source_misfit(facts(["ES"], 1, ["es"]), admin, SPAIN) is None


def plugin(name):
    return SimpleNamespace(SOURCE_NAME=name), type(f"{name}Source", (), {})


def test_a_run_of_the_enabled_sources_leaves_out_each_one_that_does_not_fit():
    all_facts = {"weworkremotely": facts([], 3, ["en"]), "manfred": facts(["ES"], 1, ["es", "en"]),
                 "jobs_ch": facts(["CH"], 1, ["de", "fr"]), "lever": facts()}
    plugins = [plugin(name) for name in all_facts]
    kept, left_out = rj.split_by_fit(plugins, SPANISH_IN_SPAIN, all_facts, SPAIN)
    assert [rj.source_name(m, c) for m, c in kept] == ["manfred", "lever"]
    assert left_out == [("weworkremotely", "language"), ("jobs_ch", "language")]
