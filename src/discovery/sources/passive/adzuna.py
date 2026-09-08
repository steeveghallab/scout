"""Adzuna — free API key required.

Register at https://developer.adzuna.com to get app_id + app_key.
Set adzuna.app_id and adzuna.app_key in config.yaml.

Searches multiple country endpoints in one run. Adzuna has 1,000 calls/month
on the free tier — each page across each country costs one call.
--historical mode can exhaust the quota in a single run (see run.py quota gate).
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "adzuna"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_BASE = "https://api.adzuna.com/v1/api/jobs"

# Fallback country list — override via adzuna.countries in config.yaml.
# Quota guide: N countries × 5 pages max = N×5 calls/run. At 1 run/day × 30 days
# = N×150 calls/month. Keep N×150 ≤ 1,000 → at most 6 countries is safe for daily runs.
_DEFAULT_COUNTRIES = ["es", "gb", "fr", "de", "nl", "at"]


class AdzunaSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        app_id = self.config.get("adzuna", {}).get("app_id", "")
        app_key = self.config.get("adzuna", {}).get("app_key", "")
        if not app_id or not app_key:
            print("  SKIPPED [adzuna]: no app_id/app_key — register at developer.adzuna.com")
            return []

        countries = self.config.get("adzuna", {}).get("countries") or _DEFAULT_COUNTRIES
        keywords = " OR ".join(profile.get("keywords") or [])
        records: list[dict] = []

        for country in countries:
            for page in range(1, self.max_pages + 1):
                try:
                    resp = requests.get(
                        f"{_BASE}/{country}/search/{page}",
                        params={
                            "app_id": app_id,
                            "app_key": app_key,
                            "results_per_page": 50,
                            "what": keywords,
                            "sort_by": "date",
                        },
                        headers={"Accept": "application/json"},
                        timeout=self.timeout_api,
                        verify=False,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    batch = data.get("results", [])
                    if not batch:
                        break
                    # tag each record with the country searched so normalize can use it
                    for r in batch:
                        r["_country"] = country
                    records.extend(batch)
                    if len(batch) < 50:
                        break
                except requests.RequestException as exc:
                    print(f"  WARN [adzuna/{country} p{page}]: {exc}")
                    break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        company = raw.get("company") or {}
        location = raw.get("location") or {}
        category = raw.get("category") or {}

        salary_min = raw.get("salary_min")
        salary_max = raw.get("salary_max")
        # Adzuna predicts salary when not stated — keep the values but they may be estimates
        try:
            salary_min = float(salary_min) if salary_min is not None else None
            salary_max = float(salary_max) if salary_max is not None else None
        except (ValueError, TypeError):
            salary_min = salary_max = None

        location_str = location.get("display_name", "")
        is_remote = "remote" in (raw.get("title", "") + location_str + (raw.get("description") or "")).lower()

        created = (raw.get("created") or "")[:10] or None

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("title", ""),
            "company_name": company.get("display_name", ""),
            "company_domain": None,
            "url": raw.get("redirect_url", ""),
            "location": location_str,
            "remote": is_remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": None,  # Adzuna doesn't expose currency in search results
            "posting_language": self._detect_language(raw.get("title", "") + " " + (raw.get("description") or "")),
            "date_posted": created,
            "date_found": date.today().isoformat(),
            "tags": [category.get("label", "")] if category.get("label") else [],
            "apply_url": None,   # TODO: verify when API key available
            "contact_email": None,  # TODO: verify when API key available
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
