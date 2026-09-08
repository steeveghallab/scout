"""SmartRecruiters ATS pattern — E1 unauthenticated JSON per company token.

Add tokens to config.yaml under smartrecruiters.tokens or extend DEFAULT_TOKENS.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "smartrecruiters"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_API_URL = "https://api.smartrecruiters.com/v1/companies/{token}/postings"

DEFAULT_TOKENS: dict[str, str] = {
    "DeliveryHero": "Glovo / Delivery Hero",
    "Wallbox": "Wallbox",
}


class SmartRecruitersSource(BaseSource):

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("smartrecruiters", {}).get("tokens", {})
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
                    headers=headers,
                    timeout=self.timeout_api,
                    verify=False,
                )
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                for job in resp.json().get("content", []):
                    job["_company_name"] = company_name
                    job["_token"] = token
                    records.append(job)
            except Exception as exc:
                print(f"  WARN [smartrecruiters/{token}]: {exc}")

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        location = raw.get("location") or {}
        loc_str = ", ".join(filter(None, [location.get("city"), location.get("country")]))
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": raw.get("name", ""),
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": f"https://jobs.smartrecruiters.com/{raw.get('_token', '')}/{raw.get('id', '')}",
            "location": loc_str,
            "remote": bool(location.get("remote")),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(raw.get("name", "")),
            "date_posted": (raw.get("releasedDate") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
