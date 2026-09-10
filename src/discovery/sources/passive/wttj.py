"""Welcome to the Jungle — Algolia API.

WTTJ removed public job search browsing in 2026 but their Algolia search API
remains accessible with a public read-only key embedded in the frontend JS.

Key source: `wttj.algolia_key` in config.yaml.
Get it from WTTJ DevTools → Network → *.algolia.net request headers.
Update if you get a 403 (key changes on WTTJ JS deploys).
"""

import json
import warnings
from datetime import date, datetime

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from discovery.base import BaseSource

SOURCE_NAME = "wttj"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 50
NEEDS_BROWSER = False

_ALGOLIA_HOST = "https://csekhvms53-dsn.algolia.net/1/indexes/*/queries"
_APP_ID = "CSEKHVMS53"
_INDEX = "wk_cms_jobs_production"
_BASE_URL = "https://www.welcometothejungle.com/en/jobs"

_KEYWORDS = [
    "product manager",
    "scrum master",
    "agile coach",
    "product owner",
    "release train engineer",
]


class WTTJSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        algolia_key = self.config.get("wttj", {}).get("algolia_key", "")
        if not algolia_key:
            print(f"  SKIP [{SOURCE_NAME}]: wttj.algolia_key not set in config")
            return []

        headers = {
            "X-Algolia-Application-Id": _APP_ID,
            "X-Algolia-Api-Key": algolia_key,
            "Content-Type": "application/json",
            "Referer": "https://www.welcometothejungle.com/",
            "Origin": "https://www.welcometothejungle.com",
        }

        records = []
        seen_ids: set[str] = set()

        try:
            for keyword in _KEYWORDS:
                for page in range(self.max_pages):
                    body = json.dumps({
                        "requests": [{
                            "indexName": _INDEX,
                            "params": f"query={requests.utils.quote(keyword)}&hitsPerPage=100&page={page}",
                        }]
                    })
                    r = requests.post(
                        _ALGOLIA_HOST,
                        headers=headers,
                        data=body,
                        timeout=self.timeout_api,
                        verify=False,
                    )
                    if r.status_code == 403:
                        print(f"  WARN [{SOURCE_NAME}]: 403 — key expired; get new key from WTTJ DevTools → Network → *.algolia.net")
                        return []
                    if r.status_code != 200:
                        print(f"  WARN [{SOURCE_NAME}]: Algolia HTTP {r.status_code} on page {page} keyword '{keyword}'")
                        break

                    result = r.json()["results"][0]
                    hits = result.get("hits", [])
                    nb_pages = result.get("nbPages", 0)

                    for hit in hits:
                        obj_id = str(hit.get("objectID", ""))
                        if obj_id in seen_ids:
                            continue
                        seen_ids.add(obj_id)
                        records.append(hit)

                    if page >= nb_pages - 1:
                        break

        except Exception as e:
            print(f"  WARN [{SOURCE_NAME}]: fetch error — {e}")
            return []

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("name", "")
        slug = raw.get("slug", "")
        org = raw.get("organization", {}) or {}
        company_name = org.get("name", "")
        company_domain = org.get("website") or None

        url = f"{_BASE_URL}/{slug}" if slug else ""

        # "full" = full remote, "partial" = hybrid — both kept
        remote_val = raw.get("remote", "")
        remote = remote_val in ("full", "partial")

        offices = raw.get("offices", []) or []
        if offices:
            o = offices[0]
            city = o.get("city", "")
            country = o.get("country", "")
            location = f"{city}, {country}" if city and country else city or country
        else:
            location = ""

        pub = raw.get("published_at", "")
        try:
            date_posted = datetime.fromisoformat(pub.replace("Z", "+00:00")).date().isoformat() if pub else None
        except (ValueError, AttributeError):
            date_posted = None

        salary_min = raw.get("salary_yearly_minimum") or None
        salary_max = raw.get("salary_maximum") or None
        if raw.get("salary_period") == "monthly":
            if salary_min:
                salary_min = salary_min * 12
            if salary_max:
                salary_max = salary_max * 12
        salary_currency = raw.get("salary_currency") or None

        language = (raw.get("language") or "en")[:2]

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("objectID", "")) or slug,
            "title": title,
            "company_name": company_name,
            "company_domain": company_domain,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": int(salary_min) if salary_min else None,
            "salary_max": int(salary_max) if salary_max else None,
            "salary_currency": salary_currency,
            "posting_language": language,
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
