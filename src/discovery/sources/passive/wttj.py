"""Welcome to the Jungle — E4 server-rendered HTML scraper.

Pattern: HTML scraper skeleton. Copy this for any E4 source.
TODOs below must be filled in after inspecting live markup with --test.
Run: scout search --source wttj --test
"""

import requests
from bs4 import BeautifulSoup
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "wttj"
SOURCE_TIER = "experimental"  # Next.js SPA — no public API, needs Playwright to render listings
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = True

_SEARCH_URL = "https://www.welcometothejungle.com/en/jobs"


class WTTJSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        keywords = " ".join((profile.get("keywords") or [])[:3])
        headers = {"User-Agent": "Mozilla/5.0 (compatible; scout/1.0)"}

        for page in range(1, self.max_pages + 1):
            resp = requests.get(
                _SEARCH_URL,
                params={"query": keywords, "page": page},
                headers=headers,
                timeout=self.timeout_scraper,
                verify=False,
            )
            if resp.status_code != 200:
                break

            soup = BeautifulSoup(resp.text, "lxml")
            # TODO: inspect live WTTJ markup and update this selector
            cards = soup.select("li[data-testid='search-results-list-item']")
            if not cards:
                break

            for card in cards:
                records.append({"_html": str(card), "_page": page, "_source_url": resp.url})

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        soup = BeautifulSoup(raw.get("_html", ""), "lxml")

        # TODO: replace all None / "" below after inspecting live card markup
        title = ""          # e.g. soup.select_one("h3.job-title").get_text(strip=True)
        company = ""        # e.g. soup.select_one(".company-name").get_text(strip=True)
        location = ""       # e.g. soup.select_one(".location").get_text(strip=True)
        url = ""            # e.g. "https://www.welcometothejungle.com" + card.select_one("a")["href"]
        external_id = ""    # e.g. from href slug or data attribute
        remote = False      # e.g. "Remote" in location or check for remote tag
        date_posted = None  # e.g. parse from card date element

        return {
            "source": SOURCE_NAME,
            "external_id": external_id,
            "title": title,
            "company_name": company,
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
