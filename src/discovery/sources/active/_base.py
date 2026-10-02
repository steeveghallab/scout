"""Shared helpers for active-track source plugins.

Active sources return company records directly (no per-profile keep-filter,
unlike passive job sources — a company directory isn't scoped to job
keywords/locations). A saved list is reused for `reuse_saved.company_lists_days`, so the cache file uses a
stable per-source name (not date-stamped) and freshness is checked via the
file's mtime instead of matching today's exact date.
"""

import json
import re
from datetime import datetime, timedelta
from pathlib import Path



def cache_path(cache_dir: str, source_name: str) -> Path:
    d = Path(cache_dir)
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{source_name}.json"


def load_cache(cache_dir: str, source_name: str, max_age_days: float = 7) -> list[dict] | None:
    path = cache_path(cache_dir, source_name)
    if not path.exists():
        return None
    age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
    if age > timedelta(days=max_age_days):
        return None
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def save_cache(cache_dir: str, source_name: str, records: list[dict]) -> None:
    if not records:
        return
    with cache_path(cache_dir, source_name).open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, default=str)


def norm_name(name: str) -> str:
    """Lowercase, strip punctuation/whitespace — fallback dedup key when no domain."""
    text = (name or "").lower()
    text = re.sub(r"[^\w\s]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def norm_domain(value: str) -> str | None:
    """Normalize a domain, whether given a full URL or an already-bare domain string.

    Handles both because callers pass either shape: a plugin's own raw `website` field
    (a full URL, e.g. frenchtech120.py) or an already-extracted `domain` field being
    re-normalized for a dedup-key lookup (scripts/run_companies.py) — the latter must
    still work even though it has no scheme to match against.
    """
    if not value:
        return None
    text = value.strip()
    m = re.match(r"^https?://", text, re.I)
    if m:
        m2 = re.search(r"https?://(?:www\.)?([^/]+)", text, re.I)
        return m2.group(1).lower() if m2 else None
    return re.sub(r"^www\.", "", text, flags=re.I).lower().rstrip("/")
