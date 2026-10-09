"""Client for the Convex dev deployment (`convex.dev_url`, `convex.dev_key` of config/secrets.yaml).

The deploy key is set as admin auth, so the client can call internal functions.
"""

from convex import ConvexClient

from config import load_config


def dev_client(config: dict | None = None) -> ConvexClient:
    """A ConvexClient for the dev deployment; stops when `dev_url` or `dev_key` is empty."""
    convex = (config if config is not None else load_config()).get("convex") or {}
    for setting in ("dev_url", "dev_key"):
        if not convex.get(setting):
            raise SystemExit(f"convex.{setting} is empty: set it in config/secrets.yaml "
                             f"(see config/secrets.example.yaml).")
    client = ConvexClient(convex["dev_url"])
    client.set_admin_auth(convex["dev_key"])
    return client
