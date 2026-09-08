"""Personio ATS pattern — E1 unauthenticated XML per company subdomain token.

Add tokens to config.yaml under personio.tokens: {token: "Company Name"}
"""

import requests
import xml.etree.ElementTree as ET
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "personio"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_API_URLS = [
    "https://{token}.jobs.personio.com/xml",
    "https://{token}.jobs.personio.de/xml",
]

DEFAULT_TOKENS: dict[str, str] = {
    "fever": "Fever",
    "preply": "Preply",
}


class PersonioSource(BaseSource):

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("personio", {}).get("tokens", {})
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
            fetched = False
            for url_template in _API_URLS:
                try:
                    resp = requests.get(
                        url_template.format(token=token),
                        headers=headers,
                        timeout=self.timeout_api,
                        verify=False,
                    )
                    if resp.status_code == 404:
                        continue
                    resp.raise_for_status()
                    root = ET.fromstring(resp.content)
                    for pos_el in root.findall(".//position"):
                        job = {child.tag: (child.text or "").strip() for child in pos_el if child.tag != "jobDescriptions"}
                        job["_company_name"] = company_name
                        job["_token"] = token
                        records.append(job)
                    fetched = True
                    break
                except Exception as exc:
                    print(f"  WARN [personio/{token}]: {exc}")
            if not fetched:
                print(f"  WARN [personio/{token}]: no valid endpoint found")

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        office = raw.get("office") or ""
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": raw.get("name", ""),
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": raw.get("url") or f"https://{raw.get('_token','')}.jobs.personio.com/{raw.get('id','')}",
            "location": office,
            "remote": "remote" in office.lower(),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(raw.get("name", "")),
            "date_posted": (raw.get("createdAt") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
