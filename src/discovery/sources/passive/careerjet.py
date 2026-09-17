"""Careerjet — global job board, 70+ countries.

API v4 — requires a free API key from https://www.careerjet.com/partners/api
(instant registration, no approval, 1,000 requests/hour free tier).
Set careerjet.api_key in config.yaml.

Replaces the legacy public.api.careerjet.net endpoint (dead as of 2026).
v4 uses Basic auth: base64(api_key + ":") in Authorization header.
"""

import base64
import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "careerjet"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "https://search.api.careerjet.net/v4/query"


class CareerjetSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        api_key = self.config.get("careerjet", {}).get("api_key", "")
        if not api_key:
            print("  SKIPPED [careerjet]: no api_key — register free at careerjet.com/partners/api")
            return []

        credentials = base64.b64encode(f"{api_key}:".encode()).decode()
        headers = {
            "Authorization": f"Basic {credentials}",
            "User-Agent": "scout-job-tool/1.0",
            "Referer": "https://scout.local/",  # required by v4 API alongside IP whitelist
        }

        keywords = " ".join((profile.get("keywords") or [])[:3])
        records = []

        for page in range(1, self.max_pages + 1):
            try:
                resp = requests.get(
                    _API_URL,
                    params={
                        "keywords": keywords,
                        "page": page,
                        "page_size": 99,
                        "sort": "date",
                        "user_ip": "1.0.0.1",
                        "user_agent": "scout-job-tool/1.0",
                    },
                    headers=headers,
                    timeout=self.timeout_api,
                )
                resp.raise_for_status()
                data = resp.json()
            except requests.RequestException as exc:
                print(f"  WARN [careerjet p{page}]: {exc}")
                break

            batch = data.get("jobs", [])
            records.extend(batch)
            if not batch or page >= data.get("pages", 1):
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location_str = raw.get("locations", "")
        url = raw.get("url", "")
        return {
            "source": SOURCE_NAME,
            "external_id": url,
            "title": title,
            "company_name": raw.get("company", ""),
            "company_domain": None,
            "url": url,
            "location": location_str,
            "remote": "remote" in (title + " " + location_str).lower(),
            "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"),
            "salary_currency": raw.get("salary_currency_code"),
            "posting_language": self._detect_language(title),
            "date_posted": (raw.get("date") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url) if url else None,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
