"""Lever ATS pattern — E1 unauthenticated JSON per company token.

Add tokens to config/settings.yaml under lever.tokens or extend DEFAULT_TOKENS.

The location is written with the job's own country code (`country`) unless it already names one.
A remote job's applicant must live in that location's country (a Contentsquare "Madrid" posting:
"As an Account Executive based in Madrid, you will join our remote sales team"): REMOTE_PLACE_IS_RESIDENCE.

Remote / hybrid comes from the ad's own words (title + description, `work_mode`), the site's own
flag only when the ad says nothing: the work type (workplaceType: unspecified, on-site, remote, hybrid), else, when it
is unspecified, "remote" in the location (tag LOOSE_REMOTE). A hybrid job is tagged "(hybrid)" on its location and "hybrid"
in its tags, kept like an on-site job (`BaseSource._matches_profile`).
"""

import requests
from datetime import date

from discovery.base import NO_JOB_LIST, BaseSource
from discovery.dates import date_value
from discovery.places import with_country
from discovery.work_mode import LOOSE_REMOTE, work_mode

SOURCE_NAME = "lever"
SOURCE_TIER = "core"
NEEDS_BROWSER = False

_API_URL = "https://api.lever.co/v0/postings/{token}?mode=json"

DEFAULT_TOKENS: dict[str, str] = {
    "qonto": "Qonto",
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
        # A token with no job: its answer's kind is said; one with no job list is not fetched.
        if self.empty_answer(f"token {token}", jobs, data_list=()) == NO_JOB_LIST:
            raise ValueError(NO_JOB_LIST)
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
        title = raw.get("text", "")
        description = self._clean_description(
            "\n\n".join(
                p for p in [raw.get("opening"), raw.get("description"), raw.get("additional")] if p
            )
        )
        workplace_type = (raw.get("workplaceType") or "").lower()
        loose_remote = workplace_type in ("", "unspecified") and "remote" in location.lower()
        mode = (work_mode(title, description, site_says_remote=workplace_type == "remote" or loose_remote)
                or ("hybrid" if workplace_type == "hybrid" else None))
        if location and mode == "hybrid":
            location += " (hybrid)"
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": title,
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": raw.get("hostedUrl", ""),
            "location": location,
            "remote": mode == "remote",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": date_value(raw.get("createdAt")),
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []) + [
                t for t in [cats.get("commitment"), cats.get("team"), cats.get("department")] if t
            ] + (["hybrid"] if mode == "hybrid" else []) + ([LOOSE_REMOTE] if loose_remote else []),
            "description": description,
            "apply_url": raw.get("applyUrl"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
