"""The Turso database every run uses: `SCOUT_TURSO_DATABASE` when set, else `turso.database` of
config/settings.yaml (`test` or `prod`); its url and token are `turso.<database>_url` and
`turso.<database>_token` of config/secrets.yaml.

The connection takes the functions of src/db.py (upsert_job, set_last_complete_date, ...) as they are.
"""

import os

import turso_serverless

from config import load_config

DATABASES = ("test", "prod")


def database(config: dict) -> str | None:
    """The name of the database a run uses: `SCOUT_TURSO_DATABASE`, else `turso.database`."""
    return os.environ.get("SCOUT_TURSO_DATABASE") or (config.get("turso") or {}).get("database")


def connect(config: dict | None = None, target: str | None = None):
    """A connection to `target`, else to the database `SCOUT_TURSO_DATABASE` names, else `turso.database`,
    whose rows are read by column name; stops when that name is not `test` or `prod`, or when its url or token is empty."""
    config = config if config is not None else load_config()
    turso = config.get("turso") or {}
    target = target or database(config)
    if target not in DATABASES:
        raise SystemExit(f"turso.database is {target!r}: set it to test or prod in config/settings.yaml.")
    for setting in (f"{target}_url", f"{target}_token"):
        if not turso.get(setting):
            raise SystemExit(f"turso.{setting} is empty: set it in config/secrets.yaml "
                             f"(see config/secrets.example.yaml).")
    conn = turso_serverless.connect(turso[f"{target}_url"], auth_token=turso[f"{target}_token"])
    conn.row_factory = turso_serverless.Row     # rows read by column name, as sqlite3.Row
    return conn
