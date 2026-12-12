"""Greenhouse ATS pattern — E1 unauthenticated JSON per company token.

Covers all companies using Greenhouse. Add tokens to config/settings.yaml under
greenhouse.tokens or extend DEFAULT_TOKENS below.

The board gives no work-type field, so remote / hybrid / on-site comes from the ad's own words
(title + description, `work_mode`), the location text only when the ad says nothing. A hybrid job
is tagged "(hybrid)" on its location and "hybrid" in its tags, kept like an on-site job
(`BaseSource._matches_profile`).
"""

import requests
from datetime import date

from discovery.base import NO_JOB_LIST, BaseSource
from discovery.dates import date_value
from discovery.work_mode import work_mode

SOURCE_NAME = "greenhouse"
SOURCE_TIER = "core"
NEEDS_BROWSER = False

_API_URL = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"

# Known companies on Greenhouse from source research
DEFAULT_TOKENS: dict[str, str] = {
    "typeform": "Typeform",
    "wallapop": "Wallapop",
    "newrelic": "New Relic",
    "gitlab": "GitLab",
    "n26": "N26",
    "dataiku": "Dataiku",
    "doctolib": "Doctolib",
    "mirakl": "Mirakl",
    "aircallioinc": "Aircall",
}


class GreenhouseSource(BaseSource):

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("greenhouse", {}).get("tokens", {})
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
            resp = requests.get(url, params={"content": "true"}, headers={"User-Agent": self.identify_as},
                                 timeout=self.timeout_api)
        resp.raise_for_status()
        answer = resp.json()
        # A board with no job: its answer's kind is said; one with no job list is not fetched.
        if self.empty_answer(f"board {token}", answer, data_list=("jobs",)) == NO_JOB_LIST:
            raise ValueError(NO_JOB_LIST)
        jobs = answer["jobs"]
        for job in jobs:
            job["_company_name"] = company_name
            job["_token"] = token
        return jobs

    def normalize(self, raw: dict) -> dict:
        location = (raw.get("location") or {}).get("name", "")
        title = raw.get("title", "")
        description = self._clean_description(raw.get("content", ""))
        mode = work_mode(title, description, site_says_remote="remote" in location.lower())
        if location and mode == "hybrid":
            location += " (hybrid)"
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": title,
            "company_name": raw.get("_company_name", raw.get("_token", "")),
            "company_domain": None,
            "url": raw.get("absolute_url", ""),
            "location": location,
            "remote": mode == "remote",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": raw.get("language") or self._detect_language(title),
            "date_posted": date_value(raw.get("first_published") or raw.get("updated_at")),
            "date_found": date.today().isoformat(),
            "tags": [d.get("name", "") for d in (raw.get("departments") or []) if d.get("name")]
            + [o.get("name", "") for o in (raw.get("offices") or []) if o.get("name")]
            + (["hybrid"] if mode == "hybrid" else []),
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
