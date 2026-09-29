"""Kairós DS — Single-company job board for Kairós DS (Spanish tech consultancy).

Server-rendered. Jobs in <section id="jobs-*">. Each card: div.kt-widget4__info with
texts[0]=title, texts[1]=category, texts[2]=location, texts[3]=date.
Job URLs: /<slug>-<base64id>/. Remote detected from "Remoto" in location.
posting_language = "es".
"""

import re
import time
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource
from discovery.dates import relative_date

SOURCE_NAME = "kairosds"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 3
NEEDS_BROWSER = False

_BASE_URL = "https://jobs.kairosds.com"
_JOBS_URL = "https://jobs.kairosds.com"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}
# Pattern: /[slug]-[base64id]/ — exclude talent-community paths
_JOB_HREF_RE = re.compile(r"^/[a-z0-9][a-z0-9-]+-[A-Za-z0-9_-]{6,}/$")
_EXCLUDE_PATHS = {"/talent-community/join/", "/talent-community/login/"}


class KairosDsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            resp = requests.get(
                _JOBS_URL, headers=_HEADERS, timeout=self.timeout_scraper
            )
            resp.raise_for_status()
        except requests.exceptions.Timeout:
            import logging
            logging.warning("kairosds: request timed out")
            return []

        soup = BeautifulSoup(resp.content, "lxml")
        records = []
        seen_hrefs: set[str] = set()

        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            if href in _EXCLUDE_PATHS or not _JOB_HREF_RE.match(href):
                continue
            if href in seen_hrefs:
                continue
            seen_hrefs.add(href)

            # External ID: the base64-style suffix after the last hyphen block
            slug_part = href.strip("/")

            # Card metadata: div.kt-widget4__info is the card container
            card = a.find_parent("div", class_=lambda c: c and "kt-widget4__info" in c)
            if card is None:
                continue
            texts = [t.strip() for t in card.stripped_strings if t.strip()]

            title = texts[0] if texts else ""
            if not title:
                continue

            # texts[1] = category, texts[2] = location (may have newlines), texts[3] = date
            category = texts[1] if len(texts) > 1 else ""
            raw_location = texts[2] if len(texts) > 2 else ""
            date_raw = texts[3] if len(texts) > 3 else ""

            # Normalize location: collapse internal whitespace
            location = " ".join(raw_location.split())

            remote = "remoto" in location.lower()

            records.append({
                "external_id": slug_part,
                "title": title,
                "company_name": "Kairós DS",
                "company_domain": "kairosds.com",
                "url": _BASE_URL + href,
                "location": location or "Spain",
                "remote": remote,
                "category": category,
                "date_raw": date_raw,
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
            "company_name": raw.get("company_name", "Kairós DS"),
            "company_domain": raw.get("company_domain"),
            "url": url,
            "location": raw.get("location") or "Spain",
            "remote": raw.get("remote", False),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "es",
            "date_posted": relative_date(raw.get("date_raw")),   # "hace 3 días"
            "date_found": date.today().isoformat(),
            "tags": [raw.get("category")] if raw.get("category") else [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
