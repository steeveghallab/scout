"""jobup_ch — LD+JSON parser.

Each search page embeds a schema.org ItemList of JobPosting objects as
application/ld+json. More stable than card-level HTML parsing.

Probe 2026-09-18: no JSON API found (api.jobup.ch DNS dead, /api/v1 returns 404).
LD+JSON ItemList confirmed on every search page: 20-22 items, pagination via ?page=N.
identifier.value = UUID used as external_id. datePosted = ISO 8601 datetime.
Description field in LD+JSON is a generic placeholder — detail page still needed.
"""

import json
import logging
import time
from datetime import date

import requests
from bs4 import BeautifulSoup

from discovery.base import BaseSource

SOURCE_NAME = "jobup_ch"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_SEARCH_URL = "https://www.jobup.ch/en/jobs/"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def _extract_ldjson_jobs(html: str) -> list[dict]:
    """Extract JobPosting dicts from the ItemList LD+JSON block embedded in the page."""
    soup = BeautifulSoup(html, "lxml")
    jobs = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "{}")
        except Exception:
            continue
        for item in (data if isinstance(data, list) else [data]):
            if item.get("@type") != "ItemList":
                continue
            for elem in item.get("itemListElement", []):
                jp = elem.get("item", {})
                if jp.get("@type") != "JobPosting":
                    continue
                identifier = jp.get("identifier", {}) or {}
                hiring_org = jp.get("hiringOrganization", {}) or {}
                location_obj = jp.get("jobLocation", {}) or {}
                address = location_obj.get("address", {}) or {}
                raw_date = jp.get("datePosted", "")
                jobs.append({
                    "external_id": identifier.get("value", ""),
                    "title": jp.get("title", ""),
                    "company_name": hiring_org.get("name", ""),
                    "url": jp.get("url", ""),
                    "location": address.get("addressLocality", "") or "Switzerland",
                    "date_posted": raw_date[:10] if raw_date else None,
                })
            break  # only one ItemList per page
    return jobs


class JobupChSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = " ".join(profile.get("keywords", ["product manager"]))
        scraper_delay = self.config.get("network", {}).get("scraper_delay_seconds", 2)
        records = []

        for page in range(1, self.max_pages + 1):
            try:
                resp = requests.get(
                    _SEARCH_URL,
                    params={"term": keywords, "onlyremote": "true", "page": page},
                    headers=_HEADERS,
                    timeout=self.timeout_scraper,
                )
            except requests.exceptions.Timeout:
                logging.warning("jobup_ch: timeout on page %d", page)
                break

            if resp.status_code in (403, 404, 429):
                logging.warning("jobup_ch: HTTP %d on page %d", resp.status_code, page)
                break
            resp.raise_for_status()

            page_jobs = _extract_ldjson_jobs(resp.text)
            if not page_jobs:
                break

            records.extend(page_jobs)

            if page < self.max_pages:
                time.sleep(scraper_delay)

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location = raw.get("location") or "Switzerland"
        url = raw.get("url") or ""
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": True,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": raw.get("date_posted"),
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
