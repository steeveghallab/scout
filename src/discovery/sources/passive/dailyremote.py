"""Daily Remote — Remote jobs board, product management category.

Server-rendered HTML. Job cards are <article class="lst-card">; pagination via ?page=N.
Company names are often hidden ("Company hidden"). All jobs are remote.
"""

import time
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource

SOURCE_NAME = "dailyremote"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_BASE_URL = "https://dailyremote.com"
_JOBS_URL = "https://dailyremote.com/remote-product-jobs"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}


class DailyremoteSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        scraper_delay = self.config.get("network", {}).get("scraper_delay_seconds", 2)
        records = []

        for page in range(1, self.max_pages + 1):
            url = _JOBS_URL if page == 1 else f"{_JOBS_URL}?page={page}"
            try:
                resp = requests.get(
                    url, headers=_HEADERS, timeout=self.timeout_scraper, verify=False
                )
            except requests.exceptions.Timeout:
                import logging
                logging.warning("dailyremote: timeout on page %d", page)
                break

            if resp.status_code in (403, 404):
                break
            resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "lxml")
            cards = soup.find_all("article", class_="lst-card")
            if not cards:
                break

            for card in cards:
                title_h2 = card.find("h2", class_="lst-card__title")
                if not title_h2:
                    continue
                title_a = title_h2.find("a", href=True)
                if not title_a:
                    continue
                title = title_a.get_text(strip=True)
                href = title_a.get("href", "")
                url_full = _BASE_URL + href if href.startswith("/") else href

                external_id = card.get("data-id", href.split("-")[-1])

                # Company: first non-dot span in byline
                company_name = ""
                byline = card.find("div", class_="lst-card__byline")
                if byline:
                    spans = [
                        s for s in byline.find_all("span")
                        if "lst-card__dot" not in s.get("class", [])
                    ]
                    if spans:
                        first = spans[0].get_text(strip=True)
                        company_name = "" if "hidden" in first.lower() else first

                # Location: lst-pill spans in lst-card__meta
                meta_div = card.find("div", class_="lst-card__meta")
                location = ""
                if meta_div:
                    pills = meta_div.find_all("span", class_="lst-pill")
                    parts = [p.get_text(strip=True) for p in pills if p.get_text(strip=True)]
                    location = ", ".join(parts) if parts else "Remote"

                records.append({
                    "external_id": str(external_id),
                    "title": title,
                    "company_name": company_name,
                    "url": url_full,
                    "location": location or "Remote",
                })

            if page < self.max_pages:
                time.sleep(scraper_delay)

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""

        # `location` is a comma-joined blob, e.g.
        # "United States, $60000 - $78000 per year, 0-2 yrs exp" — split it back out.
        parts = [p.strip() for p in (raw.get("location") or "").split(",") if p.strip()]
        location_parts, salary_text, exp_tag = [], "", None
        for p in parts:
            if "$" in p or "€" in p or "£" in p:
                salary_text = p
            elif "yrs exp" in p.lower() or "yr exp" in p.lower():
                exp_tag = p
            else:
                location_parts.append(p)
        location = ", ".join(location_parts) or "Remote"
        salary_min, salary_max, salary_currency = self._parse_salary_range(salary_text)

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": True,  # Daily Remote is a remote-only board
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(title),
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [exp_tag] if exp_tag else [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
