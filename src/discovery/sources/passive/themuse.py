"""The Muse — global job board, mostly tech/creative roles.

Public API — no key required. Rate-limited but sufficient for daily runs.
Category-based search (no keyword search). No salary data.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "themuse"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_BASE = "https://www.themuse.com/api/public/jobs"

# Categories confirmed working via live probe 2026-09-14.
# "Operations" and "Engineering" return 0 results — omitted.
_CATEGORIES = ["Product Management", "Project Management", "Business Operations", "Management"]

# The Muse returns 20 results per page; pages are 1-indexed
_PAGE_SIZE = 20
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}


class TheMuseSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records: list[dict] = []

        enough = False
        for category in _CATEGORIES:
            if enough:
                break
            for page in range(1, self.max_pages + 1):
                params: dict = {
                    "category": category,
                    "page": page,
                    "descending": "true",
                }

                try:
                    resp = requests.get(
                        _BASE,
                        params=params,
                        headers=_HEADERS,
                        timeout=self.timeout_api,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    batch = data.get("results", [])
                    if not batch:
                        break
                    records.extend(batch)
                    # The Muse reports page_count
                    enough = self.enough_jobs(records)
                    if page >= data.get("page_count", 1) or enough:
                        break
                except requests.RequestException as exc:
                    print(f"  WARN [themuse/{category} p{page}]: {exc}")
                    break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        company = raw.get("company") or {}
        refs = raw.get("refs") or {}
        locations = raw.get("locations") or []
        levels = raw.get("levels") or []
        categories = raw.get("categories") or []

        location_str = locations[0]["name"] if locations else ""
        is_remote = any("remote" in (loc.get("name") or "").lower() for loc in locations) or \
                    "remote" in (raw.get("name") or "").lower()

        pub_date = (raw.get("publication_date") or "")[:10] or None

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("name", ""),
            "company_name": company.get("name", ""),
            "company_domain": None,
            "url": refs.get("landing_page", ""),
            "location": location_str,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": pub_date,
            "date_found": date.today().isoformat(),
            "tags": [c["name"] for c in categories if c.get("name")] + [l["name"] for l in levels if l.get("name")],
            "description": self._clean_description(raw.get("contents", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
