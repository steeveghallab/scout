"""Nodesk — Server-rendered remote jobs board.

RSS feeds all return 404. The /remote-jobs/ page serves 49 jobs in the initial HTML
(featured: li.bt.bg-indigo-050, regular: li.bt.bg-white). More load via Supabase JS.
Rewritten from RSS placeholder to BeautifulSoup scraper in E4.
The card (li.bt) is kept whole in raw_data["card"], the job page's JSON-LD JobPosting in raw_data["job_page"].
"""

import re
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource
from discovery.dates import relative_date

SOURCE_NAME = "nodesk"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_BASE_URL = "https://nodesk.co"
_JOBS_URL = "https://nodesk.co/remote-jobs/"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,*/*",
}
_DATE_PATTERN = re.compile(r"^(\d+[dw]|Today|Yesterday)$", re.IGNORECASE)


def _parse_annual_salary(text: str) -> tuple[int | None, int | None]:
    """'$150K – $250K' → (150000, 250000). Returns (None, None) for hourly/monthly."""
    if "/hr" in text or "/mo" in text or "/week" in text:
        return None, None
    nums = re.findall(r"\$(\d+(?:\.\d+)?)([Kk]?)", text)
    if not nums:
        return None, None

    def to_int(n, k):
        v = float(n)
        return int(v * 1000) if k.upper() == "K" else int(v)

    lo = to_int(*nums[0])
    hi = to_int(*nums[1]) if len(nums) > 1 else None
    return lo, hi


class NodeskSource(BaseSource):
    DATE_FROM_DETAIL = True   # featured jobs show no date on the list; the job page has datePosted
    KEEPS_JOB_PAGE = True

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            resp = requests.get(
                _JOBS_URL,
                headers=_HEADERS,
                timeout=self.timeout_scraper,
            )
            resp.raise_for_status()
        except requests.exceptions.Timeout:
            import logging
            logging.warning("nodesk: request timed out")
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        records = []

        # Job cards are <li class="bt ...">; both featured (bg-indigo-050) and regular (bg-white)
        for li in soup.find_all("li", class_="bt"):
            h2 = li.find("h2")
            if not h2:
                continue
            title_a = h2.find("a", href=True)
            if not title_a:
                continue
            href = title_a.get("href", "")
            if not href.startswith("/remote-jobs/") or href == "/remote-jobs/":
                continue
            title = title_a.get_text(strip=True)
            if not title:
                continue

            # Company: h3 text (may or may not have an inner <a>)
            h3 = li.find("h3")
            company_name = h3.get_text(strip=True) if h3 else ""

            # Location: first h5
            h5 = li.find("h5")
            location = h5.get_text(strip=True) if h5 else "Remote"

            # Extract all text nodes for salary + date
            all_texts = [t.strip() for t in li.stripped_strings if t.strip()]

            salary_text = next((t for t in all_texts if t.startswith("$")), "")
            salary_min, salary_max = _parse_annual_salary(salary_text)

            date_raw = next(
                (t for t in reversed(all_texts) if _DATE_PATTERN.match(t) and t not in ("Remote:",)),
                "",
            )

            records.append({
                "title": title,
                "company_name": company_name,
                "url": _BASE_URL + href,
                "location": location,
                "salary_min": salary_min,
                "salary_max": salary_max,
                "salary_text": salary_text,
                "date_raw": date_raw,
                "card": str(li),
            })

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url", "")
        slug = url.split("/remote-jobs/")[-1].rstrip("/") if "/remote-jobs/" in url else url

        return {
            "source": SOURCE_NAME,
            "external_id": slug,
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": raw.get("location") or "Remote",
            "remote": True,  # Nodesk is a remote-only board
            "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"),
            "salary_currency": "USD" if raw.get("salary_min") else None,
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": relative_date(raw.get("date_raw")),   # "Today", "4d"
            "date_found": date.today().isoformat(),
            "tags": [],
            # The ad alone: div.grey-800 (the generic scrape also took the tags, share buttons
            # and "Subscribe to Apply" around it)
            "description": self._fetch_description(url, "div.grey-800"),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": self._with_job_page(raw, url),
        }
