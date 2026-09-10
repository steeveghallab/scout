"""La French Tech — WelcomeKit/Algolia job board.

Public job board for La French Tech member companies (Back Market, BlaBlaCar,
Brevo, Ecovadis, Vestiaire Collective, etc.) powered by WelcomeKit.

Uses the same Algolia infrastructure as WTTJ (App ID CSEKHVMS53) with a
board-specific virtual API key that filters results to la-french-tech only.
The virtual key is public (embedded in the board page HTML) but may change
on WelcomeKit deploys — update from the board page if you get a 403.

Board URL: https://la-french-tech.welcomekit.co/
"""

import json
from datetime import date, datetime

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from discovery.base import BaseSource

SOURCE_NAME = "la_french_tech"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 20
NEEDS_BROWSER = False

_ALGOLIA_HOST = "https://csekhvms53-dsn.algolia.net/1/indexes/*/queries"
_APP_ID = "CSEKHVMS53"
_INDEX = "wk_cms_jobs_production_careers"
_BASE_URL = "https://la-french-tech.welcomekit.co/jobs"

# Virtual API key with embedded filter: website.reference=la-french-tech
# Captured 2026-09-10 — update if 403 by loading the board page in DevTools
_VIRTUAL_KEY = "ODA0YTJmOGI5NjBmOTQzZDJjNTFjMThmMjRkMGViNDQ5ZmNlZDgwZmUzYWVjOGY5NjE5NmRkMTllOGI5ZTJiNWZpbHRlcnM9d2Vic2l0ZS5yZWZlcmVuY2UlM0FsYS1mcmVuY2gtdGVjaA=="


class LaFrenchTechSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        headers = {
            "X-Algolia-Application-Id": _APP_ID,
            "X-Algolia-Api-Key": _VIRTUAL_KEY,
            "Content-Type": "application/json",
        }

        records = []
        seen_ids: set[str] = set()

        try:
            for page in range(self.max_pages):
                body = json.dumps({
                    "requests": [{
                        "indexName": _INDEX,
                        "params": f"query=&hitsPerPage=100&page={page}",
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
                    print(f"  WARN [{SOURCE_NAME}]: 403 — virtual key may have changed; update from la-french-tech.welcomekit.co page")
                    break
                if r.status_code != 200:
                    print(f"  WARN [{SOURCE_NAME}]: Algolia HTTP {r.status_code} on page {page}")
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

        language = (raw.get("language") or "fr")[:2]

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
