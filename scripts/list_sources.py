"""
scripts/list_sources.py — one line per source of config/sources.yaml: countries (or international),
market, languages, limits and wait.

Usage:
    python scripts/list_sources.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config import load_config, source_facts  # noqa: E402


def _shown(fact, empty: str) -> str:
    """A fact's value; `empty` for an empty list."""
    if not isinstance(fact, dict):
        return str(fact)
    value = fact["value"]
    if isinstance(value, list):
        return ", ".join(value) or empty
    return str(value)


def line(name: str, entry: dict, default_wait: float) -> str:
    facts = source_facts(entry)
    wait = entry.get("wait_seconds")
    wait = f"{wait} s" if wait is not None else f"{default_wait} s (default)"
    return (f"{name}: countries {_shown(facts['countries'], 'international')} | market {_shown(facts['market'], '')} | "
            f"languages {_shown(facts['languages'], 'any')} | published limits {_shown(facts['published'], '')} | "
            f"seen in runs {_shown(facts['seen_in_runs'], '')} | wait {wait}")


def main() -> None:
    config = load_config()
    default_wait = config["waits"]["pause_between_requests_seconds"]
    for name, entry in config["sources"].items():
        print(line(name, entry, default_wait))


if __name__ == "__main__":
    main()
