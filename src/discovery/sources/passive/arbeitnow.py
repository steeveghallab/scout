"""Arbeitnow — E1 free JSON API, no auth. EU + remote jobs."""

import requests
from datetime import date, datetime

from discovery.base import BaseSource

SOURCE_NAME = "arbeitnow"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "https://www.arbeitnow.com/api/job-board-api"


class ArbeitnowSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        headers = {"User-Agent": "scout-job-tool/1.0"}

        for page in range(1, self.max_pages + 1):
            resp = requests.get(
                _API_URL,
                params={"page": page},
                headers=headers,
                timeout=self.timeout_api,
                verify=False,
            )
            resp.raise_for_status()
            data = resp.json()
            batch = data.get("data", [])
            records.extend(batch)
            if not data.get("links", {}).get("next") or not batch:
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        created_at = raw.get("created_at")
        if isinstance(created_at, int):
            date_posted = datetime.fromtimestamp(created_at).date().isoformat()
        else:
            date_posted = (str(created_at) or "")[:10] or None

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("slug", ""),
            "title": raw.get("title", ""),
            "company_name": raw.get("company_name", ""),
            "company_domain": None,
            "url": raw.get("url", ""),
            "location": raw.get("location", ""),
            "remote": bool(raw.get("remote")),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(raw.get("title", "")),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []) + list(raw.get("job_types") or []),
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
