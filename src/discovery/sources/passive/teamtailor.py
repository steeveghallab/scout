"""TeamTailor ATS — E3 public JSON endpoint. No auth required.

Each company on TeamTailor has a public careers page at <slug>.teamtailor.com.
The public jobs endpoint (/jobs.json) returns all open positions as JSON Feed
(https://jsonfeed.org/) — NOT JSON:API. Response shape:
  {"version": "...", "title": "...", "items": [...jobs...]}
Each item: id, title, url, date_published, content_html, _jobposting (schema.org)

Add slugs to config/settings.yaml under teamtailor.companies.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "teamtailor"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_JOBS_URL = "https://{slug}.teamtailor.com/jobs.json"
_HEADERS = {
    "User-Agent": "scout-job-tool/1.0",
    "Accept": "application/json",
}

# Default slugs verified live as of 2026-09-08.
# factorial + travelperk both return 404 — they don't use TeamTailor.
# schibsted (EU media) and softonic (BCN) are confirmed working.
DEFAULT_SLUGS: list[str] = [
    "schibsted",
    "softonic",
]


class TeamtailorSource(BaseSource):

    def _slugs(self) -> list[str]:
        extra = self.config.get("teamtailor", {}).get("companies", [])
        seen = set()
        result = []
        for slug in DEFAULT_SLUGS + list(extra):
            if slug not in seen:
                seen.add(slug)
                result.append(slug)
        return result

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        for slug in self._slugs():
            try:
                resp = requests.get(
                    _JOBS_URL.format(slug=slug),
                    headers=_HEADERS,
                    timeout=self.timeout_scraper,
                )
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                payload = resp.json()

                # JSON Feed format: {"items": [...]}
                items = payload.get("items", []) if isinstance(payload, dict) else payload

                for job in items:
                    job["_slug"] = slug
                    records.append(job)

            except Exception as exc:
                print(f"  WARN [teamtailor/{slug}]: {exc}")
            if self.enough_jobs(records):
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        # JSON Feed format — fields: id, title, url, date_published, _jobposting
        title = raw.get("title", "")
        url = raw.get("url", "")

        # schema.org JobPosting block embedded in _jobposting
        jp = raw.get("_jobposting") or {}
        company_name = (jp.get("hiringOrganization") or {}).get("name", "") or raw.get("_slug", "")
        date_str = (jp.get("datePosted") or raw.get("date_published") or "")[:10] or None

        # Location from first jobLocation entry
        job_locations = jp.get("jobLocation") or []
        if isinstance(job_locations, dict):
            job_locations = [job_locations]
        location = ""
        if job_locations:
            addr = (job_locations[0].get("address") or {})
            city = addr.get("addressLocality") or ""
            country = addr.get("addressCountry") or ""
            parts = [p for p in [city, country] if p]
            location = ", ".join(parts)

        # Remote detection: prefer schema.org jobLocationType=TELECOMMUTE;
        # fall back to explicit "remote" in title or location only (not description —
        # descriptions often mention "remote" in passing for on-site roles).
        job_location_type = jp.get("jobLocationType", "")
        if job_location_type == "TELECOMMUTE":
            is_remote = True
        else:
            combined = (title + " " + location).lower()
            is_remote = "remote" in combined or "telecommute" in combined or "anywhere" in combined

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": title,
            "company_name": company_name,
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": date_str,
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._clean_description(raw.get("content_html", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
