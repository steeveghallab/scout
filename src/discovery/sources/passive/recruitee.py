"""Recruitee ATS pattern — E1 unauthenticated JSON per company subdomain token.

Add tokens to config/settings.yaml under recruitee.tokens: {token: "Company Name"}
"""

import requests
from datetime import date

from discovery.base import BaseSource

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

        tokens = self._tokens()
        if not tokens:
            return []

        records = []
        headers = {"User-Agent": "scout-job-tool/1.0"}
        for token, company_name in tokens.items():
            try:
                resp = requests.get(
                    _API_URL.format(token=token),
                    headers=headers,
                    timeout=self.timeout_api,
                )
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                for job in resp.json().get("offers", []):
                    job["_company_name"] = company_name
                    job["_token"] = token
                    records.append(job)
            except Exception as exc:
                print(f"  WARN [recruitee/{token}]: {exc}")
            if self.enough_jobs(records):
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        city = raw.get("city") or ""
        country = raw.get("country") or ""
        location = ", ".join(filter(None, [city, country]))
        salary = raw.get("salary") or {}
        description = self._clean_description(
            "\n\n".join(
                p for p in [raw.get("description"), raw.get("requirements")] if p
            ) or raw.get("sharing_description", "")
        )
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("title", ""),
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": raw.get("url") or raw.get("careers_url", ""),
            "location": location,
            "remote": bool(raw.get("remote")),
            "salary_min": salary.get("min"),
            "salary_max": salary.get("max"),
            "salary_currency": salary.get("currency"),
            "posting_language": self._detect_language(raw.get("title", "")),
            "date_posted": (raw.get("created_at") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []) + [
                t for t in [
                    raw.get("department"),
                    raw.get("employment_type_code"),
                    raw.get("experience_code"),
                    raw.get("category_code"),
                    "hybrid" if raw.get("hybrid") else None,
                ] if t
            ],
            "description": description,
            "apply_url": raw.get("careers_apply_url"),
            "contact_email": raw.get("mailbox_email"),
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
