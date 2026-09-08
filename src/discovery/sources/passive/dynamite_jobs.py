"""Dynamite Jobs — Remote-only job board.

NEEDS_BROWSER: SPA — server HTML (79KB) contains only navigation, no job listings.
Job listings require JavaScript execution.
Probe date: 2026-09-08.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "dynamite_jobs"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.dynamitejobs.com/remote-jobs"


class DynamiteJobsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        raise NotImplementedError(
            "dynamite_jobs requires a browser (NEEDS_BROWSER=True). "
            "Install scout[browser] and implement Playwright fetch."
        )

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": raw.get("url") or "",
            "location": raw.get("location") or "Remote",
            "remote": True,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
