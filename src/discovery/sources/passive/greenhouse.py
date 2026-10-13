"""Greenhouse ATS pattern — E1 unauthenticated JSON per company token.

Covers all companies using Greenhouse. Add tokens to config/settings.yaml under
greenhouse.tokens or extend DEFAULT_TOKENS below.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "greenhouse"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_API_URL = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"

# Known companies on Greenhouse from source research
DEFAULT_TOKENS: dict[str, str] = {
    "typeform": "Typeform",
    "wallapop": "Wallapop",
    "newrelic": "New Relic",
    "gitlab": "GitLab",
    "remotecom": "Remote.com",
    "n26": "N26",
    "dataiku": "Dataiku",
    "doctolib": "Doctolib",
    "mirakl": "Mirakl",
}


class GreenhouseSource(BaseSource):

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("greenhouse", {}).get("tokens", {})
        return {**DEFAULT_TOKENS, **extra}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        headers = {"User-Agent": "scout-job-tool/1.0"}
        for token, company_name in self._tokens().items():
            try:
                resp = requests.get(
                    _API_URL.format(token=token),
                    params={"content": "true"},
                    headers=headers,
                    timeout=self.timeout_api,
                )
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                for job in resp.json().get("jobs", []):
                    job["_company_name"] = company_name
                    job["_token"] = token
                    records.append(job)
            except Exception as exc:
                print(f"  WARN [greenhouse/{token}]: {exc}")
            if self.enough_jobs(records):
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        location = (raw.get("location") or {}).get("name", "")
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("title", ""),
            "company_name": raw.get("_company_name", raw.get("_token", "")),
            "company_domain": None,
            "url": raw.get("absolute_url", ""),
            "location": location,
            "remote": "remote" in location.lower(),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": raw.get("language") or self._detect_language(raw.get("title", "")),
            "date_posted": (raw.get("first_published") or raw.get("updated_at") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [d.get("name", "") for d in (raw.get("departments") or []) if d.get("name")]
            + [o.get("name", "") for o in (raw.get("offices") or []) if o.get("name")],
            "description": self._clean_description(raw.get("content", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
