"""Tecnoempleo — Spain's largest tech job board. No accessible RSS or API (2026-09-08).

All RSS URL patterns return 404. No RSS link found on their site. No public JSON API.
Job listings are likely dynamically rendered — needs HTML scraping (E4) to be useful.
Kept as experimental placeholder until a scraper is built.
"""

import feedparser
import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "tecnoempleo"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

NEEDS_VERIFICATION = True

# NEEDS_VERIFICATION: replace with confirmed URL before enabling.
_RSS_URL = "https://www.tecnoempleo.com/rss/ofertas-trabajo.rss"
_HEADERS = {"User-Agent": "scout-job-tool/1.0"}


def _parse_rss_date(s: str) -> str | None:
    if not s:
        return None
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(s).date().isoformat()
    except Exception:
        return s[:10] if len(s) >= 10 else None


class TecnoempleoSource(BaseSource):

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
        location = raw.get("location", "") or raw.get("job_location", "") or "Spain"

        combined = (title + " " + location).lower()
        is_remote = "remoto" in combined or "remote" in combined or "teletrabajo" in combined

        tags = [t.get("term", "") for t in (raw.get("tags") or []) if t.get("term")]

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id") or raw.get("link", "")),
            "title": title,
            "company_name": company,
            "company_domain": None,
            "url": raw.get("link", ""),
            "location": location,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": _parse_rss_date(raw.get("published") or raw.get("updated", "")),
            "date_found": date.today().isoformat(),
            "tags": tags,
            "raw_data": raw,
        }
