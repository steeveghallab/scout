"""glassdoor — requests + BeautifulSoup scraper for Glassdoor job listings.

Server-rendered HTML returns the same li[data-jobid] cards that Playwright used
to wait for — plain HTTP works; no browser required.
The card (li[data-jobid]) is kept whole in raw_data["card"], the job page's JSON-LD JobPosting in
raw_data["job_page"].
"""

import re
from datetime import date
from urllib.parse import quote

import requests
from bs4 import BeautifulSoup

from discovery.base import BaseSource

SOURCE_NAME = "glassdoor"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_BASE_URL = "https://www.glassdoor.com"
# The site reads the keyword from the path: its words joined by "-", KO0,N = its length.
# remoteWorkType=1 = remote filter; &p=N for pagination
_SEARCH_URL = (
    "https://www.glassdoor.com/Job/{slug}-jobs-SRCH_KO0,{length}.htm"
    "?remoteWorkType=1&p={page}"
)
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.glassdoor.com/",
}
# tldp=1 sets US locale; avoids geo-redirect on non-US IPs
_COOKIES = {"tldp": "1"}

_REMOTE_RE = re.compile(r"remote|teletrabajo|t[ée]l[ée]travail|distancia", re.I)
_JL_RE = re.compile(r"[?&]jl=(\d+)")


class GlassdoorSource(BaseSource):
    DATE_FROM_DETAIL = True   # publication date only on the job page (JSON-LD datePosted)
    KEEPS_JOB_PAGE = True

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen_ids = set()
        session = requests.Session()
        session.headers.update(_HEADERS)
        session.cookies.update(_COOKIES)

        enough = False
        for keyword in profile.get("keywords", []):
            if enough:
                break
            slug = quote(keyword.strip().lower().replace(" ", "-"))
            for page_num in range(1, self.max_pages + 1):
                url = _SEARCH_URL.format(slug=slug, length=len(keyword.strip()), page=page_num)
                try:
                    resp = session.get(url, timeout=self.timeout_scraper)
                    resp.raise_for_status()
                except Exception as e:
                    print(f"  WARN [{SOURCE_NAME}]: fetch error '{keyword}' page {page_num} — {e}")
                    break

                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.find_all("li", attrs={"data-jobid": True})
                if not cards:
                    break

                page_count = 0
                for card in cards:
                    rec = _parse_card(card)
                    jl_id = rec.get("job_id", "")
                    if not jl_id or jl_id in seen_ids:
                        continue
                    seen_ids.add(jl_id)
                    records.append(rec)
                    page_count += 1

                enough = self.enough_jobs(records)
                if page_count == 0 or enough:
                    break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location = raw.get("location", "")
        remote = raw.get("remote", False) or bool(_REMOTE_RE.search(location)) or bool(_REMOTE_RE.search(title))

        salary_min, salary_max, salary_currency = self._parse_salary_range(
            raw.get("_salary_text", "") or ""
        )

        url = raw.get("url", "")

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("job_id", ""),
            "title": title,
            "company_name": raw.get("company", "") or "",
            "company_domain": None,
            "url": url,
            "location": location or "Remote",
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": self._with_job_page(raw, url),
        }


def _parse_card(card) -> dict:
    title_el = card.find("a", attrs={"data-test": "job-title"})
    title = title_el.get_text(strip=True) if title_el else ""
    href = title_el.get("href", "") if title_el else ""
    url = href if href.startswith("http") else (_BASE_URL + href if href else "")

    jl_m = _JL_RE.search(href)
    job_id = jl_m.group(1) if jl_m else card.get("data-jobid", "")

    company_el = card.find("span", class_=lambda c: c and "compactEmployerName" in c)
    company = company_el.get_text(strip=True) if company_el else ""

    loc_el = card.find(attrs={"data-test": "emp-location"})
    location = loc_el.get_text(strip=True) if loc_el else ""

    salary_el = card.find(attrs={"data-test": "detailSalary"})
    salary_text = salary_el.get_text(strip=True) if salary_el else ""

    desc_el = card.find(attrs={"data-test": "descSnippet"})
    desc_snippet = desc_el.get_text(strip=True) if desc_el else ""

    return {
        "job_id": job_id,
        "title": title,
        "company": company,
        "location": location,
        "remote": bool(_REMOTE_RE.search(location)) or bool(_REMOTE_RE.search(title)),
        "_salary_text": salary_text,
        "_desc_snippet": desc_snippet,
        "url": url,
        "card": str(card),
    }
