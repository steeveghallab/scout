"""linkedin — Server-rendered guest search scraper for LinkedIn Jobs.

Verified 2026-09-14: https://www.linkedin.com/jobs/search/?keywords=...&f_WT=2 returns
60 server-rendered job cards with no login required. The old guest API endpoint
(/jobs-guest/jobs/api/seeMoreJobPostings/) returns 404 as of this date — dead.

Pagination note: the `start` query param does NOT advance results on the server-rendered
page (start=0 and start=25 return identical card sets). One page of 60 cards is the full
yield from this endpoint without a login session.

Description: individual job view pages (/jobs/view/{id}/) were assumed login-gated but are
in fact guest-viewable (verified 2026-09-15, no login redirect) with the full body at
div.description__text — one extra request per kept job via the generic _fetch_description().
"""

import re
import time
from datetime import date

import requests
from bs4 import BeautifulSoup

from discovery.base import BaseSource

SOURCE_NAME = "linkedin"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_SEARCH_URL = "https://www.linkedin.com/jobs/search/"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}
_REMOTE_RE = re.compile(r"remote", re.I)


class LinkedInSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen_ids: set[str] = set()

        try:
            params = {
                "keywords": "product manager",
                "f_WT": "2",  # remote only
                "start": "0",
            }
            resp = requests.get(
                _SEARCH_URL,
                params=params,
                headers=_HEADERS,
                timeout=self.timeout_scraper,
            )
            if resp.status_code == 429:
                print(f"  WARN [{SOURCE_NAME}]: rate-limited (429) — returning 0 records")
                return []
            resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "lxml")
            cards = soup.select("ul.jobs-search__results-list li")
            if not cards:
                print(f"  WARN [{SOURCE_NAME}]: no cards found — page structure may have changed")
                return []

            for card in cards:
                rec = _parse_card(card)
                if not rec:
                    continue
                job_id = rec.get("job_id", "")
                if not job_id or job_id in seen_ids:
                    continue
                seen_ids.add(job_id)
                records.append(rec)

        except requests.exceptions.RequestException as e:
            print(f"  WARN [{SOURCE_NAME}]: request error — {e}")
            return []
        except Exception as e:
            print(f"  WARN [{SOURCE_NAME}]: unexpected error — {e}")
            return []

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        job_id = raw.get("job_id", "")
        title = raw.get("title", "")
        location = raw.get("location", "") or "Remote"
        # f_WT=2 guarantees remote; double-check location text as fallback
        remote = True if raw.get("_remote_filter") else bool(_REMOTE_RE.search(location))

        url = f"https://www.linkedin.com/jobs/view/{job_id}/" if job_id else ""

        return {
            "source": SOURCE_NAME,
            "external_id": job_id,
            "title": title,
            "company_name": raw.get("company", "") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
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


def _parse_card(card) -> dict | None:
    base = card.find("div", {"data-entity-urn": True})
    if not base:
        return None

    urn = base.get("data-entity-urn", "")
    job_id = urn.split(":")[-1] if urn else ""
    if not job_id:
        return None

    h3 = card.find("h3", class_="base-search-card__title")
    title = h3.get_text(strip=True) if h3 else ""
    if not title:
        return None

    h4 = card.find("h4", class_="base-search-card__subtitle")
    company = h4.get_text(strip=True) if h4 else ""

    loc_span = card.find("span", class_="job-search-card__location")
    location = loc_span.get_text(strip=True) if loc_span else ""

    time_el = card.find("time")
    date_posted = time_el.get("datetime") if time_el else None

    return {
        "job_id": job_id,
        "title": title,
        "company": company,
        "location": location,
        "date_posted": date_posted,
        "_remote_filter": True,  # fetched with f_WT=2
    }
