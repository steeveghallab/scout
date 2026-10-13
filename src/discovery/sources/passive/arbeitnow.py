"""Arbeitnow — E1 free JSON API, no auth. EU + remote jobs."""

import time
import requests
from datetime import date, datetime

from discovery.base import BaseSource

SOURCE_NAME = "arbeitnow"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "https://www.arbeitnow.com/api/job-board-api"


class ArbeitnowSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen_slugs: set[str] = set()
        headers = {"User-Agent": "scout-job-tool/1.0"}
        delay = self.config.get("waits", {}).get("pause_between_requests_seconds", 2)
        complete = True

        for page in range(1, self.max_pages + 1):
            try:
                resp = self._get_page(page, headers)
            except requests.RequestException as exc:
                if not records:
                    raise
                print(f"  WARN [arbeitnow]: page {page} failed ({exc}) — keeping the {len(records)} jobs "
                      f"from pages 1-{page - 1}, not cached")
                complete = False
                break
            if resp is None:
                print(f"  WARN [arbeitnow]: still 429 on page {page} after a wait — keeping the "
                      f"{len(records)} jobs from pages 1-{page - 1}, not cached")
                complete = False
                break

            data = resp.json()
            batch = data.get("data", [])
            new = [r for r in batch if r.get("slug") not in seen_slugs]
            seen_slugs.update(r.get("slug") for r in new)
            records.extend(new)
            # No new job = the site repeats a page; stop instead of looping to the ceiling
            if not new or not data.get("links", {}).get("next") or self.enough_jobs(records):
                break
            time.sleep(delay)

        if complete:
            self._save_cache(records)
        return records

    def _get_page(self, page: int, headers: dict):
        """One page of the API. On a 429, wait once and retry; returns None if it still says 429."""
        for attempt in (1, 2):
            resp = requests.get(_API_URL, params={"page": page}, headers=headers,
                                timeout=self.timeout_api)
            if resp.status_code != 429:
                resp.raise_for_status()
                return resp
            if attempt == 1:
                wait = int(resp.headers.get("Retry-After", 30))
                print(f"  WARN [arbeitnow]: 429 on page {page} — waiting {wait}s, then retrying once")
                time.sleep(wait)
        return None

    def normalize(self, raw: dict) -> dict:
        created_at = raw.get("created_at")
        if isinstance(created_at, int):
            date_posted = datetime.fromtimestamp(created_at).date().isoformat()
        else:
            date_posted = (str(created_at) or "")[:10] or None

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("slug", ""),
            "title": raw.get("title", ""),
            "company_name": raw.get("company_name", ""),
            "company_domain": None,
            "url": raw.get("url", ""),
            "location": raw.get("location", ""),
            "remote": bool(raw.get("remote")),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(raw.get("title", "")),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []) + list(raw.get("job_types") or []),
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
