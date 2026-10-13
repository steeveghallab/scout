"""Himalayas — E1 free JSON API, no auth."""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "himalayas"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "https://himalayas.app/jobs/api"


class HimalayasSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen_ids: set[str] = set()
        headers = {"User-Agent": "scout-job-tool/1.0"}
        keywords = profile.get("keywords") or []

        enough = False
        for keyword in keywords:
            if enough:
                break
            for page in range(self.max_pages):
                resp = requests.get(
                    _API_URL,
                    params={"q": keyword, "limit": 100, "offset": page * 100},
                    headers=headers,
                    timeout=self.timeout_api,
                )
                resp.raise_for_status()
                data = resp.json()
                batch = data.get("jobs", [])
                if not batch:
                    break
                new = [r for r in batch if r.get("guid") not in seen_ids]
                seen_ids.update(r["guid"] for r in new if r.get("guid"))
                records.extend(new)
                enough = self.enough_jobs(records)
                if enough or len(batch) < 100:
                    break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        pub_date = raw.get("pubDate")
        if isinstance(pub_date, int):
            from datetime import datetime
            date_posted = datetime.fromtimestamp(pub_date).date().isoformat()
        else:
            date_posted = None

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("guid", ""),
            "title": raw.get("title", ""),
            "company_name": raw.get("companyName", ""),
            "company_domain": None,
            "url": raw.get("applicationLink") or raw.get("guid", ""),
            "location": ", ".join(raw.get("locationRestrictions") or []) or "Remote",
            "remote": True,
            "salary_min": raw.get("minSalary"),
            "salary_max": raw.get("maxSalary"),
            "salary_currency": raw.get("currency"),
            "posting_language": "en",
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("categories") or []) + list(raw.get("seniority") or [])
            + ([raw.get("employmentType")] if raw.get("employmentType") else [])
            # salary_min/max have no unit of their own — flag hourly/monthly so a raw
            # number (e.g. 25) isn't mistaken for a yearly figure downstream.
            + ([f"salary_{raw['salaryPeriod']}"] if raw.get("salaryPeriod") and raw.get("salaryPeriod") != "yearly" else []),
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
