"""Ashby ATS pattern — E1 unauthenticated JSON per company token.

Add tokens to config/settings.yaml under ashby.tokens or extend DEFAULT_TOKENS.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "ashby"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 0
NEEDS_BROWSER = False

_API_URL = "https://api.ashbyhq.com/posting-api/job-board/{token}"

DEFAULT_TOKENS: dict[str, str] = {
    "perk": "TravelPerk",
    "preply": "Preply",
    "docplanner": "Docplanner",
    "alan": "Alan",
    "spendesk": "Spendesk",
    "pennylane": "Pennylane",
    "backmarket": "Back Market",
    "voodoo": "Voodoo",
    "sorare": "Sorare",
    "kaizen": "Kaizen Gaming",
    "ramp": "Ramp",  # verified live 2026-09-11 — 143 open postings
}


class AshbySource(BaseSource):

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("ashby", {}).get("tokens", {})
        return {**DEFAULT_TOKENS, **extra}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        # Each board is one search (run_search): a board that fails or is over its time limit is printed and
        # listed as not fetched, the next board still runs, and the fetch is neither complete nor cached.
        records = []
        cut_short = False
        for token, company_name in self._tokens().items():
            records += self.run_search(f"board {token}", lambda: self._board(token, company_name)) or []
            if self.enough_jobs(records):
                cut_short = True   # max_jobs_per_source: the other boards were not read
                break

        if not cut_short:
            self.mark_fetch_complete()   # every board was read (not when one failed: search_not_fetched)
        self._save_cache(records)
        return records

    def _board(self, token: str, company_name: str) -> list[dict]:
        """One company's whole board (one request): every job, with its company name and token."""
        url = _API_URL.format(token=token)
        with self.site_request(url):
            resp = requests.get(url, headers={"User-Agent": self.identify_as}, timeout=self.timeout_api)
        resp.raise_for_status()
        jobs = resp.json()["jobs"]
        for job in jobs:
            job["_company_name"] = company_name
            job["_token"] = token
        return jobs

    def normalize(self, raw: dict) -> dict:
        workplace_type = (raw.get("workplaceType") or "").lower()
        is_remote = bool(raw.get("isRemote")) or workplace_type == "remote"
        # A remote job's applicants may live in any of its places (the job page's applicantLocationRequirements).
        places = [raw.get("location") or ""] + [p.get("location") for p in raw.get("secondaryLocations") or [] if p.get("location")]
        location = " - ".join(p for p in places if p) if is_remote else raw.get("location", "")
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": raw.get("title", ""),
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": raw.get("jobUrl", ""),
            "location": location,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(raw.get("title", "")),
            "date_posted": (raw.get("publishedAt") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [t for t in [raw.get("department"), raw.get("team"), raw.get("employmentType")] if t],
            "description": self._clean_description(raw.get("descriptionHtml") or raw.get("descriptionPlain", "")),
            "apply_url": raw.get("applyUrl"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
