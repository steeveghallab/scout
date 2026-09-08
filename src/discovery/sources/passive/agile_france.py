"""agile_france — SKIPPED: domain agilefrance.fr is for sale (Dovendi domain broker).
No longer a real organisation website. Probe date: 2026-09-08."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "agile_france"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.agilefrance.fr/"


class AgileFranceSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        raise NotImplementedError(
            "agile_france requires a browser (NEEDS_BROWSER=True). "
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
