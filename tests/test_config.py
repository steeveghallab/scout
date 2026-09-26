import pytest

from config import get_profile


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
