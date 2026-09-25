"""Working Nomads — public JSON API, no auth.

`/api/exposed_jobs/` returns a flat list of ~58 recent remote jobs across categories
(Development, Marketing, Sales, Administration…). Verified 2026-09-25. The site's own
product-management pages are behind a premium paywall, and the `?category=` parameter of
this endpoint is ignored — so every run fetches the same list and the keep filter does the rest.
"""

import re
import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "working_nomads"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_API_URL = "https://www.workingnomads.com/api/exposed_jobs/"


class WorkingNomadsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        resp = requests.get(_API_URL, headers={"User-Agent": "scout-job-tool/1.0"},
                            timeout=self.timeout_api)
        resp.raise_for_status()

        records = [r for r in resp.json() if isinstance(r, dict) and r.get("url")]

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        url = raw.get("url", "")
        match = re.search(r"/job/go/(\d+)", url)
        tags = [t.strip() for t in (raw.get("tags") or "").split(",") if t.strip()]
        return {
            "source": SOURCE_NAME,
            "external_id": match.group(1) if match else url,
            "title": raw.get("title", ""),
            "company_name": raw.get("company_name", ""),
            "company_domain": None,
            "url": url,
            "location": raw.get("location") or "Remote",
            "remote": True,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "en",
            "date_posted": (raw.get("pub_date") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
