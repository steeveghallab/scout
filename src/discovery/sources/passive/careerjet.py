"""Careerjet — global job board, 70+ countries.

API v4 — requires a free API key from https://www.careerjet.com/partners/api
(instant registration, no approval, 1,000 requests/hour free tier).
Set careerjet.api_key in config.yaml.

Replaces the legacy public.api.careerjet.net endpoint (dead as of 2026).
v4 uses Basic auth: base64(api_key + ":") in Authorization header.
"""

import base64
import time
import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "careerjet"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "https://search.api.careerjet.net/v4/query"


class CareerjetSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        cfg = self.config.get("careerjet", {}) or {}
        api_key = cfg.get("api_key", "")
        if not api_key:
            print("  SKIPPED [careerjet]: no api_key — register free at careerjet.com/partners/api")
            return []

        credentials = base64.b64encode(f"{api_key}:".encode()).decode()
        headers = {
            "Authorization": f"Basic {credentials}",
            "User-Agent": "scout-job-tool/1.0",
            "Referer": "https://scout.local/",  # required by v4 API alongside IP whitelist
        }
        # Without locale_code Careerjet answers with UK jobs. es_ES = Spain; set another one in config.
        locale = cfg.get("locale_code", "es_ES")
        location = next((loc for loc in (profile.get("locations") or []) if loc.lower() != "remote"), "")
        delay = self.config.get("network", {}).get("scraper_delay_seconds", 2)

        keywords = [k for k in (profile.get("keywords") or []) if k.strip()]
        records, seen, complete = [], set(), True

        for kw in keywords:
            for page in range(1, min(self.max_pages, 10) + 1):  # the API allows pages 1-10
                params = {
                    "locale_code": locale,
                    "keywords": kw,
                    "page": page,
                    "page_size": 99,
                    "sort": "date",
                    "user_ip": cfg.get("user_ip", "1.0.0.1"),
                    "user_agent": "scout-job-tool/1.0",
                }
                if location:
                    params["location"] = location
                try:
                    resp = requests.get(_API_URL, params=params, headers=headers, timeout=self.timeout_api)
                    if resp.status_code == 403:
                        raise RuntimeError(
                            "Careerjet answered 403: your outgoing IP must be added in the Careerjet "
                            f"publisher dashboard (whitelist) — {resp.text[:160].strip()}")
                    resp.raise_for_status()
                    data = resp.json()
                except requests.RequestException as exc:
                    print(f"  WARN [careerjet {kw!r} p{page}]: {exc} — keeping what was fetched, not cached")
                    complete = False
                    break

                new = [j for j in data.get("jobs", []) if j.get("url") not in seen]
                seen.update(j.get("url") for j in new)
                records.extend(new)
                # No new job = last page (or a repeated page): stop this keyword
                if not new or page >= data.get("pages", 1):
                    break
                time.sleep(delay)

        if complete:
            self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location_str = raw.get("locations", "")
        url = raw.get("url", "")
        return {
            "source": SOURCE_NAME,
            "external_id": url,
            "title": title,
            "company_name": raw.get("company", ""),
            "company_domain": None,
            "url": url,
            "location": location_str,
            "remote": "remote" in (title + " " + location_str).lower(),
            "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"),
            "salary_currency": raw.get("salary_currency_code"),
            "posting_language": self._detect_language(title),
            "date_posted": (raw.get("date") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url) if url else None,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
