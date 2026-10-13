"""We Work Remotely — E3 RSS feeds. Two categories: product + management-finance."""

import feedparser
import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "weworkremotely"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

# Single all-jobs RSS (91 entries, includes Product + Management and Finance).
# Category-specific URLs (/categories/remote-<name>-jobs.rss) all return 301 with
# no Location header as of 2026-09 — the all-jobs feed is the only reliable endpoint.
_FEEDS = [
    "https://weworkremotely.com/remote-jobs.rss",
]
_HEADERS = {"User-Agent": "scout-job-tool/1.0"}


def _parse_rss_date(s: str) -> str | None:
    if not s:
        return None
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(s).date().isoformat()
    except Exception:
        return s[:10] if len(s) >= 10 else None


class WeworkremotelySource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        for url in _FEEDS:
            resp = requests.get(
                url,
                headers=_HEADERS,
                timeout=self.timeout_scraper,
            )
            resp.raise_for_status()
            feed = feedparser.parse(resp.content)
            for entry in feed.entries:
                records.append(dict(entry))
            if self.enough_jobs(records):
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        # WWR title format: "Company: Job Title" (confirmed live: "Reddit: Director, IP")
        title_raw = raw.get("title", "")
        company = raw.get("company", "")
        if not company:
            parts = title_raw.split(": ", 1)
            if len(parts) == 2:
                company = parts[0]
                title_raw = parts[1]

        location = raw.get("region", "") or "Remote"
        if location.lower() in ("anywhere in the world", "remote", "") and (raw.get("country") or raw.get("state")):
            location = ", ".join(p for p in [raw.get("state"), raw.get("country")] if p)
        tags = [t.get("term", "") for t in (raw.get("tags") or []) if t.get("term")]
        skills = raw.get("skills", "")
        if skills:
            tags += [s.strip() for s in skills.split(",") if s.strip()]

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id") or raw.get("link", "")),
            "title": title_raw.strip(),
            "company_name": company.strip(),
            "company_domain": None,
            "url": raw.get("link", ""),
            "location": location,
            "remote": True,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": _parse_rss_date(raw.get("published") or raw.get("updated", "")),
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": self._clean_description(
                raw.get("summary") or (raw.get("summary_detail") or {}).get("value", "")
            ),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
