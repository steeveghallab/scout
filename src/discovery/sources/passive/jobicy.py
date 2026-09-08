"""Jobicy — E1 free JSON API, no auth. Max 50 results per call."""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "jobicy"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "https://jobicy.com/api/v2/remote-jobs"


class JobicySource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        headers = {"User-Agent": "scout-job-tool/1.0"}
        resp = requests.get(
            _API_URL,
            params={"count": 50, "tag": "product manager scrum agile"},
            headers=headers,
            timeout=self.timeout_api,
            verify=False,
        )
        resp.raise_for_status()
        records = resp.json().get("jobs", [])

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("jobTitle", ""),
            "company_name": raw.get("companyName", ""),
            "company_domain": None,
            "url": raw.get("url", ""),
            "location": raw.get("jobGeo") or "Remote",
            "remote": True,
            "salary_min": raw.get("jobSalaryMin"),
            "salary_max": raw.get("jobSalaryMax"),
            "salary_currency": raw.get("jobSalaryCurrency"),
            "posting_language": "en",
            "date_posted": (raw.get("pubDate") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
