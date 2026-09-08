"""indeed_fr — NEEDS_BROWSER: ToS risk + strong anti-bot. Do not scrape.

Probe 2026-09-08: Same findings as indeed_es. Publisher API returns 403.
No public job search API. ToS prohibits automated access.
Status: confirmed NEEDS_BROWSER. ToS risk — do not scrape even with Playwright.
"""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "indeed_fr"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://fr.indeed.com/jobs?q=product+manager"


class IndeedFrSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        raise NotImplementedError(
            "indeed_fr requires a browser (NEEDS_BROWSER=True). "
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
            "location": raw.get("location") or "France",
            "remote": raw.get("remote", False),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "fr",
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
