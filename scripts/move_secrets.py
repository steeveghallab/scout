#!/usr/bin/env python3
"""scripts/move_secrets.py — one-time move from config/config.yaml to the three config files (S10),
then a live test. Run it once on each laptop, after `git pull` and `scripts/db_restore.py`.

1. Writes config/secrets.yaml from config/config.yaml: the API keys (adzuna, jooble, infojobs,
   apify, careerjet) and each profile's sender_name, sender_email and apify_api_key.
2. Prints every other value of config.yaml that differs from config/settings.yaml or
   config/profiles.yaml. Nothing is changed in those files: fix them by hand if a value is yours.
3. Renames config/config.yaml to config/config.yaml.old (never committed; delete it when done).
4. Live test: profile SG_test, source arbeitnow, on a copy of the database and a temporary
   jobs folder (`--no-test` skips it).

Refuses when config/secrets.yaml already exists.

Usage:
    python scripts/move_secrets.py [--no-test]
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"

# Section → its keys that are secrets
SECRET_KEYS = {
    "adzuna": ("app_id", "app_key"),
    "jooble": ("api_key",),
    "infojobs": ("client_id", "client_secret"),
    "apify": ("api_key",),
    "careerjet": ("api_key", "user_ip"),
}
PROFILE_SECRET_KEYS = ("sender_name", "sender_email", "apify_api_key")

# Old name in config.yaml → new name in settings.yaml
RENAMED = {
    "timeouts.api_seconds": "waits.api_seconds",
    "timeouts.scraper_seconds": "waits.website_seconds",
    "network.timeout_api": "waits.api_seconds",
    "network.timeout_scraper": "waits.website_seconds",
    "network.scraper_delay_seconds": "waits.pause_between_requests_seconds",
    "network.max_seconds_per_source": "limits.stop_source_after_seconds",
    "network.max_pages_per_source": "limits.max_pages_per_source",
    "network.max_concurrent": "limits.sources_at_once",
    "network.first_run_days": "first_run.days_back",
    "cache.ttl_passive_hours": "reuse_saved.job_results_hours",
    "cache.ttl_active_days": "reuse_saved.company_lists_days",
    "teamtailor.company_slugs": "teamtailor.companies",
    "careerjet.locale_code": "careerjet.search_country",
    "careerjet.user_agent": "careerjet.identify_as",
}


def read_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def split_secrets(old: dict) -> dict:
    """The secrets of an old config.yaml, in secrets.yaml's layout (empty values left out)."""
    secrets: dict = {}
    for section, keys in SECRET_KEYS.items():
        values = {k: (old.get(section) or {}).get(k) for k in keys}
        values = {k: v for k, v in values.items() if v}
        if values:
            secrets[section] = values
    for name, profile in (old.get("profiles") or {}).items():
        values = {k: (profile or {}).get(k) for k in PROFILE_SECRET_KEYS}
        values = {k: v for k, v in values.items() if v}
        if values:
            secrets.setdefault("profiles", {})[name] = values
    return secrets


def _leaves(data: dict, path: tuple = ()):
    for key, value in data.items():
        if isinstance(value, dict) and value:
            yield from _leaves(value, path + (key,))
        else:
            yield path + (key,), value


def _get(data: dict, dotted: str):
    for key in dotted.split("."):
        if not isinstance(data, dict) or key not in data:
            return None
        data = data[key]
    return data


def differences(old: dict, new: dict) -> list[str]:
    """Each value of the old config.yaml (secrets aside) that the new files hold differently."""
    lines = []
    for path, value in _leaves(old):
        if path[0] in SECRET_KEYS and path[-1] in SECRET_KEYS[path[0]]:
            continue
        if path[0] == "profiles" and path[-1] in PROFILE_SECRET_KEYS:
            continue
        dotted = ".".join(map(str, path))
        target = RENAMED.get(dotted, dotted)
        now = _get(new, target)
        if now != value:
            lines.append(f"  {dotted} = {value!r}   →   {target} is now {now!r}")
    return lines


def live_test() -> int:
    """SG_test + arbeitnow on a copy of the database and a temporary jobs folder."""
    tmp = Path(tempfile.mkdtemp(prefix="scout_live_"))
    env = dict(os.environ, SCOUT_RAW_JOBS_DIR=str(tmp / "raw_jobs"), SCOUT_DB_PATH=str(tmp / "scout.db"))
    real_db = PROJECT_ROOT / "data" / "scout.db"
    if real_db.exists():
        shutil.copy2(real_db, tmp / "scout.db")
    cmd = [sys.executable, str(PROJECT_ROOT / "scripts" / "run_jobs.py"), "--profile", "SG_test", "--source", "arbeitnow"]
    print(f"\nLive test: {' '.join(cmd[1:])}\n  (database copy and jobs folder in {tmp})\n")
    return subprocess.run(cmd, env=env, cwd=PROJECT_ROOT).returncode


def main() -> None:
    parser = argparse.ArgumentParser(description="Move config/config.yaml into the three config files, then a live test.")
    parser.add_argument("--no-test", action="store_true", help="Skip the live test")
    args = parser.parse_args()

    old_path = CONFIG_DIR / "config.yaml"
    secrets_path = CONFIG_DIR / "secrets.yaml"
    if secrets_path.exists():
        sys.exit(f"STOP: {secrets_path} already exists — nothing done.")
    if not old_path.exists():
        sys.exit(f"STOP: {old_path} not found — nothing to move.")

    old = read_yaml(old_path)
    secrets = split_secrets(old)
    with secrets_path.open("w", encoding="utf-8") as f:
        f.write("# Never committed. API keys, and each profile's name and email. Template: secrets.example.yaml\n")
        yaml.safe_dump(secrets, f, allow_unicode=True, sort_keys=False)
    names = [f"{s}.{k}" for s, v in secrets.items() if s != "profiles" for k in v]
    names += [f"profiles.{p}.{k}" for p, v in (secrets.get("profiles") or {}).items() for k in v]
    print(f"Written {secrets_path}: {', '.join(names) or '(no secret found)'}")

    new = {}
    for name in ("settings.yaml", "profiles.yaml"):
        new.update({k: v for k, v in read_yaml(CONFIG_DIR / name).items() if k != "profiles"})
    new["profiles"] = read_yaml(CONFIG_DIR / "profiles.yaml").get("profiles") or {}
    diff = differences(old, new)
    if diff:
        print("\nValues of config.yaml that settings.yaml / profiles.yaml hold differently (not changed — fix by hand if yours):")
        print("\n".join(diff))
    else:
        print("Every other value of config.yaml is the same in settings.yaml / profiles.yaml.")

    old_path.rename(CONFIG_DIR / "config.yaml.old")
    print(f"\nRenamed {old_path.name} → config.yaml.old (never committed; delete it when done).")

    if not args.no_test:
        sys.exit(live_test())


if __name__ == "__main__":
    main()
