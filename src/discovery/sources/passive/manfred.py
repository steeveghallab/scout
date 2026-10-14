"""Manfred — public REST API (no browser needed).

API: https://www.getmanfred.com/api/v2/public/offers?lang=ES&onlyActive=true&currency=%E2%82%AC
Returns a list of active offers. Spanish tech marketplace.
remote = remotePercentage == 100. Job URL: /es/job-offers/{id}/{slug}
"""

import json
import re
import urllib.request
import urllib.error
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "manfred"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_BASE_URL = "https://www.getmanfred.com"
_API_URL = f"{_BASE_URL}/api/v2/public/offers"
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0",
    "Accept": "application/json",
}
_LANGS = ["ES", "EN"]


class ManfredSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        for lang in _LANGS:
            url = f"{_API_URL}?lang={lang}&onlyActive=true&currency=%E2%82%AC"
            try:
                req = urllib.request.Request(url, headers=_HEADERS)
                with urllib.request.urlopen(req, timeout=15) as r:
                    data = json.loads(r.read())
                if not isinstance(data, list):
                    continue
                for offer in data:
                    offer["_lang"] = lang
                    records.append(offer)
                if self.enough_jobs(records):
                    break
            except urllib.error.HTTPError as e:
                print(f"  WARN [{SOURCE_NAME}] lang={lang}: HTTP {e.code}")
            except Exception as e:
                print(f"  WARN [{SOURCE_NAME}] lang={lang}: {e}")

        # deduplicate by id (ES and EN might overlap)
        seen_ids: set = set()
        deduped = []
        for r in records:
            if r.get("id") not in seen_ids:
                seen_ids.add(r.get("id"))
                deduped.append(r)

        self._save_cache(deduped)
        return deduped

    def normalize(self, raw: dict) -> dict:
        offer_id = raw.get("id")
        slug = raw.get("slug", "")
        position = raw.get("position", "")
        remote_pct = raw.get("remotePercentage", 0)
        remote = remote_pct == 100
        is_freelance = raw.get("isFreelance", False)

        # Location
        locations = raw.get("locations") or []
        location = ", ".join(str(loc) for loc in locations) if locations else ""
        if not location and remote:
            location = "Remote"

        # Company
        company = ""
        co = raw.get("company")
        if isinstance(co, dict):
            company = co.get("name", "") or ""
            company_domain = co.get("web", "") or None
        else:
            company_domain = None

        # URL
        url = f"{_BASE_URL}/es/job-offers/{offer_id}/{slug}" if offer_id and slug else ""

        # Salary
        sal_from = raw.get("salaryFrom") or 0
        sal_to = raw.get("salaryTo") or 0
        currency = raw.get("currency", "EUR") or "EUR"
        if currency == "€":
            currency = "EUR"
        salary_min = sal_from if sal_from and sal_from > 0 else None
        salary_max = sal_to if sal_to and sal_to > 0 else None

        # Date
        updated = (raw.get("updatedAt") or "")[:10] or None

        extra_tags = []
        if raw.get("bonus"):
            extra_tags.append("bonus")
        if raw.get("equityInf") or raw.get("equitySup"):
            extra_tags.append("equity")

        return {
            "source": SOURCE_NAME,
            "external_id": str(offer_id) if offer_id else slug,
            "title": position,
            "company_name": company,
            "company_domain": company_domain,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": currency if (salary_min or salary_max) else None,
            "posting_language": (raw.get("_lang") or "es").lower(),
            "date_posted": updated,
            "date_found": date.today().isoformat(),
            "tags": (["freelance"] if is_freelance else []) + list(raw.get("highlights") or []) + extra_tags,
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
