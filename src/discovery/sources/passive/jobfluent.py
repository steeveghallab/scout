"""Jobfluent — Barcelona-focused job board.

Server-rendered list, `?page=N`, 25 jobs a page, newest first; past the last page a page comes back
empty. Job title links are <h3 class="offer-title"><a> with text "Title at Company".
Only the newer jobs show "added N days ago" on their card; every job page carries its own date as
`<meta itemprop="datePosted" content="YYYY-MM-DD">` in the ad's summary box. A job with no date
yet has its page loaded for it once (`_needs_page_for_date`); a saved date is reused.
All jobs are Barcelona-based (may include remote options). posting_language = "es".
"""

import re
import time
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource
from discovery.dates import relative_date

SOURCE_NAME = "jobfluent"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_BASE_URL = "https://www.jobfluent.com"
_JOBS_URL = "https://www.jobfluent.com/jobs-barcelona"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}
_SALARY_AMOUNT_RE = re.compile(r"[\d.,]+")


def _parse_salary_es(text: str) -> tuple[int | None, int | None]:
    """'60.000 € - 85.000 €' → (60000, 85000). Handles ES number format (. as thousands sep)."""
    nums = _SALARY_AMOUNT_RE.findall(text.replace(".", ""))
    ints = []
    for n in nums:
        try:
            ints.append(int(n))
        except ValueError:
            pass
    if not ints:
        return None, None
    return ints[0], ints[1] if len(ints) > 1 else None


def _parse_page(html: str) -> list[dict]:
    """The job cards of one list page."""
    records = []
    for h3 in BeautifulSoup(html, "lxml").find_all("h3", class_="offer-title"):
        a = h3.find("a", href=lambda h: h and "/jobs/" in h)
        if not a:
            continue
        raw_text = a.get_text(strip=True)
        href = a.get("href", "")
        slug = href.split("/jobs/")[-1].split("?")[0] if "/jobs/" in href else href

        # Split "Title at Company" — split on last " at "
        if " at " in raw_text:
            parts = raw_text.rsplit(" at ", 1)
            title = parts[0].strip()
            company_name = parts[1].strip()
        else:
            title = raw_text
            company_name = ""

        if not title:
            continue

        # Salary: span.salary > span.text-dark
        parent_div = h3.parent
        salary_min, salary_max = None, None
        currency = None
        salary_span = parent_div.find("span", class_="salary")
        if salary_span:
            salary_text = salary_span.get_text(strip=True)
            salary_min, salary_max = _parse_salary_es(salary_text)
            if salary_min:
                currency = "EUR"

        # Date: span.published-date ("added 4 days ago"); absent on older jobs
        date_span = parent_div.find("span", class_="published-date")
        date_text = date_span.get_text(strip=True) if date_span else ""

        records.append({
            "external_id": slug,
            "title": title,
            "company_name": company_name,
            "url": _BASE_URL + href if href.startswith("/") else href,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": currency,
            "date_raw": date_text,
        })
    return records


class JobfluentSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        delay = self.config.get("waits", {}).get("pause_between_requests_seconds", 2)
        records: list[dict] = []
        seen: set[str] = set()
        for page in range(1, self.max_pages + 1):
            if page > 1:
                time.sleep(delay)
            try:
                resp = requests.get(_JOBS_URL, params={"page": page}, headers=_HEADERS,
                                    timeout=self.timeout_scraper)
                resp.raise_for_status()
            except requests.RequestException as exc:
                print(f"  WARN [jobfluent] page {page}: {exc} — keeping the {len(records)} jobs of "
                      f"the earlier pages, not cached")
                return records
            new = [r for r in _parse_page(resp.text) if r["external_id"] not in seen]
            if not new:
                break
            seen.update(r["external_id"] for r in new)
            records.extend(new)
        else:
            print(f"  WARN [jobfluent]: stopped at the page ceiling "
                  f"(limits.max_pages_per_source={self.max_pages}); more pages may exist")

        self._save_cache(records)
        return records

    def _needs_page_for_date(self, url: str) -> bool:
        """Load the job page for its date only when no date was saved for this job yet."""
        return not (self._known_job(url) or {}).get("date_posted")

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
            "location": "Barcelona",
            "remote": False,
            "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"),
            "salary_currency": raw.get("salary_currency"),
            "posting_language": "es",
            "date_posted": relative_date(raw.get("date_raw")),   # "added 4 days ago"
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
