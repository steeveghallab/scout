"""Jobicy — E1 free JSON API, no auth. Up to 100 results per page, next page by `nextCursor`."""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "jobicy"
SOURCE_TIER = "core"
NEEDS_BROWSER = False

_API_URL = "https://jobicy.com/api/v2/remote-jobs"
_PAGE_SIZE = 100  # the site's limit, github.com/Jobicy/remote-jobs-api: `count` "1–100"; 200 answers 100


class JobicySource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        headers = {"User-Agent": self.identify_as}
        records = []
        seen_ids = set()
        enough = False
        for keyword in profile.get("keywords", []):
            if enough:
                break
            cursor = None
            for _ in range(self.max_pages):
                params = {"count": _PAGE_SIZE, "tag": keyword}
                if cursor:
                    params["cursor"] = cursor
                resp = requests.get(_API_URL, params=params, headers=headers, timeout=self.timeout_api)
                resp.raise_for_status()
                data = resp.json()
                for rec in data.get("jobs", []):
                    if rec.get("id") in seen_ids:
                        continue
                    seen_ids.add(rec.get("id"))
                    records.append(rec)
                cursor = data.get("nextCursor")
                enough = self.enough_jobs(records)
                if enough or not cursor:
                    break
            else:
                self.mark_page_limit_reached()

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("jobTitle", ""),
            "company_name": raw.get("companyName", ""),
            "company_domain": None,
            "url": raw.get("url", ""),
            "location": raw.get("jobGeo") or "Remote",
            "remote": True,
            "salary_min": raw.get("salaryMin"),
            "salary_max": raw.get("salaryMax"),
            "salary_currency": raw.get("salaryCurrency"),
            "posting_language": "en",
            "date_posted": (raw.get("pubDate") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("jobIndustry") or []) + list(raw.get("jobType") or [])
            + ([raw.get("jobLevel")] if raw.get("jobLevel") else [])
            + ([f"salary_{raw['salaryPeriod']}"] if raw.get("salaryPeriod") and raw.get("salaryPeriod") != "yearly" else []),
            "description": self._clean_description(raw.get("jobDescription") or raw.get("jobExcerpt", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
