"""Profiles; settings, sources, profiles and secrets in four files; every setting is read by the code (S10)."""

import os
import re
import time
from pathlib import Path

import pytest
import yaml

import config
from config import get_profile
from conftest import with_settings
from discovery.sources.active._base import load_cache, save_cache


CONFIG = {
    "default_profile": "sg",
    "profiles": {
        "sg": {"keywords": ["product manager"], "locations": ["Barcelona", "Remote"]},
        "other": {"keywords": ["backend"], "locations": ["Remote"]},
    },
}


def test_get_profile_by_name():
    profile = get_profile(CONFIG, "other")
    assert profile["_name"] == "other"
    assert profile["keywords"] == ["backend"]


def test_get_profile_never_falls_back_to_default_profile():
    """A run never guesses whose search it is, even when default_profile is set."""
    with pytest.raises(ValueError, match="No profile specified"):
        get_profile(CONFIG, None)


def test_get_profile_unknown_name_raises():
    with pytest.raises(ValueError, match="not found"):
        get_profile(CONFIG, "nonexistent")


def test_get_profile_no_name_and_no_default_raises():
    with pytest.raises(ValueError, match="No profile specified"):
        get_profile({"profiles": {"sg": {}}}, None)


ROOT = Path(__file__).parent.parent


def write(folder: Path, name: str, data: dict) -> None:
    (folder / name).write_text(yaml.safe_dump(data), encoding="utf-8")


def three_files(folder: Path) -> None:
    write(folder, "settings.yaml", {"waits": {"api_seconds": 10}, "adzuna": {"countries": ["es"]}})
    write(folder, "sources.yaml", {"sources": {"adzuna": {"wait_seconds": 1}}})
    write(folder, "profiles.yaml", {"profiles": {"SG": {"keywords": ["Jira"]}}})
    write(folder, "secrets.yaml", {"profiles": {"SG": {"sender_email": "a@b.c"}}, "adzuna": {"app_id": "x"}})


def test_load_config_merges_the_three_files(tmp_path):
    three_files(tmp_path)
    cfg = config.load_config(str(tmp_path))
    assert cfg["waits"] == {"api_seconds": 10}
    assert cfg["sources"] == {"adzuna": {"wait_seconds": 1}}
    assert cfg["adzuna"] == {"countries": ["es"], "app_id": "x"}
    assert cfg["profiles"]["SG"] == {"keywords": ["Jira"], "sender_email": "a@b.c"}


def test_missing_secrets_names_the_example(tmp_path):
    three_files(tmp_path)
    (tmp_path / "secrets.yaml").unlink()
    with pytest.raises(FileNotFoundError, match="secrets.example.yaml"):
        config.load_config(str(tmp_path))


def test_old_config_yaml_is_refused(tmp_path):
    three_files(tmp_path)
    write(tmp_path, "config.yaml", {"profiles": {}})
    with pytest.raises(FileNotFoundError, match="no longer read"):
        config.load_config(str(tmp_path))


_DATA_KEYED = {("careerjet", "locales"), ("apify", "shares")}   # maps whose keys are data (country codes, sources),
                                                                # not setting names


def _leaves(data: dict, path=()):
    for key, value in data.items():
        if isinstance(value, dict) and path + (key,) not in _DATA_KEYED:
            yield from _leaves(value, path + (key,))
        else:
            yield path + (key,)


def test_every_setting_is_read_by_the_code():
    code = "\n".join(p.read_text(encoding="utf-8") for d in ("src", "scripts") for p in (ROOT / d).rglob("*.py"))
    settings = yaml.safe_load((ROOT / "config/settings.yaml").read_text(encoding="utf-8"))
    unread = [".".join(path) for path in _leaves(settings)
              if not all(re.search(rf"[\"']{re.escape(k)}[\"']", code) for k in path)]
    assert unread == []


def test_waits_limits_and_first_run_come_from_the_settings(source):
    s = type(source)(with_settings({"cache_dir": "unused", "waits": {"api_seconds": 3, "website_seconds": 4},
                                    "limits": {"max_pages_per_source": 5}, "first_run": {"days_back": 6}}))
    assert (s.timeout_api, s.timeout_scraper, s.max_pages, s.first_run_days) == (3, 4, 5, 6)


def test_saved_job_results_are_reused_only_for_the_set_hours(source, tmp_path):
    s = type(source)(with_settings({"cache_dir": str(tmp_path), "reuse_saved": {"job_results_hours": 1}}))
    s._save_cache([{"a": 1}])
    assert s._load_cache() == [{"a": 1}]
    two_hours_ago = time.time() - 2 * 3600
    os.utime(s._cache_path(), (two_hours_ago, two_hours_ago))
    assert s._load_cache() is None


def test_saved_company_lists_are_reused_only_for_the_set_days(tmp_path):
    save_cache(str(tmp_path), "src", [{"a": 1}])
    assert load_cache(str(tmp_path), "src", max_age_days=1) == [{"a": 1}]
    two_days_ago = time.time() - 2 * 86400
    os.utime(tmp_path / "src.json", (two_days_ago, two_days_ago))
    assert load_cache(str(tmp_path), "src", max_age_days=1) is None
