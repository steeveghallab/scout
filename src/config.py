from pathlib import Path

import yaml

_PROJECT_ROOT = Path(__file__).parent.parent
_CONFIG_PATH = _PROJECT_ROOT / "config" / "config.yaml"


def load_config(path: str | None = None) -> dict:
    p = Path(path) if path else _CONFIG_PATH
    if not p.exists():
        raise FileNotFoundError(
            f"Config not found at {p}. Copy config/config.example.yaml to config/config.yaml and fill in your values."
        )
    with p.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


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
