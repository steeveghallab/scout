"""Landing.jobs — E1 free JSON API, no auth. Spain + Portugal tech jobs."""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "landing_jobs"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "https://landing.jobs/api/v1/jobs"


class LandingJobsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        headers = {"User-Agent": "scout-job-tool/1.0"}

        for page in range(1, self.max_pages + 1):
            resp = requests.get(
                _API_URL,
                params={"page": page, "per_page": 100},
                headers=headers,
                timeout=self.timeout_api,
            )
            resp.raise_for_status()
            batch = resp.json()  # API returns a plain list
            if not batch:
                break
            records.extend(batch)
            if len(batch) < 100:
                break

        self._save_cache(records)
        return records

    @staticmethod
    def _company_from_url(url: str) -> str:
        # URL pattern: https://landing.jobs/at/<company-slug>/...
        parts = url.split("/")
        try:
            idx = parts.index("at")
            return parts[idx + 1].replace("-", " ").title()
        except (ValueError, IndexError):
            return ""

    def normalize(self, raw: dict) -> dict:
        locs = raw.get("locations") or []
        location = ", ".join(l.get("city", "") for l in locs if l.get("city")) if locs else ""
        if not location:
            location = ", ".join(l.get("country_code", "") for l in locs if l.get("country_code"))
        description_parts = [
            raw.get("role_description"),
            raw.get("main_requirements"),
            raw.get("nice_to_have"),
            raw.get("perks"),
        ]
        description = self._clean_description(
            "\n\n".join(p for p in description_parts if p)
        )
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("title", ""),
            "company_name": self._company_from_url(raw.get("url", "")),
            "company_domain": None,
            "url": raw.get("url") or f"https://landing.jobs/jobs/{raw.get('id', '')}",
            "location": location,
            "remote": bool(raw.get("remote")),
            "salary_min": raw.get("gross_salary_low"),
            "salary_max": raw.get("gross_salary_high"),
            "salary_currency": raw.get("currency_code"),
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": (raw.get("published_at") or raw.get("created_at") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []) + ([raw.get("type")] if raw.get("type") else [])
            + (["Relocation paid"] if raw.get("relocation_paid") else []),
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
