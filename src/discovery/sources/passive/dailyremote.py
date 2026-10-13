"""Daily Remote — Remote jobs board, product management category.

Server-rendered HTML. Job cards are <article class="lst-card">; pagination via ?page=N.
Company names are often hidden ("Company hidden"). All jobs are remote.

The detail page has no usable description: that block is paywalled and shows placeholder Latin
text (checked 2026-09-25), and there is no JobPosting JSON. What it does show is the skill tags
(`div.dj-tags a.dj-tag`), the company size and industry (`.dj-company-card__tag`) and sometimes
the real company name (`.dj-company-card__name`). Those go into `tags` / `company_name`, and the
parsed values are kept in `raw_data["detail"]` so later runs reuse them instead of loading the
page again. `description` stays empty.
"""

import time
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource
from discovery.dates import relative_date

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

    def __init__(self, config: dict):
        super().__init__(config)
        self._detail_cache: dict[str, dict] = {}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        scraper_delay = self.config.get("waits", {}).get("pause_between_requests_seconds", 2)
        records = []

        for page in range(1, self.max_pages + 1):
            url = _JOBS_URL if page == 1 else f"{_JOBS_URL}?page={page}"
            try:
                resp = requests.get(
                    url, headers=_HEADERS, timeout=self.timeout_scraper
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

                # Byline: company (first non-dot span) and when it was posted ("40 mins ago")
                company_name = ""
                date_text = ""
                byline = card.find("div", class_="lst-card__byline")
                if byline:
                    spans = [
                        s for s in byline.find_all("span")
                        if "lst-card__dot" not in s.get("class", [])
                    ]
                    if spans:
                        first = spans[0].get_text(strip=True)
                        company_name = "" if "hidden" in first.lower() else first
                    date_text = next((s.get_text(strip=True) for s in spans
                                      if relative_date(s.get_text(strip=True))), "")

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
                    "date_text": date_text,
                })

            if self.enough_jobs(records):
                break
            if page < self.max_pages:
                time.sleep(scraper_delay)

        self._save_cache(records)
        return records

    @staticmethod
    def _parse_detail(html: str) -> dict:
        """Skills, company facts and company name from a detail page (empty pieces left out)."""
        soup = BeautifulSoup(html, "lxml")
        skills = [a.get_text(strip=True) for a in soup.select("div.dj-tags a.dj-tag")]
        facts = [" ".join(s.get_text(" ", strip=True).split())
                 for s in soup.select(".dj-company-card__tag")]
        name_el = soup.select_one(".dj-company-card__name")
        name = name_el.get_text(strip=True) if name_el else ""
        detail: dict = {}
        if skills:
            detail["skills"] = skills
        if facts:
            detail["facts"] = [f for f in facts if f]
        if name and "hidden" not in name.lower():
            detail["company"] = name
        return detail

    def _detail(self, url: str) -> dict:
        """Detail-page data for a job: reused from an earlier run when saved, else loaded once.
        Nothing is loaded while run() is only deciding keep/drop."""
        if not url or self._defer_details:
            return {}
        known = (self._known_job(url) or {}).get("detail")
        if known is not None:
            self._count_detail(reused=True)
            return known
        if url in self._detail_cache:
            return self._detail_cache[url]
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=self.timeout_scraper)
            resp.raise_for_status()
            detail = self._parse_detail(resp.text)
        except Exception as exc:
            print(f"  WARN [dailyremote] detail page failed for {url}: {exc}")
            detail = {}
        self._detail_cache[url] = detail
        self._count_detail(reused=False)
        return detail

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

        detail = self._detail(url)
        tags = ([exp_tag] if exp_tag else []) + detail.get("skills", []) + detail.get("facts", [])

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or detail.get("company", ""),
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": True,  # Daily Remote is a remote-only board
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": relative_date(raw.get("date_text")),   # "40 mins ago", "3 days ago"
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": None,  # paywalled on the site, see the module docstring
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": {**raw, "detail": detail} if detail else raw,
        }
