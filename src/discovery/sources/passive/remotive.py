"""Remotive — E1 free JSON API, no auth. Max 4 calls/day enforced by us."""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "remotive"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "https://remotive.com/api/remote-jobs"
_CATEGORIES = ["product", "management-finance"]


class RemotiveSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        headers = {"User-Agent": "scout-job-tool/1.0"}
        for category in _CATEGORIES:
            resp = requests.get(
                _API_URL,
                params={"category": category, "limit": 100},
                headers=headers,
                timeout=self.timeout_api,
            )
            resp.raise_for_status()
            records.extend(resp.json().get("jobs", []))
            if self.enough_jobs(records):
                break

        self._save_cache(records)
        self.mark_fetch_complete()
        return records

    def normalize(self, raw: dict) -> dict:
        location = raw.get("candidate_required_location") or "Remote"
        salary_min, salary_max, salary_currency = self._parse_salary_range(raw.get("salary", ""))
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("title", ""),
            "company_name": raw.get("company_name", ""),
            "company_domain": None,
            "url": raw.get("url", ""),
            "location": location,
            "remote": True,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": (raw.get("publication_date") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []) + ([raw.get("job_type")] if raw.get("job_type") else []),
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
