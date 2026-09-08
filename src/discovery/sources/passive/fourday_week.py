"""4 Day Week — Remote jobs with 4-day week (4dayweek.io).

NEEDS_BROWSER: SPA — server HTML contains only nav links, no job listings.
Probe date: 2026-09-08.
"""

from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "fourday_week"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://4dayweek.io"


class FourdayWeekSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        raise NotImplementedError(
            "fourday_week requires a browser (NEEDS_BROWSER=True). "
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
