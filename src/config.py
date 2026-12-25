import argparse
from pathlib import Path

import yaml

_PROJECT_ROOT = Path(__file__).parent.parent
_CONFIG_DIR = _PROJECT_ROOT / "config"
# Read in this order; a later file adds its keys into the earlier ones.
CONFIG_FILES = ("settings.yaml", "sources.yaml", "profiles.yaml", "secrets.yaml")


def _merge(base: dict, extra: dict) -> dict:
    """`base` with `extra`'s keys added; nested sections are merged key by key."""
    merged = dict(base)
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(folder: str | None = None) -> dict:
    """settings.yaml + sources.yaml + profiles.yaml + secrets.yaml from `config/`, as one dict."""
    d = Path(folder) if folder else _CONFIG_DIR
    if (d / "config.yaml").exists():
        raise FileNotFoundError(
            f"{d / 'config.yaml'} is no longer read. Move its API keys and each profile's sender_name, "
            f"sender_email and apify_api_key into {d / 'secrets.yaml'} (see secrets.example.yaml), then delete config.yaml."
        )
    config: dict = {}
    for name in CONFIG_FILES:
        p = d / name
        if not p.exists():
            hint = " Copy config/secrets.example.yaml to config/secrets.yaml and fill in your values." \
                if name == "secrets.yaml" else ""
            raise FileNotFoundError(f"Config not found at {p}.{hint}")
        with p.open(encoding="utf-8") as f:
            config = _merge(config, yaml.safe_load(f) or {})
    return config


def source_facts(entry: dict) -> dict:
    """A source's facts in config/sources.yaml, by name: countries, market, languages, its limits
    (published, seen_in_runs) and its sectors, dated_cards_days, whole_list_results and whole_list_hours when it has
    them. Each is `unknown` or {value, proof}."""
    limits = entry.get("limits") or {}
    return {"countries": entry.get("countries"), "market": entry.get("market"), "languages": entry.get("languages"),
            "published": limits.get("published"), "seen_in_runs": limits.get("seen_in_runs"),
            **{name: entry[name] for name in ("sectors", "dated_cards_days", "whole_list_results", "whole_list_hours")
               if name in entry}}


def get_profile(config: dict, profile_name: str | None = None) -> dict:
    """The profile called `profile_name`. A name is always required: nothing here guesses whose
    search it is (`default_profile` only says which profile keeps the plain job key)."""
    name = profile_name
    if not name:
        raise ValueError("No profile specified — pass a profile name.")
    profiles = config.get("profiles", {})
    if name not in profiles:
        raise ValueError(f"Profile '{name}' not found. Available: {list(profiles)}")
    return {"_name": name, **profiles[name]}


def apply_search(profile: dict, search: dict) -> dict:
    """`profile` with the keywords, locations, nearby_km and languages of `search`; a nearby_km of None removes it."""
    merged = {**profile, **search}
    if merged.get("nearby_km") is None:
        merged.pop("nearby_km", None)
    return merged


def available_profiles() -> list[str]:
    """The profile names in config/profiles.yaml ([] when the config cannot be read, e.g. on a new laptop)."""
    try:
        return list((load_config().get("profiles") or {}))
    except Exception:
        return []


def add_profile_argument(parser: argparse.ArgumentParser, help_text: str = "Profile name from config/profiles.yaml") -> None:
    """Add a required --profile that names the profiles that exist when it is missing or unknown,
    with a ready-to-copy example command. Validates the name when the config can be read."""
    names = available_profiles()
    listing = ", ".join(names) if names else "(none found - are config/profiles.yaml and config/secrets.yaml there?)"

    def known(value: str) -> str:
        if names and value not in names:
            raise argparse.ArgumentTypeError(f"'{value}' is not a profile. Available profiles: {listing}")
        return value

    parser.add_argument("--profile", required=True, type=known,
                        help=f"{help_text} (required). Available: {listing}")
    original_error = parser.error

    def error(message: str):
        if "--profile" in message and "not a profile" not in message:
            example = names[0] if names else "SG"
            message += (f"\nAvailable profiles: {listing}\n"
                        f"Example: python scripts/{parser.prog} --profile {example}")
        original_error(message)

    parser.error = error
