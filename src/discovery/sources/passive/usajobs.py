"""USAJobs — US federal government job board.

Public internal endpoint — no credentials required.
Replaced Official API (key + user_agent header required) with internal POST endpoint — 2026-09-14.

POST https://www.usajobs.gov/Search/ExecuteSearch returns up to 25 jobs per page as JSON.
Response shape: {Total, Pager: {NumberOfPages, HasNextPage, ...}, Jobs: [{Title, Agency, ...}]}
No API key, no cookie, no CSRF token required — only a realistic browser User-Agent.
"""

import requests
import urllib3
from datetime import date

from discovery.base import BaseSource

urllib3.disable_warnings()

SOURCE_NAME = "usajobs"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_SEARCH_URL = "https://www.usajobs.gov/Search/ExecuteSearch"
_PAGE_SIZE = 25

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Content-Type": "application/json",
    "Origin": "https://www.usajobs.gov",
    "Referer": "https://www.usajobs.gov/Search/",
}


class UsaJobsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = (profile.get("keywords") or [])[:3]
        keyword_str = " OR ".join(keywords) if keywords else "product manager"

        records: list[dict] = []
        seen_ids: set[str] = set()

        for page in range(1, self.max_pages + 1):
            try:
                resp = requests.post(
                    _SEARCH_URL,
                    json={"Keywords": keyword_str, "Remote": True, "Page": page},
                    headers=_HEADERS,
                    timeout=self.timeout_api,
                    verify=False,
                )
                resp.raise_for_status()
                data = resp.json()
            except (requests.RequestException, ValueError) as exc:
                print(f"  WARN [usajobs p{page}]: {exc}")
                break

            jobs = data.get("Jobs", [])
            if not jobs:
                break

            new = [j for j in jobs if j.get("DocumentID", "") not in seen_ids]
            seen_ids.update(j.get("DocumentID", "") for j in new)
            records.extend(new)

            pager = data.get("Pager", {})
            if not pager.get("HasNextPage", False):
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("Title", "")
        agency = raw.get("Agency", raw.get("Department", ""))
        location_str = raw.get("LocationDisplay", raw.get("Location", ""))

        # All results from Remote: True filter — mark remote=True
        is_remote = True

        # PositionURI contains :443 in some entries — normalize to clean https
        uri = raw.get("PositionURI", "")
        url = uri.replace(":443", "") if uri else ""

        salary_display = raw.get("SalaryDisplay", "")
        salary_min, salary_max, salary_currency = self._parse_salary_range(salary_display)
        if salary_currency is None and (salary_min or salary_max):
            salary_currency = "USD"

        date_posted = (raw.get("PositionStartDate") or "")[:10] or None

        tags = [raw.get("WorkSchedule", ""), raw.get("WorkType", "")]
        for cat in raw.get("JobCategoryCode") or []:
            if cat.get("Name"):
                tags.append(cat["Name"])
        tags = [t for t in tags if t]

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("DocumentID", raw.get("PositionID", ""))),
            "title": title,
            "company_name": agency,
            "company_domain": None,
            "url": url,
            "location": location_str,
            "remote": is_remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "en",
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": None,  # not in POST response — PositionURI has full description
            "apply_url": url,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
