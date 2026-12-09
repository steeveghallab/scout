"""Adzuna — free API key required.

Register at https://developer.adzuna.com to get app_id + app_key.
Set adzuna.app_id and adzuna.app_key in config/secrets.yaml.

Searches multiple country endpoints in one run — each page across each country costs
one call. Adzuna's default limits (developer.adzuna.com/docs/terms_of_service):
25/minute, 250/day, 1,000/week, 2,500/month. scripts/run_jobs.py records an estimate
of each run's calls; scripts/quota_status.py shows usage against those limits.

Remote / hybrid / on-site comes from the ad's own words (title + description, `work_mode`): a job has
no remote field and the search no remote filter (developer.adzuna.com/swagger/spec/test2.json, `Job`).
A hybrid job is tagged "(hybrid)" on its location and "hybrid" in its tags, kept like an on-site job
(`BaseSource._matches_profile`).
"""

import requests
from datetime import date

from discovery.base import BaseSource
from discovery.work_mode import work_mode

SOURCE_NAME = "adzuna"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_BASE = "https://api.adzuna.com/v1/api/jobs"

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

        countries = self.config.get("adzuna", {}).get("countries") or []
        if not countries:
            print("  SKIPPED [adzuna]: no countries configured — set adzuna.countries in config/settings.yaml")
            return []

        # Cap at 2 pages per keyword/country: 5 keywords × 5 countries × 2 pages = up to
        # 50 calls per run (limits: 250/day, 2,500/month). The calls run back to back —
        # nothing here keeps a run under Adzuna's 25/minute limit.
        page_cap = min(self.max_pages, 2)

        # Use the 5 most role-specific keywords; generic tools (Jira, SAFe, RTE) are too broad.
        keywords = (profile.get("keywords") or [])[:5]

        records: list[dict] = []
        seen_ids: set[str] = set()

        for keyword in keywords:
            for country in countries:
                for page in range(1, page_cap + 1):
                    try:
                        resp = requests.get(
                            f"{_BASE}/{country}/search/{page}",
                            params={
                                "app_id": app_id,
                                "app_key": app_key,
                                "results_per_page": 50,
                                "what": keyword,
                                "sort_by": "date",
                            },
                            headers={"Accept": "application/json"},
                            timeout=self.timeout_api,
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        batch = data.get("results", [])
                        if not batch:
                            break
                        new = [r for r in batch if str(r.get("id", "")) not in seen_ids]
                        seen_ids.update(str(r.get("id", "")) for r in new)
                        for r in new:
                            r["_country"] = country
                        records.extend(new)
                        if len(batch) < 50:
                            break
                    except requests.RequestException as exc:
                        print(f"  WARN [adzuna/{country}/{keyword} p{page}]: {exc}")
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
        mode = work_mode(raw.get("title", ""), raw.get("description") or "")
        if mode == "hybrid" and location_str:
            location_str += " (hybrid)"

        created = (raw.get("created") or "")[:10] or None

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("title", ""),
            "company_name": company.get("display_name", ""),
            "company_domain": None,
            "url": raw.get("redirect_url", ""),
            "location": location_str,
            "remote": mode == "remote",
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": None,  # Adzuna doesn't expose currency in search results
            "posting_language": self._detect_language(raw.get("title", "") + " " + (raw.get("description") or "")),
            "date_posted": created,
            "date_found": date.today().isoformat(),
            "tags": [t for t in (category.get("label"), "hybrid" if mode == "hybrid" else None) if t],
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": None,   # TODO: verify when API key available
            "contact_email": None,  # TODO: verify when API key available
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
