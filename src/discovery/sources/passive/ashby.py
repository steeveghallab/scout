"""Ashby ATS pattern — E1 unauthenticated JSON per company token.

Add tokens to config/settings.yaml under ashby.tokens or extend DEFAULT_TOKENS.

The job's work type (workplaceType: Remote, Hybrid, OnSite) decides remote, hybrid or on-site; its remote flag
(isRemote, set on hybrid jobs too: tag LOOSE_REMOTE) only when the work type is empty; the ad's words (`work_mode`)
only when both are empty, except that a job the site sets remote is on-site when its ad puts it at a set place all
week. Its location is every place of the job (location, secondaryLocations), joined by ";", each written
with the country the site gives it (address.postalAddress.addressCountry) unless it names one. A remote job's
applicants must live in the countries of its places (the job page's applicantLocationRequirements: Preply "Kyiv",
Ukraine): REMOTE_PLACE_IS_RESIDENCE.

The board is asked with its pay (includeCompensation=true): the job's Salary of its summary
(compensation.summaryComponents) is its pay, its interval ("1 YEAR") its period.
"""

import requests
from datetime import date

from discovery.base import NO_JOB_LIST, BaseSource
from discovery.places import with_country
from discovery.work_mode import LOOSE_REMOTE, work_mode

SOURCE_NAME = "ashby"
SOURCE_TIER = "core"
NEEDS_BROWSER = False

_API_URL = "https://api.ashbyhq.com/posting-api/job-board/{token}"
_WORK_TYPES = {"Remote": "remote", "Hybrid": "hybrid", "OnSite": None}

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
    "ramp": "Ramp",
    "doctolib": "Doctolib",
}


class AshbySource(BaseSource):
    REMOTE_PLACE_IS_RESIDENCE = True   # the job page's applicantLocationRequirements are its places' countries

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
            resp = requests.get(url, params={"includeCompensation": "true"}, headers={"User-Agent": self.identify_as},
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
        description = self._clean_description(raw.get("descriptionHtml") or raw.get("descriptionPlain", ""))
        loose_remote = False
        if raw.get("workplaceType") in _WORK_TYPES:
            mode = _WORK_TYPES[raw["workplaceType"]]
        elif raw.get("isRemote") is not None:
            mode = "remote" if raw["isRemote"] else None
            loose_remote = mode == "remote"
        else:
            mode = work_mode(raw.get("title", ""), description)
        if mode == "remote" and work_mode(raw.get("title", ""), description or "") == "onsite":
            mode, loose_remote = "onsite", False
        places = [with_country(p.get("location"), ((p.get("address") or {}).get("postalAddress") or {}).get(
            "addressCountry")) for p in [raw] + (raw.get("secondaryLocations") or [])]
        location = "; ".join(dict.fromkeys(p for p in places if p))
        salary_min, salary_max, salary_currency, salary_tag = self._salary_by_period(_pay(raw))
        if location and mode == "hybrid":
            location += " (hybrid)"
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": raw.get("title", ""),
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": raw.get("jobUrl", ""),
            "location": location,
            "remote": mode == "remote",
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(raw.get("title", "")),
            "date_posted": (raw.get("publishedAt") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [t for t in [raw.get("department"), raw.get("team"), raw.get("employmentType"),
                                 "hybrid" if mode == "hybrid" else None,
                                 LOOSE_REMOTE if loose_remote else None, salary_tag] if t],
            "description": description,
            "apply_url": raw.get("applyUrl"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }


def _pay(raw: dict) -> dict:
    """The job's Salary component of its pay summary, as `_salary_by_period` reads it ("1 YEAR": unit "year")."""
    components = (raw.get("compensation") or {}).get("summaryComponents") or []
    salary = next((c for c in components if c.get("compensationType") == "Salary"), {})
    return {"min": salary.get("minValue"), "max": salary.get("maxValue"), "currency": salary.get("currencyCode"),
            "unit": (salary.get("interval") or "").removeprefix("1 ").lower()}
