"""Welcome to the Jungle — DEAD (requires account).

WTTJ replaced their public job search with a profile-matching funnel in 2026.
Anonymous job browsing is no longer available. All URL patterns (/en/jobs?query=...)
return a landing page asking users to create an account. No job cards render
without login. Confirmed 2026-09-09 via Playwright screenshot + network inspection.
"""

from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "wttj"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = True


class WTTJSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: WTTJ requires account login — public job search removed in 2026")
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
