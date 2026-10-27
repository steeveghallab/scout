"""Jobspresso — WordPress WP Job Manager HTML scraper.

RSS feed is dead (0 items). WP REST API times out from client machine.
The /remote-jobs/ page is server-rendered via WP Job Manager with 20 listings.
"Load more" uses AJAX — no static pagination beyond the initial 20.
Rewritten from RSS placeholder to BeautifulSoup scraper in E4.
The card (li.job_listing) is kept whole in raw_data["card"], the job page's JSON-LD JobPosting in
raw_data["job_page"].
"""

import re
import requests
from datetime import date, datetime, timedelta

from bs4 import BeautifulSoup
from discovery.base import BaseSource

SOURCE_NAME = "jobspresso"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_JOBS_URL = "https://jobspresso.co/remote-jobs/"
_ID_RE = re.compile(r"job_listing-(\d+)")


def _parse_relative_date(text: str) -> str | None:
    """'August 28' → ISO date string (infers current year, rolls back if future)."""
    text = text.strip()
    if not text:
        return None
    try:
        today = date.today()
        dt = datetime.strptime(f"{text} {today.year}", "%B %d %Y").date()
        if dt > today + timedelta(days=1):
            dt = dt.replace(year=today.year - 1)
        return dt.isoformat()
    except ValueError:
        return None


class JobspressoSource(BaseSource):
    KEEPS_JOB_PAGE = True

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            resp = requests.get(
                _JOBS_URL,
                headers={"User-Agent": self.identify_as},
                timeout=self.timeout_scraper,
            )
            resp.raise_for_status()
        except requests.exceptions.Timeout:
            import logging
            logging.warning("jobspresso: request timed out")
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        records = []

        for li in soup.find_all("li", class_="job_listing"):
            url = li.get("data-href", "")
            if not url:
                url_a = li.find("a", class_="job_listing-clickbox")
                url = (url_a.get("href", "") if url_a else "")

            id_match = _ID_RE.search(li.get("id", ""))
            external_id = id_match.group(1) if id_match else url

            h3 = li.find("h3", class_="job_listing-title")
            title = h3.get_text(strip=True) if h3 else ""
            if not title:
                continue

            company_div = li.find("div", class_="job_listing-company")
            company_strong = company_div.find("strong") if company_div else None
            company_name = (company_strong.get_text(strip=True) if company_strong else "")

            loc_div = li.find("div", class_="job_listing-location")
            location = loc_div.get_text(strip=True) if loc_div else "Remote"

            date_li = li.find("li", class_="job_listing-date")
            date_raw = date_li.get_text(strip=True) if date_li else ""

            type_li = li.find("li", class_=re.compile(r"job_listing-type"))
            tag = type_li.get_text(strip=True) if type_li else ""

            records.append({
                "external_id": external_id,
                "title": title,
                "company_name": company_name,
                "url": url,
                "location": location,
                "date_raw": date_raw,
                "tag": tag,
                "card": str(li),
            })

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location = (raw.get("location") or "Remote").strip()
        url = raw.get("url") or ""

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": True,  # Jobspresso is a remote-only board
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": _parse_relative_date(raw.get("date_raw", "")),
            "date_found": date.today().isoformat(),
            "tags": [raw.get("tag")] if raw.get("tag") else [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": self._with_job_page(raw, url),
        }
