"""Ageelink — French agile/digital recruitment agency board.

Server-rendered: the listing (`/offres-emploi?keywords=&page=N`, 6 jobs per page, 70 jobs on 12
pages on 2026-09-25) links every job as `/offres-emploi/job/<ref>/<slug>`, and each detail page
holds the contract, work mode, city and full description.
"""

import re
import time
import requests
from datetime import date
from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.dates import page_posted_date

SOURCE_NAME = "ageelink"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_LIST_URL = "https://www.ageelink.com/offres-emploi/"
_HEADERS = {"User-Agent": "Mozilla/5.0"}
_JOB_HREF = re.compile(r"^https://www\.ageelink\.com/offres-emploi/job/([^/]+)/")
# "CDI Hybride Paris 8ème Le Poste …" → contract + work mode + city, up to the next section
_LOCATION_RE = re.compile(r"\b(?:CDI|CDD|Freelance)\b(.{0,80}?)(?=\s+(?:Le Poste|Pour |Vous |En tant|Notre))", re.I)
# only a fully remote role counts; "3 jours remote / 2 jours Paris" is hybrid
_FULL_REMOTE_RE = re.compile(
    r"full remote|100\s?%\s?(?:remote|t[ée]l[ée]travail)|t[ée]l[ée]travail (?:complet|total)|remote first",
    re.I,
)


class AgeelinkSource(BaseSource):

    def _get(self, url: str) -> str:
        resp = requests.get(url, headers=_HEADERS, timeout=self.timeout_scraper)
        resp.raise_for_status()
        resp.encoding = "utf-8"
        return resp.text

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        # The listing is paginated, 6 jobs per page; an empty `keywords` returns every job. A list
        # page's job pages are read before the next list page: the title is only on the job page.
        # Stop on a page with no new job, so a site that repeats a page cannot loop forever.
        delay = self.config.get("waits", {}).get("pause_between_requests_seconds", 2)
        urls: list[str] = []
        records = []
        for page in range(1, self.max_pages + 1):
            soup = BeautifulSoup(self._get(f"{_LIST_URL}?keywords=&page={page}"), "lxml")
            page_urls = [a["href"] for a in soup.find_all("a", href=True) if _JOB_HREF.match(a["href"])]
            new = [u for u in dict.fromkeys(page_urls) if u not in urls]
            if not new:
                break
            urls.extend(new)
            for url in new:
                time.sleep(delay)
                records.append({"url": url, "ref": _JOB_HREF.match(url).group(1), "html": self._get(url)})
            if self.enough_jobs(records):
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        soup = BeautifulSoup(raw["html"], "lxml")
        og = soup.find("meta", property="og:title")
        title = re.sub(r"\s*-\s*Ageelink\s*$", "", og["content"]).strip() if og and og.get("content") else ""
        title = re.sub(r"\s+h/f$|\s+f/h$", "", title)

        article = soup.find("article")
        text = re.sub(r"\s+", " ", article.get_text(" ", strip=True)) if article else ""
        match = _LOCATION_RE.search(text)
        location = match.group(0).strip() if match else ""

        return {
            "source": SOURCE_NAME,
            "external_id": raw["ref"],
            "title": title,
            "company_name": "Ageelink (agency client)",
            "company_domain": "ageelink.com",
            "url": raw["url"],
            "location": location,
            "remote": bool(_FULL_REMOTE_RE.search(text)),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "fr",
            # JSON-LD JobPosting "datePosted" : " 15/07/2026 " (day first). The site changes it on the
            # same job over time; this is what the page said when it was read.
            "date_posted": page_posted_date(raw.get("html")),
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._clean_description(str(article)) if article else None,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
