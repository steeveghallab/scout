import pytest

from discovery.base import BaseSource


def test_lowercases():
    assert BaseSource._norm("Software Engineer") == "software engineer"


def test_strips_punctuation():
    assert BaseSource._norm("Product Manager, Growth!") == "product manager growth"


def test_collapses_whitespace():
    assert BaseSource._norm("Backend   Dev\t\tOps") == "backend dev ops"


def test_empty_and_none():
    assert BaseSource._norm("") == ""
    assert BaseSource._norm(None) == ""


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Documented behavior (src/discovery/CLAUDE.md, base.py docstring) is to strip a "
        "trailing '- City' / ', City' suffix, but punctuation is stripped by an earlier "
        "regex in _norm(), so the hyphen/comma the suffix regex looks for is already gone "
        "and it never matches. Currently 'Software Engineer - Barcelona' normalizes to "
        "'software engineer barcelona', not 'software engineer'. Flagged, not silently "
        "fixed — this affects dedup_hash matching in production."
    ),
)
def test_strips_trailing_city_suffix():
    assert BaseSource._norm("Software Engineer - Barcelona") == "software engineer"


def test_detect_language_french(source):
    text = "Nous recherchons un profil pour rejoindre notre équipe sur ce poste en stage"
    assert source._detect_language(text) == "fr"


def test_detect_language_spanish(source):
    text = "Buscamos un puesto para nuestro equipo, empresa en pleno crecimiento"
    assert source._detect_language(text) == "es"


def test_detect_language_defaults_to_english(source):
    assert source._detect_language("We are looking for a senior backend engineer") == "en"


def test_detect_language_empty(source):
    assert source._detect_language("") == "en"
    assert source._detect_language(None) == "en"


def test_matches_profile_remote_always_kept(source):
    normalized = {"remote": True, "location": "Anywhere"}
    assert source._matches_profile(normalized, {"locations": ["Barcelona"]}) is True


def test_matches_profile_location_match(source):
    normalized = {"remote": False, "location": "Barcelona, Spain"}
    assert source._matches_profile(normalized, {"locations": ["Barcelona"]}) is True


def test_matches_profile_no_match_dropped(source):
    normalized = {"remote": False, "location": "Berlin, Germany"}
    assert source._matches_profile(normalized, {"locations": ["Barcelona"]}) is False


def test_matches_profile_no_locations_configured(source):
    normalized = {"remote": False, "location": "Barcelona"}
    assert source._matches_profile(normalized, {"locations": []}) is False
