"""Jobteaser — Graduate and young professional job board (European).

Server-rendered. Jobs in <li> cards. Pagination: ?locale=fr&page=N.
Card texts: [company, title, contract_type, location]. Job UUID extracted from href.
posting_language detected from title.
"""

import re
import time
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource

SOURCE_NAME = "jobteaser"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_BASE_URL = "https://www.jobteaser.com"
_JOBS_URL = "https://www.jobteaser.com/fr/job-offers"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}
# Standard UUID at the start of job href slug
_UUID_RE = re.compile(r"^([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})")


class JobteaserSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        scraper_delay = self.config.get("network", {}).get("scraper_delay_seconds", 2)
        records = []
        seen_hrefs: set[str] = set()

        for page in range(1, self.max_pages + 1):
            url = _JOBS_URL if page == 1 else f"{_JOBS_URL}?locale=fr&page={page}"
            try:
                resp = requests.get(
                    url, headers=_HEADERS, timeout=self.timeout_scraper, verify=False
                )
            except requests.exceptions.Timeout:
                import logging
                logging.warning("jobteaser: timeout on page %d", page)
                break

            if resp.status_code in (403, 404):
                break
            resp.raise_for_status()

            soup = BeautifulSoup(resp.content, "lxml")
            job_links = soup.find_all(
                "a", href=lambda h: h and h.startswith("/fr/job-offers/")
            )
            if not job_links:
                break

            for a in job_links:
                href = a.get("href", "")
                if href in seen_hrefs:
                    continue
                seen_hrefs.add(href)

                slug = href[len("/fr/job-offers/"):]
                m = _UUID_RE.match(slug)
                external_id = m.group(1) if m else slug

                # Title is the link text directly.
                # Card (li): texts[0]=company (appears twice), texts[2]=title,
                # texts[3]=contract_type, texts[4]=location, texts[-1] may be
                # "Offre de la semaine" promo label.
                title = a.get_text(strip=True)
                if not title:
                    continue

                li = a.find_parent("li")
                texts = [t.strip() for t in li.stripped_strings if t.strip()] if li else []

                company_name = texts[0] if texts else ""
                # Location: last non-promo, non-timestamp text (not title, not company).
                # Skip: promo labels, "il y a X" / "X ago" timestamps, contract types.
                _SKIP_PREFIXES = ("il y a", "vor ", "ago", "hace")
                _PROMO = {
                    "offre de la semaine", "featured", "premium",
                    "candidature simplifiée", "candidature simplifiee",
                    "easy apply", "quick apply",
                }
                location = ""
                for t in reversed(texts):
                    tl = t.lower()
                    if tl in _PROMO:
                        continue
                    if any(tl.startswith(p) for p in _SKIP_PREFIXES):
                        continue
                    if t == title or t == company_name:
                        continue
                    location = t
                    break

                remote = "remote" in location.lower()

                records.append({
                    "external_id": external_id,
                    "title": title,
                    "company_name": company_name,
                    "url": _BASE_URL + href,
                    "location": location or "Europe",
                    "remote": remote,
                })

            if page < self.max_pages:
                time.sleep(scraper_delay)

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
            "location": raw.get("location") or "Europe",
            "remote": raw.get("remote", False),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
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
