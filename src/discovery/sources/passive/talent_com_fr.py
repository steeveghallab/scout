"""talent_com_fr — BeautifulSoup scraper. Server-rendered HTML, first page only.

Probe 2026-09-08: fr.talent.com returns 20 server-rendered job cards per page.
Cards identified by data-job-id attribute. Title/company/location via JobCard_* class prefix
selectors (CSS module classes — prefix is stable, hash suffix may change on redeploys).
View links at /view?id={numeric_id}. No server-side pagination accessible — all tested
pagination params (?page=, ?start=, ?offset=) return the same first-page results.
Result: single-page scraper, 20 results per run.
"""

import logging
import re
from datetime import date

import requests
from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.dates import date_value

SOURCE_NAME = "talent_com_fr"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_SEARCH_URL = "https://fr.talent.com/jobs"
_BASE_URL = "https://fr.talent.com"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
_VIEW_ID_RE = re.compile(r"/view\?id=(\d+)")


def _first_by_class_substr(element, substr: str):
    """Find first descendant whose class attribute contains substr."""
    results = element.select(f'[class*="{substr}"]')
    return results[0] if results else None


class TalentComFrSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = " ".join(profile.get("keywords", ["product manager"]))
        locations = [loc for loc in profile.get("locations", []) if loc.lower() != "remote"]
        location_query = locations[0] if locations else "france"

        try:
            resp = requests.get(
                _SEARCH_URL,
                params={"k": keywords, "l": location_query},
                headers=_HEADERS,
                timeout=self.timeout_scraper,
            )
        except requests.exceptions.Timeout:
            logging.warning("talent_com_fr: timeout")
            self._save_cache([])
            return []

        if resp.status_code in (403, 404, 429):
            logging.warning("talent_com_fr: HTTP %d", resp.status_code)
            self._save_cache([])
            return []
        resp.raise_for_status()

        soup = BeautifulSoup(resp.content, "lxml")
        cards = soup.find_all(attrs={"data-job-id": True})
        records = []

        for card in cards:
            job_id = card.get("data-job-id", "")

            title_el = _first_by_class_substr(card, "JobCard_title")
            company_el = _first_by_class_substr(card, "JobCard_company")
            location_el = _first_by_class_substr(card, "JobCard_location")
            link_el = card.find("a", href=_VIEW_ID_RE)
            # <time datetime="2026-09-28T11:58:10Z">Dernière mise à jour : il y a 20 heures</time>
            time_el = card.find("time")

            title = title_el.get_text(strip=True) if title_el else ""
            company_name = company_el.get_text(strip=True) if company_el else ""
            location = location_el.get_text(strip=True) if location_el else ""
            href = link_el["href"] if link_el else ""

            id_match = _VIEW_ID_RE.search(href)
            external_id = id_match.group(1) if id_match else job_id
            url = _BASE_URL + href if href.startswith("/") else href

            if not title:
                continue

            records.append({
                "external_id": external_id,
                "title": title,
                "company_name": company_name,
                "url": url,
                "location": location or location_query,
                "date_updated": time_el.get("datetime", "") if time_el else "",
            })

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location = raw.get("location") or "France"
        url = raw.get("url") or ""
        remote = bool(re.search(r"\btélétravail\b|\bremote\b|\bdistance\b", location + " " + title, re.I))
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            # The only date talent.com gives: "Dernière mise à jour" (last update) of the card
            "date_posted": date_value(raw.get("date_updated")),
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
