"""RemoteFR — French remote jobs board.

Server-rendered. Job cards are <li> elements containing an <a href="/emploi-teletravail/[slug]/">.
"Afficher plus d'annonces" uses lazy-load JS — only first-page jobs available via HTTP.
All jobs are remote (French remote board). posting_language = "fr".
"""

import re
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource

SOURCE_NAME = "remotefr"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_BASE_URL = "https://www.remotefr.com"
_JOBS_URL = "https://www.remotefr.com"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class RemotefRSource(BaseSource):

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
            logging.warning("remotefr: request timed out")
            return []

        # Site sends ISO-8859-1 header but content is UTF-8 — use bytes to let lxml detect.
        soup = BeautifulSoup(resp.content, "lxml")
        records = []

        for a in soup.find_all("a", href=lambda h: h and h.startswith("/emploi-teletravail/")):
            href = a.get("href", "")
            slug = href.strip("/").split("/")[-1] if "/" in href else href

            # All text nodes in the card link
            texts = [t.strip() for t in a.stripped_strings if t.strip()]
            if not texts:
                continue

            # Title: first text (p.text-pink-700) — always position 0
            title = texts[0]
            if not title:
                continue

            # Date: text matching YYYY-MM-DD (reliable anchor)
            date_str = next((t for t in texts if _ISO_DATE_RE.match(t)), None)

            # Job tags appear in DOM before company/location — exclude them
            tag_texts = {t.get_text(strip=True) for t in a.find_all("a", class_="job_tag")}

            # Non-tag, non-date texts after title: [company, location]
            non_meta = [
                t for t in texts[1:]
                if not _ISO_DATE_RE.match(t) and t not in tag_texts
            ]
            company_name = non_meta[0] if non_meta else ""
            location = non_meta[1] if len(non_meta) > 1 else "France"

            records.append({
                "external_id": slug,
                "title": title,
                "company_name": company_name,
                "url": _BASE_URL + href,
                "location": location,
                "date_str": date_str,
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
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": raw.get("location") or "France",
            "remote": True,  # RemoteFR is a remote-only board
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "fr",
            "date_posted": raw.get("date_str"),
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
