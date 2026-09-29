"""4 Day Week — public JSON API.

Probe 2026-09-23: https://4dayweek.io/api/jobs returns clean JSON, no auth needed.
Fields: id (UUID), title, slug, company_name, work_arrangement, locations,
posted (unix timestamp), is_expired. Pagination: 25/page, has_more flag.
total=24864 (all-time), sorted newest-first.

Previous Playwright approach scraping div[data-testid='job-card'] is no longer needed.
"""

import logging
from datetime import date, datetime, timezone

import requests

from discovery.base import BaseSource

SOURCE_NAME = "fourday_week"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 20
NEEDS_BROWSER = False

_API_URL = "https://4dayweek.io/api/jobs"
_BASE_URL = "https://4dayweek.io"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}


def _location_str(locations: list) -> str:
    if not locations:
        return "Remote"
    for loc in locations:
        if loc.get("city"):
            country = loc.get("country", "")
            return f"{loc['city']}, {country}" if country else loc["city"]
    return locations[0].get("country", "Remote")


class FourDayWeekSource(BaseSource):
    DETAIL_DELAY_SECONDS = 1.0  # 4dayweek.io answers 429 to fast detail requests

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        page = 1

        while page <= self.max_pages:
            try:
                resp = requests.get(
                    _API_URL,
                    params={"page": page},
                    headers=_HEADERS,
                    timeout=self.timeout_api,
                )
            except requests.exceptions.Timeout:
                logging.warning("fourday_week: timeout on page %d", page)
                break

            if resp.status_code in (403, 404, 429):
                logging.warning("fourday_week: HTTP %d on page %d", resp.status_code, page)
                break
            resp.raise_for_status()

            try:
                data = resp.json()
            except Exception:
                logging.warning("fourday_week: invalid JSON on page %d", page)
                break

            for job in data.get("jobs", []):
                if job.get("is_expired"):
                    continue
                slug = job.get("slug", "")
                records.append({
                    "external_id": job.get("id", ""),
                    "title": job.get("title", ""),
                    "company_name": job.get("company_name", ""),
                    "slug": slug,
                    "url": f"{_BASE_URL}/job/{slug}" if slug else "",
                    "location": _location_str(job.get("locations", [])),
                    "remote": job.get("work_arrangement") == "remote",
                    "posted_ts": job.get("posted"),
                    "tags": [s["name"] for s in job.get("stack", []) if s.get("name")],
                })

            if not data.get("has_more", False):
                break
            page += 1

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""
        posted_ts = raw.get("posted_ts")
        try:
            date_posted = datetime.fromtimestamp(posted_ts, tz=timezone.utc).date().isoformat() if posted_ts else None
        except (OSError, ValueError, TypeError):
            date_posted = None

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": raw.get("location") or "Remote",
            "remote": raw.get("remote", True),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": raw.get("tags", []),
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
