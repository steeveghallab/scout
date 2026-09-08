"""Careerjet — E1 public JSON API. Requires affid (affiliate ID) from careerjet.com.

Register free at https://www.careerjet.com/partners/
Set careerjet.affid in config.yaml.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "careerjet"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "http://public.api.careerjet.net/search"


class CareerjetSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        affid = self.config.get("careerjet", {}).get("affid", "")
        if not affid:
            print(f"  SKIPPED [careerjet]: no affid in config — register at careerjet.com/partners/")
            return []

        keywords = " ".join((profile.get("keywords") or [])[:3])
        records = []
        headers = {"User-Agent": "scout-job-tool/1.0"}

        for page in range(1, self.max_pages + 1):
            resp = requests.get(
                _API_URL,
                params={
                    "keywords": keywords,
                    "affid": affid,
                    "pagesize": 99,
                    "page": page,
                    "sort": "date",
                    "user_ip": "1.0.0.1",
                    "user_agent": "scout-job-tool/1.0",
                },
                headers={**headers, "Referer": "https://scout-job-tool/"},
                timeout=self.timeout_api,
                verify=False,
            )
            resp.raise_for_status()
            data = resp.json()
            batch = data.get("jobs", [])
            records.extend(batch)
            if not batch or page >= data.get("pages", 1):
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("url", ""),
            "title": raw.get("title", ""),
            "company_name": raw.get("company", ""),
            "company_domain": None,
            "url": raw.get("url", ""),
            "location": raw.get("locations", ""),
            "remote": "remote" in (raw.get("title", "") + raw.get("locations", "")).lower(),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(raw.get("title", "")),
            "date_posted": (raw.get("date") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
