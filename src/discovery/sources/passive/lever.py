"""Lever ATS pattern — E1 unauthenticated JSON per company token.

Add tokens to config/settings.yaml under lever.tokens or extend DEFAULT_TOKENS.

The location is written with the job's own country code (`country`) unless it already names one.
A remote job's applicant must live in that location's country (a Contentsquare "Madrid" posting:
"As an Account Executive based in Madrid, you will join our remote sales team"): REMOTE_PLACE_IS_RESIDENCE.
"""

import requests
from datetime import date

from discovery.base import BaseSource
from discovery.places import with_country

SOURCE_NAME = "lever"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_API_URL = "https://api.lever.co/v0/postings/{token}?mode=json"

DEFAULT_TOKENS: dict[str, str] = {
    # "thiga": "Thiga",  # moved ATS — token stale as of 2026-09-07
    # "ledger": "Ledger",  # left Lever — token stale as of 2026-10-29 (own site at careers.ledger.com)
    "qonto": "Qonto",
    "aircall": "Aircall",
    "contentsquare": "Contentsquare",
    "swile": "Swile",
    "pigment": "Pigment",
    "doctrine": "Doctrine",
    "agicap": "Agicap",
    "malt": "Malt",
}


class LeverSource(BaseSource):
    REMOTE_PLACE_IS_RESIDENCE = True   # the location is where the applicant must live, not just an office

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("lever", {}).get("tokens", {})
        return {**DEFAULT_TOKENS, **extra}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        # Each token is one search (run_search): a token that fails is printed and listed as not fetched,
        # the next token still runs, and the fetch is neither complete nor cached.
        records = []
        cut_short = False
        for token, company_name in self._tokens().items():
            records += self.run_search(f"token {token}", lambda: self._postings(token, company_name)) or []
            if self.enough_jobs(records):
                cut_short = True   # max_jobs_per_source: the other tokens were not read
                break

        if not cut_short:
            self.mark_fetch_complete()   # every token was read (not when one failed: search_not_fetched)
        self._save_cache(records)
        return records

    def _postings(self, token: str, company_name: str) -> list[dict]:
        """One company's whole board (one request): every job, with its company name and token."""
        url = _API_URL.format(token=token)
        with self.site_request(url):
            resp = requests.get(url, headers={"User-Agent": self.identify_as}, timeout=self.timeout_api)
        resp.raise_for_status()
        jobs = resp.json()
        for job in jobs:
            job["_company_name"] = company_name
            job["_token"] = token
        return jobs

    def normalize(self, raw: dict) -> dict:
        cats = raw.get("categories") or {}
        all_locations = cats.get("allLocations") or []
        # The company's own country is right only for a single bare place; attached to several, it
        # would land on a place it does not name and make that place unresolvable instead of far.
        if len(all_locations) > 1:
            location = "; ".join(all_locations)
        else:
            location = with_country(cats.get("location", ""), raw.get("country")) or ""
        workplace_type = (raw.get("workplaceType") or "").lower()
        is_remote = workplace_type == "remote" or "remote" in location.lower()
        description = self._clean_description(
            "\n\n".join(
                p for p in [raw.get("opening"), raw.get("description"), raw.get("additional")] if p
            )
        )
        created_at = raw.get("createdAt")
        date_posted = None
        if isinstance(created_at, (int, float)):
            from datetime import datetime
            date_posted = datetime.fromtimestamp(created_at / 1000).date().isoformat()
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": raw.get("text", ""),
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": raw.get("hostedUrl", ""),
            "location": location,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(raw.get("text", "")),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []) + [
                t for t in [cats.get("commitment"), cats.get("team"), cats.get("department")] if t
            ],
            "description": description,
            "apply_url": raw.get("applyUrl"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
