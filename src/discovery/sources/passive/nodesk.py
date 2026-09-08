"""Nodesk — No RSS feed exists (all paths return 404 as of 2026-09-08).

The site is online but job listings appear JavaScript-rendered — no data in server HTML,
no RSS, no JSON API found. Needs Playwright (NEEDS_BROWSER) to be useful.
Kept as experimental placeholder until a browser-based scraper is built.
"""

import feedparser
import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "nodesk"
SOURCE_TIER = "experimental"  # No RSS exists — likely JS-rendered, needs Playwright; demoted 2026-09-08
MIN_EXPECTED_RESULTS = 2
NEEDS_BROWSER = False
NEEDS_VERIFICATION = True  # Replace with Playwright scraper approach

_RSS_URL = "https://nodesk.co/remote-jobs/feed/"
# Site blocks plain automated UAs — use a browser-like identity.
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
}


def _parse_rss_date(s: str) -> str | None:
    if not s:
        return None
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(s).date().isoformat()
    except Exception:
        return s[:10] if len(s) >= 10 else None


class NodeskSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        resp = requests.get(
            _RSS_URL,
            headers=_HEADERS,
            timeout=self.timeout_scraper,
            verify=False,
        )
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
        records = [dict(entry) for entry in feed.entries]

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        company = raw.get("company", "") or raw.get("author", "") or ""
        location = raw.get("location", "") or raw.get("job_location", "") or "Remote"

        tags = [t.get("term", "") for t in (raw.get("tags") or []) if t.get("term")]

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id") or raw.get("link", "")),
            "title": title,
            "company_name": company,
            "company_domain": None,
            "url": raw.get("link", ""),
            "location": location,
            "remote": True,  # Nodesk is a remote-only board
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": _parse_rss_date(raw.get("published") or raw.get("updated", "")),
            "date_found": date.today().isoformat(),
            "tags": tags,
            "raw_data": raw,
        }
