"""Recruitee ATS pattern — E1 unauthenticated JSON per company subdomain token.

Add tokens to config/settings.yaml under recruitee.tokens: {token: "Company Name"}
An offer can have several work models at once (remote, hybrid, on_site): each is offered. The ad's words decide
(`work_mode`); when they say nothing, remote when it is offered, else hybrid. Its location is every place of
`locations`, joined by ";".
"""

import requests
from datetime import date

from discovery.base import BaseSource
from discovery.dates import date_value
from discovery.work_mode import work_mode

SOURCE_NAME = "recruitee"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_API_URL = "https://{token}.recruitee.com/api/offers/"

DEFAULT_TOKENS: dict[str, str] = {
    "holded": "Holded",
}


class RecruiteeSource(BaseSource):

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("recruitee", {}).get("tokens", {})
        return {**DEFAULT_TOKENS, **extra}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        # A company whose list is not read is printed and listed as not fetched (run_search): the other
        # companies still run, and the fetch is neither reported complete nor cached.
        records = []
        cut_short = False
        for token, company_name in self._tokens().items():
            records += self.run_search(f"company {token}", lambda: self._offers(token, company_name)) or []
            if self.enough_jobs(records):
                cut_short = True   # max_jobs_per_source: the other companies were not read
                break

        if not cut_short:
            self.mark_fetch_complete()   # every company was read (not when one failed: search_not_fetched)
        self._save_cache(records)
        return records

    def _offers(self, token: str, company_name: str) -> list[dict]:
        """One company's search: every offer it lists, in one answer."""
        url = _API_URL.format(token=token)
        with self.site_request(url):
            resp = requests.get(url, headers={"User-Agent": self.identify_as}, timeout=self.timeout_api)
        resp.raise_for_status()
        answer = resp.json()
        offers = answer.get("offers") if isinstance(answer, dict) else None
        if not isinstance(offers, list):
            raise RuntimeError(f"no list of offers in the answer ({url}): {str(answer)[:200]}")
        for job in offers:
            job["_company_name"] = company_name
            job["_token"] = token
        return offers

    def normalize(self, raw: dict) -> dict:
        salary = raw.get("salary") or {}
        description = self._clean_description(
            "\n\n".join(
                p for p in [raw.get("description"), raw.get("requirements")] if p
            ) or raw.get("sharing_description", "")
        )
        mode = (work_mode(raw.get("title", ""), description, site_says_remote=bool(raw.get("remote")))
                or ("hybrid" if raw.get("hybrid") else None))
        places = (", ".join(filter(None, [p.get("city"), p.get("country")])) for p in raw.get("locations") or [raw])
        location = "; ".join(dict.fromkeys(p for p in places if p))
        if location and mode == "hybrid":
            location += " (hybrid)"
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("title", ""),
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": raw.get("url") or raw.get("careers_url", ""),
            "location": location,
            "remote": mode == "remote",
            "salary_min": salary.get("min"),
            "salary_max": salary.get("max"),
            "salary_currency": salary.get("currency"),
            "posting_language": self._detect_language(raw.get("title", "")),
            "date_posted": date_value(raw.get("published_at") or raw.get("created_at")),
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []) + [
                t for t in [
                    raw.get("department"),
                    raw.get("employment_type_code"),
                    raw.get("experience_code"),
                    raw.get("category_code"),
                    "hybrid" if mode == "hybrid" else None,
                ] if t
            ],
            "description": description,
            "apply_url": raw.get("careers_apply_url"),
            "contact_email": raw.get("mailbox_email"),
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
