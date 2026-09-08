"""Jobspresso — RSS feed is dead (0 items as of 2026-09-08).

The site has ~20 live job listings on https://jobspresso.co/remote-jobs/ but their
WordPress RSS feed is empty. Needs HTML scraping (E4) to be useful.
Kept as experimental placeholder until a scraper is built.
"""

import feedparser
import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "jobspresso"
SOURCE_TIER = "experimental"  # RSS dead — needs HTML scraper (E4); demoted 2026-09-08
MIN_EXPECTED_RESULTS = 2
NEEDS_BROWSER = False
NEEDS_VERIFICATION = True  # Replace with scraper approach, not RSS

_RSS_URL = "https://jobspresso.co/job-listings/feed/"
_HEADERS = {"User-Agent": "scout-job-tool/1.0"}


def _parse_rss_date(s: str) -> str | None:
    if not s:
        return None
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(s).date().isoformat()
    except Exception:
        return s[:10] if len(s) >= 10 else None


class JobspressoSource(BaseSource):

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
        # WP Job Manager may expose company/location as custom tags
        company = raw.get("company", "") or raw.get("author", "") or ""
        location = (
            raw.get("location", "")
            or raw.get("job_location", "")
            or raw.get("georss_point", "")
            or "Remote"
        )

        combined = (title + " " + location).lower()
        is_remote = "remote" in combined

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
