"""Paradigma Digital — Single-company job board for Paradigma Digital (Spanish consultancy).

Server-rendered. All jobs in div.grid.pd-accordion as <a href="/empleo/ofertas/[slug]/"> links.
No per-job metadata in listing (no location/date). Titles may be truncated with "…".
Company: always "Paradigma Digital". posting_language = "es".
"""

import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource

SOURCE_NAME = "paradigma_digital"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 3
NEEDS_BROWSER = False

_BASE_URL = "https://www.paradigmadigital.com"
_JOBS_URL = "https://www.paradigmadigital.com/empleo/ofertas/"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}


class ParadigmaDigitalSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            resp = requests.get(
                _JOBS_URL, headers=_HEADERS, timeout=self.timeout_scraper, verify=False
            )
            resp.raise_for_status()
        except requests.exceptions.Timeout:
            import logging
            logging.warning("paradigma_digital: request timed out")
            return []

        soup = BeautifulSoup(resp.content, "lxml")
        records = []

        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            if "/empleo/ofertas/" not in href:
                continue
            if href in (_JOBS_URL, _BASE_URL + "/empleo/ofertas/"):
                continue
            # Slug: last non-empty path segment
            slug = href.rstrip("/").split("/")[-1]
            if not slug:
                continue

            title = a.get_text(strip=True)
            if not title:
                continue

            records.append({
                "external_id": slug,
                "title": title,
                "company_name": "Paradigma Digital",
                "company_domain": "paradigmadigital.com",
                "url": href if href.startswith("http") else _BASE_URL + href,
            })

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name", "Paradigma Digital"),
            "company_domain": raw.get("company_domain"),
            "url": url,
            "location": "Spain",
            "remote": False,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "es",
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
