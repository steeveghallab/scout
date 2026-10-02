"""scripts/move_secrets.py — the old config.yaml's secrets go to secrets.yaml; other differences are listed."""

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("move_secrets", Path(__file__).parent.parent / "scripts" / "move_secrets.py")
ms = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ms)

OLD = {
    "default_profile": "SG",
    "profiles": {
        "SG": {"sender_name": "Me", "sender_email": "me@x.y", "keywords": ["Jira"]},
        "colombiana": {"apify_api_key": "apify_k", "keywords": ["secretaria"]},
        "SG_test": {"sender_name": ""},
    },
    "adzuna": {"app_id": "id", "app_key": "key", "countries": ["es"]},
    "jooble": {"api_key": ""},
    "timeouts": {"api_seconds": 10, "scraper_seconds": 30},
    "network": {"first_run_days": 30},
}


def test_secrets_are_split_out_and_empty_values_left_out():
    assert ms.split_secrets(OLD) == {
        "adzuna": {"app_id": "id", "app_key": "key"},
        "profiles": {"SG": {"sender_name": "Me", "sender_email": "me@x.y"}, "colombiana": {"apify_api_key": "apify_k"}},
    }


def test_differences_follow_the_renames_and_skip_secrets():
    new = {"default_profile": "SG", "waits": {"api_seconds": 10, "website_seconds": 15},
           "first_run": {"days_back": 30}, "adzuna": {"countries": ["es", "gb"]},
           "profiles": {"SG": {"keywords": ["Jira"]}, "colombiana": {"keywords": ["secretaria"]}, "SG_test": {}}}
    assert ms.differences(OLD, new) == [
        "  adzuna.countries = ['es']   →   adzuna.countries is now ['es', 'gb']",
        "  timeouts.scraper_seconds = 30   →   waits.website_seconds is now 15",
    ]
