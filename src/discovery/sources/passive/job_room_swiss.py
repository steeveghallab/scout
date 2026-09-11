"""Swiss Job Room (arbeit.swiss / job-room.ch) — Switzerland's official public job bank.

The official job-room.ch API requires approval from SECO (jobroom-api@seco.admin.ch).
This plugin uses an Apify actor that calls the site's own public REST API directly
(no browser, no HTML scraping), so it reuses the apify.api_key config key.

Set apify.api_key in config.yaml (free tier available at apify.com).

Actor: studio-amba/job-room-ch-scraper
Output fields: jobTitle, company, city, canton, postalCode, workloadPercentageMin,
  workloadPercentageMax, contractType, startImmediately, postedDate, publicationEndDate,
  applyEmail, applyPhone, applyUrl, sourceSystem, jobAdId, url
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "job_room_swiss"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_ACTOR_ID = "studio-amba~job-room-ch-scraper"
_RUN_URL = f"https://api.apify.com/v2/acts/{_ACTOR_ID}/run-sync-get-dataset-items"
_ACTOR_TIMEOUT = 120


class JobRoomSwissSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        api_key = self.config.get("apify", {}).get("api_key", "")
        if not api_key:
            print("  SKIPPED [job_room_swiss]: no apify.api_key — register at apify.com")
            return []

        keywords = (profile.get("keywords") or [])[:3]

        try:
            resp = requests.post(
                _RUN_URL,
                params={
                    "token": api_key,
                    "timeout": _ACTOR_TIMEOUT,
                },
                json={
                    "searchQuery": keywords[0] if keywords else "product manager",
                    "maxResults": 100,
                },
                timeout=_ACTOR_TIMEOUT + 10,
                verify=False,
            )
            resp.raise_for_status()
            records = resp.json()
            if not isinstance(records, list):
                records = records.get("items", []) if isinstance(records, dict) else []
        except requests.RequestException as exc:
            print(f"  WARN [job_room_swiss]: {exc}")
            return []

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("jobTitle", "")
        city = raw.get("city", "")
        canton = raw.get("canton", "")
        location_str = f"{city}, {canton}".strip(", ") if (city or canton) else ""

        contract_type = raw.get("contractType", "")
        workload_min = raw.get("workloadPercentageMin")
        workload_max = raw.get("workloadPercentageMax")
        is_remote = workload_max == 100 and not location_str

        url = raw.get("applyUrl") or raw.get("url", "")
        date_posted = (raw.get("postedDate") or "")[:10] or None

        tags = []
        if contract_type:
            tags.append(contract_type)
        if workload_min is not None and workload_max is not None:
            tags.append(f"{workload_min}-{workload_max}%")

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("jobAdId", raw.get("url", "")),
            "title": title,
            "company_name": raw.get("company", ""),
            "company_domain": None,
            "url": url,
            "location": location_str,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,  # job-room.ch does not expose salary data
            "posting_language": self._detect_language(title),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": tags,
            # Actor's documented output fields don't include a description; capture it if present anyway.
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": raw.get("applyUrl"),
            "contact_email": raw.get("applyEmail"),
            "contact_name": None,
            "contact_phone": raw.get("applyPhone"),
            "raw_data": raw,
        }
