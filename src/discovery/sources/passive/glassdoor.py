"""glassdoor — NEEDS_BROWSER: ToS risk + auth-walled GraphQL. Do not scrape.

Probe 2026-09-08: Developer partner API (glassdoor.com/developer/index.htm) returns 404 — dead.
Internal search uses a GraphQL API requiring CSRF tokens from an authenticated session.
Scraping violates Glassdoor's ToS. Owned by Recruit Holdings (same as Indeed).
Status: confirmed NEEDS_BROWSER. ToS risk — do not scrape even with Playwright.
"""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "glassdoor"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.glassdoor.com/Job/jobs.htm"


class GlassdoorSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        raise NotImplementedError(
            "glassdoor requires a browser (NEEDS_BROWSER=True). "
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
            "remote": raw.get("remote", False),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "en",
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
