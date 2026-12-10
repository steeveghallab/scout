import pytest

from conftest import with_settings
import db
from discovery.sources.passive.adzuna import AdzunaSource


def _raw(title, city, description):
    return {"id": 1, "title": title, "location": {"display_name": city}, "description": description,
            "company": {"display_name": "Acme"}, "created": "2026-12-01T00:00:00Z"}


def test_work_mode_comes_from_the_ads_words(tmp_path):
    """V37.8: Adzuna has no remote field; before: the word "remote" anywhere made a job remote, a hybrid
    job and "remote support" too."""
    source = AdzunaSource(with_settings({"cache_dir": str(tmp_path)}))
    hybrid = source.normalize(_raw("Senior Jira Administrator", "Madrid",
                                   "Location: Madrid (hybrid) / Spain / Remote. Start date: ASAP."))
    bare = source.normalize(_raw("IT Support Analyst", "Madrid", "You provide remote support to our users."))
    full = source.normalize(_raw("Jira Administrator", "Berlin", "The position is 100% remote and long-term."))
    titled = source.normalize(_raw("Product Manager (Remote)", "España", "Join our team."))
    assert (hybrid["remote"], hybrid["location"], "hybrid" in hybrid["tags"], db.listing_values(hybrid)[1]) == (
        False, "Madrid (hybrid)", True, '["hybrid"]')
    assert (bare["remote"], db.listing_values(bare)[1]) == (False, '["unknown"]')
    assert (full["remote"], db.listing_values(full)[1]) == (True, '["remote"]')
    assert (titled["remote"], db.listing_values(titled)[1]) == (True, '["remote"]')


def test_a_missing_countries_stops_the_run_with_its_name(tmp_path):
    config = with_settings({"cache_dir": str(tmp_path), "adzuna": {"app_id": "id", "app_key": "key"}})
    del config["adzuna"]["countries"]
    with pytest.raises(KeyError, match="countries"):
        AdzunaSource(config).fetch({"keywords": ["Jira Administrator"]})
