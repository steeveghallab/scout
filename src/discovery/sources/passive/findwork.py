"""Findwork — remote-focused global tech job board. Free API key required.

Register at https://findwork.dev/developers to get an API key.
Set findwork.api_key in config.yaml.

Auth: Token header — Authorization: Token <api_key>.
Response wraps results in standard DRF pagination: count / next / previous / results.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "findwork"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_BASE = "https://findwork.dev/api/jobs/"


class FindworkSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        api_key = self.config.get("findwork", {}).get("api_key", "")
        if not api_key:
            print("  SKIPPED [findwork]: no api_key — register at findwork.dev/developers")
            return []

        headers = {"Authorization": f"Token {api_key}"}
        keywords = profile.get("keywords") or []
        records: list[dict] = []
        seen_ids: set[str] = set()

        for keyword in keywords:
            for page in range(1, self.max_pages + 1):
                try:
                    resp = requests.get(
                        _BASE,
                        params={
                            "search": keyword,
                            "page": page,
                        },
                        headers=headers,
                        timeout=self.timeout_api,
                        verify=False,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    batch = data.get("results", [])
                    if not batch:
                        break
                    new = [r for r in batch if str(r.get("id", "")) not in seen_ids]
                    seen_ids.update(str(r.get("id", "")) for r in new)
                    records.extend(new)
                    if not data.get("next"):
                        break
                except requests.RequestException as exc:
                    print(f"  WARN [findwork/{keyword} p{page}]: {exc}")
                    break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        location_str = raw.get("location", "")
        title = raw.get("role", "")
        keywords_list = raw.get("keywords") or []

        is_remote = bool(raw.get("remote")) or "remote" in (title + location_str).lower()

        date_posted = (raw.get("date_posted") or "")[:10] or None

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": title,
            "company_name": raw.get("company_name", ""),
            "company_domain": raw.get("company_domain") or None,
            "url": raw.get("url", ""),
            "location": location_str,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title + " " + (raw.get("text") or "")),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": keywords_list if isinstance(keywords_list, list) else [],
            "description": self._clean_description(raw.get("text", "")),
            "apply_url": None,   # TODO: verify when API key available — no distinct apply URL documented
            "contact_email": None,  # TODO: verify when API key available
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
