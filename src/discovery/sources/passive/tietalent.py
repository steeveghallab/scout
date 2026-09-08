"""tietalent — NEEDS_BROWSER: candidate job listings are login-gated.

Probe 2026-09-08:
- tietalent.com/jobs → B2B marketing page (no job listings)
- tietalent.com/app/en/jobs → Next.js SPA shell, requires account login to see listings
- tietalent.com/en/talents → confirms candidate job search exists but requires profile creation
- No public API found; developer docs reference an internal REST API for B2B partners only

TieTalent is a Swiss tech-focused board that has heavily pivoted toward B2B data intelligence
(Candidate Intelligence, Talent Update, Bypass Monitor). Candidate-facing job search requires
an account. No public unauthenticated access to job listings confirmed as of 2026-09-08.

Skip until a partner API key or authenticated browser flow is available.
"""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "tietalent"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://tietalent.com/app/en/jobs"


class TietalentSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        raise NotImplementedError(
            "tietalent: candidate job listings require account login. "
            "NEEDS_BROWSER=True — implement authenticated Playwright flow "
            "or obtain a partner API key."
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
            "location": raw.get("location") or "Switzerland",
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
