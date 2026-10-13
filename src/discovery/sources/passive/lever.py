"""Lever ATS pattern — E1 unauthenticated JSON per company token.

Add tokens to config/settings.yaml under lever.tokens or extend DEFAULT_TOKENS.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "lever"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_API_URL = "https://api.lever.co/v0/postings/{token}?mode=json"

DEFAULT_TOKENS: dict[str, str] = {
    # "thiga": "Thiga",  # moved ATS — token stale as of 2026-09-07
    "qonto": "Qonto",
    "aircall": "Aircall",
    "contentsquare": "Contentsquare",
    "ledger": "Ledger",
    "swile": "Swile",
    "pigment": "Pigment",
    "doctrine": "Doctrine",
    "agicap": "Agicap",
    "malt": "Malt",
}


class LeverSource(BaseSource):

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("lever", {}).get("tokens", {})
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
                )
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                for job in resp.json():
                    job["_company_name"] = company_name
                    job["_token"] = token
                    records.append(job)
            except Exception as exc:
                print(f"  WARN [lever/{token}]: {exc}")
            if self.enough_jobs(records):
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        cats = raw.get("categories") or {}
        all_locations = cats.get("allLocations") or []
        location = ", ".join(all_locations) if len(all_locations) > 1 else cats.get("location", "")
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
