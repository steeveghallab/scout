"""Reed — UK's largest job board. Free API key required.

Register at https://www.reed.co.uk/developers to get an API key.
Set reed.api_key in config.yaml.

Auth: HTTP Basic — api_key as username, empty string as password.
Search endpoint returns 100 results per page.
"""

import requests
from datetime import date
from requests.auth import HTTPBasicAuth

from discovery.base import BaseSource

SOURCE_NAME = "reed"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_SEARCH_URL = "https://www.reed.co.uk/api/1.0/search"
_PAGE_SIZE = 100


class ReedSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        api_key = self.config.get("reed", {}).get("api_key", "")
        if not api_key:
            print("  SKIPPED [reed]: no api_key — register at reed.co.uk/developers")
            return []

        auth = HTTPBasicAuth(api_key, "")
        keywords = profile.get("keywords") or []
        records: list[dict] = []
        seen_ids: set[str] = set()

        for keyword in keywords:
            for page in range(self.max_pages):
                skip = page * _PAGE_SIZE
                try:
                    resp = requests.get(
                        _SEARCH_URL,
                        params={
                            "keywords": keyword,
                            "resultsToTake": _PAGE_SIZE,
                            "resultsToSkip": skip,
                        },
                        auth=auth,
                        timeout=self.timeout_api,
                        verify=False,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    batch = data.get("results", [])
                    if not batch:
                        break
                    new = [r for r in batch if str(r.get("jobId", "")) not in seen_ids]
                    seen_ids.update(str(r.get("jobId", "")) for r in new)
                    records.extend(new)
                    total = data.get("totalResults", 0)
                    if skip + _PAGE_SIZE >= total:
                        break
                except requests.RequestException as exc:
                    print(f"  WARN [reed/{keyword} p{page}]: {exc}")
                    break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        location_str = raw.get("locationName", "")
        title = raw.get("jobTitle", "")
        is_remote = "remote" in (title + location_str + (raw.get("jobDescription") or "")).lower()

        salary_min = raw.get("minimumSalary")
        salary_max = raw.get("maximumSalary")
        try:
            salary_min = float(salary_min) if salary_min is not None else None
            salary_max = float(salary_max) if salary_max is not None else None
        except (ValueError, TypeError):
            salary_min = salary_max = None

        expiry = (raw.get("expirationDate") or "")[:10] or None

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("jobId", "")),
            "title": title,
            "company_name": raw.get("employerName", ""),
            "company_domain": None,
            "url": raw.get("jobUrl", ""),
            "location": location_str,
            "remote": is_remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": "GBP" if (salary_min or salary_max) else None,
            "posting_language": self._detect_language(title + " " + (raw.get("jobDescription") or "")),
            "date_posted": expiry,  # Reed search doesn't return a post date, only expiry
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._clean_description(raw.get("jobDescription", "")),
            "apply_url": None,   # TODO: verify when API key available — no distinct apply URL in list payload
            "contact_email": None,  # TODO: verify when API key available
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
