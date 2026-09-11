"""RemoteOK — E1 free JSON API, no auth required.

Pattern: API skeleton. Copy this for any source with a clean JSON endpoint.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "remoteok"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_API_URL = "https://remoteok.com/api"


class RemoteOKSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        headers = {"User-Agent": "scout-job-tool/1.0"}
        resp = requests.get(_API_URL, headers=headers, timeout=self.timeout_api, verify=False)
        resp.raise_for_status()

        data = resp.json()
        # First element is a legal/attribution notice dict — skip it
        records = [r for r in data if isinstance(r, dict) and r.get("id")]

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        url = raw.get("url", "")
        domain = url.split("/")[2] if url.startswith("http") else None
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("position", ""),
            "company_name": raw.get("company", ""),
            "company_domain": domain,
            "url": url,
            "location": raw.get("location") or "Remote",
            "remote": True,
            "salary_min": raw.get("salary_min") or None,
            "salary_max": raw.get("salary_max") or None,
            "salary_currency": "USD" if (raw.get("salary_min") or raw.get("salary_max")) else None,
            "posting_language": "en",
            "date_posted": (raw.get("date") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []),
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": raw.get("apply_url"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
