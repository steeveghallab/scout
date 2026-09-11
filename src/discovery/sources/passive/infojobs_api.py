"""InfoJobs — Spain's largest job board, via Apify actor.

Requires an Apify API key (free tier available) at https://apify.com.
Set apify.api_key in config.yaml.

Uses the Apify synchronous run endpoint — starts the actor, waits for completion,
and returns the dataset items in one request. Allow up to 2 minutes for the run.
Actor: nomad-agent/infojobs-scraper
Output fields: title, company, location, teleworking, salary, postedAt, url
"""

import requests
from datetime import date
import re

from discovery.base import BaseSource

SOURCE_NAME = "infojobs_api"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_ACTOR_ID = "nomad-agent~infojobs-scraper"
_RUN_URL = f"https://api.apify.com/v2/acts/{_ACTOR_ID}/run-sync-get-dataset-items"
_ACTOR_TIMEOUT = 120  # seconds — Apify actor runs take longer than normal API calls


class InfoJobsApiSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        api_key = self.config.get("apify", {}).get("api_key", "")
        if not api_key:
            print("  SKIPPED [infojobs_api]: no apify.api_key — register at apify.com")
            return []

        keywords = (profile.get("keywords") or [])[:5]

        try:
            resp = requests.post(
                _RUN_URL,
                params={
                    "token": api_key,
                    "timeout": _ACTOR_TIMEOUT,
                },
                json={
                    "searchTerms": keywords,
                    "location": "España",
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
            print(f"  WARN [infojobs_api]: {exc}")
            return []

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location_str = raw.get("location", "")
        teleworking = (raw.get("teleworking") or "").lower()
        salary_text = raw.get("salary", "")

        is_remote = "remoto" in teleworking or "remote" in teleworking or \
                    "teletrabajo" in teleworking or "remote" in title.lower()

        # Parse salary range from free text like "30.000 € - 40.000 € bruto/año"
        salary_min = salary_max = None
        salary_currency = None
        if salary_text:
            numbers = re.findall(r"[\d.,]+", salary_text.replace(".", "").replace(",", "."))
            try:
                floats = [float(n) for n in numbers if float(n) > 100]
                if floats:
                    salary_min = min(floats)
                    salary_max = max(floats) if len(floats) > 1 else None
                salary_currency = "EUR" if "€" in salary_text else None
            except ValueError:
                pass

        date_posted = (raw.get("postedAt") or "")[:10] or None

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("url", ""),
            "title": title,
            "company_name": raw.get("company", ""),
            "company_domain": None,
            "url": raw.get("url", ""),
            "location": location_str,
            "remote": is_remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(title),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": [],
            # Actor's documented output fields don't include a description; capture it if present anyway.
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": None,   # TODO: verify when API key available
            "contact_email": None,  # TODO: verify when API key available
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
