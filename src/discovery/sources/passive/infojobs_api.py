"""InfoJobs — Spain's largest job board, via Apify actor.

Requires an Apify API key (free tier available) at https://apify.com.
Set apify.api_key in config.yaml.

Actor: automation-lab/infojobs-spain-jobs-scraper
Called once per keyword (not batched) because the actor crashes on any
keyword that returns 0 results on InfoJobs — a bug in the actor that we
work around by isolating each call and skipping failures silently.
Capped at 3 keywords to stay within the Apify $5/month free tier.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "infojobs_api"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_ACTOR_ID = "automation-lab~infojobs-spain-jobs-scraper"
_RUN_URL = f"https://api.apify.com/v2/acts/{_ACTOR_ID}/run-sync-get-dataset-items"
_ACTOR_TIMEOUT = 90
_MAX_KEYWORDS = 3  # credit budget: ~$0.01/call × 3 × 30 days ≈ $0.90/month


class InfoJobsApiSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        api_key = self.config.get("apify", {}).get("api_key", "")
        if not api_key:
            print("  SKIPPED [infojobs_api]: no apify.api_key — register at apify.com")
            return []

        # Multi-word keywords only — single words (Jira, SAFe) crash the actor.
        # Limit to _MAX_KEYWORDS to stay within free tier credits.
        keywords = [k for k in (profile.get("keywords") or []) if len(k.split()) >= 2]
        keywords = keywords[:_MAX_KEYWORDS]

        if not keywords:
            print("  SKIPPED [infojobs_api]: no multi-word keywords in profile")
            return []

        seen_ids: set = set()
        all_records: list = []

        for kw in keywords:
            try:
                resp = requests.post(
                    _RUN_URL,
                    params={"token": api_key, "timeout": _ACTOR_TIMEOUT},
                    json={"searchTerms": [kw], "maxItems": 50, "maxResultsPerSearch": 20},
                    timeout=_ACTOR_TIMEOUT + 10,
                )
                resp.raise_for_status()
                batch = resp.json()
                if not isinstance(batch, list):
                    batch = batch.get("items", []) if isinstance(batch, dict) else []
                for record in batch:
                    rid = record.get("offerId") or record.get("sourceUrl", "")
                    if rid and rid not in seen_ids:
                        seen_ids.add(rid)
                        all_records.append(record)
            except requests.RequestException as exc:
                print(f"  WARN [infojobs_api/{kw}]: {exc} — skipping keyword")

        self._save_cache(all_records)
        return all_records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        city = raw.get("city", "")
        province = raw.get("province", "")
        location_str = raw.get("location") or f"{city}, {province}".strip(", ")
        work_mode = (raw.get("workMode") or "").lower()

        is_remote = any(w in work_mode for w in ("teletrabajo", "remoto", "remote")) or \
                    "remote" in title.lower()

        url = raw.get("sourceUrl", "")

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("offerId") or url,
            "title": title,
            "company_name": raw.get("employer", ""),
            "company_domain": None,
            "url": url,
            "location": location_str,
            "remote": is_remote,
            "salary_min": raw.get("salaryMin"),
            "salary_max": raw.get("salaryMax"),
            "salary_currency": raw.get("salaryCurrency"),
            "posting_language": self._detect_language(title),
            "date_posted": (raw.get("publicationDate") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": raw.get("skills") or [],
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": raw.get("applicationUrl"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
