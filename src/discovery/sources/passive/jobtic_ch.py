"""Jobtic.ch — DEAD (headless browser detection).

Jobtic.ch detects headless Chromium and refuses to render job listings,
showing "This site requires JavaScript to function properly" even when
Playwright is active with JS enabled. All URL patterns tested return only
magazine carousel articles, never job cards. Company pages also blocked.
Confirmed 2026-09-09 — no workaround found without full non-headless browser.
"""

from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "jobtic_ch"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = True


class JobticChSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: anti-bot headless detection — job listings never render")
        return []

    def normalize(self, raw: dict) -> dict:
        return {
            "source": SOURCE_NAME,
            "external_id": None,
            "title": "",
            "company_name": "",
            "company_domain": None,
            "url": "",
            "location": "",
            "remote": False,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": None,
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
