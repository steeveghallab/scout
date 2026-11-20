"""Every profile of config/profiles.yaml is well written (requirements.md section 2)."""

from pathlib import Path

import pytest
import yaml

from discovery import places
from discovery.language import _LANGS

ROOT = Path(__file__).parent.parent
PROFILES = yaml.safe_load((ROOT / "config" / "profiles.yaml").read_text(encoding="utf-8"))["profiles"]
PLUGINS = {p.stem for p in (ROOT / "src" / "discovery" / "sources" / "passive").glob("*.py") if p.stem != "__init__"}


@pytest.fixture
def world_places():
    """The downloaded GeoNames world data instead of the test sample: a profile city must be a real place."""
    real = ROOT / "cache" / "places" / "places.sqlite"
    if not real.exists():
        pytest.skip(f"no place data at {real} yet: scripts/run_jobs.py downloads it on its first run")
    sample = places.PLACES_DB
    places.PLACES_DB = real
    for cached in (places._db, places._candidates, places._resolve):
        cached.cache_clear()
    yield
    places.PLACES_DB = sample
    for cached in (places._db, places._candidates, places._resolve):
        cached.cache_clear()


@pytest.mark.parametrize("name", PROFILES)
def test_profile_keywords_and_languages(name):
    profile = PROFILES[name]
    keywords = profile.get("keywords") or []
    assert keywords and all(isinstance(k, str) and k.strip() for k in keywords), f"{name}: keywords missing or empty"
    folded = [k.strip().lower() for k in keywords]
    assert len(folded) == len(set(folded)), f"{name}: a keyword is written twice"
    languages = profile.get("languages") or []
    assert languages and set(languages) <= set(_LANGS), f"{name}: languages must be among {_LANGS}"


@pytest.mark.parametrize("name", PROFILES)
def test_profile_places(name, world_places):
    profile = PROFILES[name]
    assert profile.get("locations"), f"{name}: no locations"
    assert "nearby_locations" not in profile, f"{name}: nearby_locations is replaced by nearby_km"
    km = profile.get("nearby_km")
    assert isinstance(km, (int, float)) and km > 0, f"{name}: nearby_km must be a number above 0"
    places.profile_cities(profile)   # raises with what to write when a city is unknown or names several places


@pytest.mark.parametrize("name", PROFILES)
def test_profile_sources_exist(name):
    listed = PROFILES[name].get("sources") or []
    assert not listed or name.endswith("_test"), f"{name}: `sources` is only for a profile ending in _test"
    unknown = set(listed) - PLUGINS
    assert not unknown, f"{name}: no such source: {sorted(unknown)}"

