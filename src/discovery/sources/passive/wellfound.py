"""wellfound — NEEDS_BROWSER: no public API, strong anti-bot, ToS risk.

Probe 2026-09-08:
- wellfound.com/api → 404 (no public API)
- angel.co/api → legacy, no longer functional for job listings
- Official API confirmed dead since 2023; third-party scraping services exist
  (Apify actors) but are ToS-restricted and not suitable for scout.
- Site uses strong anti-bot protection (Cloudflare + JS challenge).
- Job search requires account login for full results.

Do NOT scrape Wellfound — high ToS violation risk and strong anti-bot measures.
Skip unless Wellfound releases a public API or an official partner integration.
"""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "wellfound"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://wellfound.com/jobs"


class WellfoundSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        raise NotImplementedError(
            "wellfound: no public API (confirmed 2026), strong anti-bot, ToS risk. "
            "Do not scrape. NEEDS_BROWSER=True — skip until official API available."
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
