"""lennys_jobs — NEEDS_BROWSER: SPA, job listings are client-side rendered.

Probe 2026-09-08: __NEXT_DATA__ present but pageProps contains only {partner, _clerkSatellite,
heroLogos} — no job data. Page has only 2 links (/ and trueup.io). Jobs are loaded
client-side via React after hydration. No server-rendered job content accessible.
Requires Playwright to render the job listing section.
"""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "lennys_jobs"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.lennysjobs.com/"


class LennysJobsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        raise NotImplementedError(
            "lennys_jobs requires a browser (NEEDS_BROWSER=True). "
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
