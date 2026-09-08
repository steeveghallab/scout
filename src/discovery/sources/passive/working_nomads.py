"""Working Nomads — E3 RSS feed, no auth required.

Pattern: RSS skeleton. Copy this for any feedparser-based source.
"""

import feedparser
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "working_nomads"
SOURCE_TIER = "experimental"  # site is now a JS SPA — RSS endpoint returns HTML, not XML
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = True

# Tag-filtered RSS feeds — one per relevant category
_RSS_FEEDS = [
    "https://www.workingnomads.com/remote-jobs?tag=product-management&format=rss",
    "https://www.workingnomads.com/remote-jobs?tag=scrum&format=rss",
]


class WorkingNomadsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen_ids = set()
        for feed_url in _RSS_FEEDS:
            feed = feedparser.parse(feed_url)
            if feed.get("status", 0) not in (200, 301, 302):
                print(f"  WARN [working_nomads]: feed returned status {feed.get('status')} for {feed_url}")
                continue
            for entry in feed.entries:
                entry_id = entry.get("id") or entry.get("link", "")
                if entry_id in seen_ids:
                    continue
                seen_ids.add(entry_id)
                records.append(dict(entry))

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id") or raw.get("link", ""),
            "title": raw.get("title", ""),
            "company_name": raw.get("author", ""),
            "company_domain": None,
            "url": raw.get("link", ""),
            "location": "Remote",
            "remote": True,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(raw.get("title", "")),
            "date_posted": (raw.get("published") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [t.get("term", "") if isinstance(t, dict) else str(t) for t in (raw.get("tags") or [])],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
