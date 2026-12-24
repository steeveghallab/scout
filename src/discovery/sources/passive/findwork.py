"""Findwork — remote-focused global tech job board.

Public website scraper — no credentials required.
Replaced Token API with public HTML scraper — 2026-09-14.

The search page (findwork.dev/?search=<kw>&page=<n>) is server-rendered Django HTML.
Cards: div[id^='job-'] rows. Title/company in h4, location in first small, remote
detected from badge-secondary, tags from badge-primary links, date from float-right small.
Full descriptions from the job pages via `BaseSource._fetch_description()` in `normalize()`: only
for kept jobs, saved descriptions reused, a job saved without one loaded again on the next run. The
description is the longest `div.col-12.pr-md-5.pl-md-5` block on the page that does not start with
"Keywords" (the generic selectors of the base class miss it on most pages).
The same page's JSON-LD gives the work place (`jobLocationType` TELECOMMUTE → remote; the list's
location is often empty): saved in `raw_data["detail"]` and reused with the description.
The job list is cached only when every search page answered.
The card (div[id^='job-']) is kept whole in raw_data["card"], the job page's JSON-LD JobPosting in
raw_data["job_page"].
"""

import re
import requests
from datetime import date, timedelta

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.dates import page_job_data, page_work_place

SOURCE_NAME = "findwork"
SOURCE_TIER = "best_effort"
NEEDS_BROWSER = False

_BASE_URL = "https://findwork.dev"
_SEARCH_URL = f"{_BASE_URL}/"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

# Job URL pattern: /XXXXXXX/title-slug-at-company
_JOB_HREF_RE = re.compile(r"^/[A-Za-z0-9]{5,12}/[a-z0-9-]+-at-[a-z0-9-]+$")


def _parse_relative_date(text: str) -> str | None:
    """Convert '1 week ago', '3 months ago', etc. → ISO date string."""
    text = (text or "").lower().strip()
    m = re.search(r"(\d+)\s+(day|week|month)", text)
    if not m:
        return None
    n, unit = int(m.group(1)), m.group(2)
    days = n if unit == "day" else n * 7 if unit == "week" else n * 30
    return (date.today() - timedelta(days=days)).isoformat()


class FindworkSource(BaseSource):
    KEEPS_JOB_PAGE = True

    def __init__(self, config: dict):
        super().__init__(config)
        self._places: dict[str, dict] = {}   # url → page_work_place() of the job page

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = (profile.get("keywords") or [])[:3]
        records: list[dict] = []
        seen_ids: set[str] = set()
        complete = True

        enough = False
        for keyword in keywords:
            if enough:
                break
            for page in range(1, self.max_pages + 1):
                try:
                    resp = requests.get(
                        _SEARCH_URL,
                        params={"search": keyword, "page": page},
                        headers=_HEADERS,
                        timeout=self.timeout_scraper,
                    )
                    if resp.status_code == 404:
                        break  # past the last page findwork answers 404: no more pages
                    resp.raise_for_status()
                except requests.RequestException as exc:
                    print(f"  WARN [findwork/{keyword} p{page}]: {exc} — keeping what was fetched, not cached")
                    complete = False
                    break

                soup = BeautifulSoup(resp.text, "lxml")
                card_divs = soup.select("div[id^='job-']")
                if not card_divs:
                    break

                for card in card_divs:
                    card_html = str(card)   # before the title is read: that takes the company out of the card
                    job_id = card.get("id", "").replace("job-", "")
                    if not job_id or job_id in seen_ids:
                        continue

                    link = card.select_one(f"a[href]")
                    if not link or not _JOB_HREF_RE.match(link.get("href", "")):
                        continue

                    href = link.get("href")
                    job_url = _BASE_URL + href

                    h4 = link.select_one("h4")
                    company_span = h4.select_one("span.text-danger") if h4 else None
                    company = company_span.get_text(strip=True) if company_span else ""

                    # Title: h4 text, stripping the company span and the comma
                    if h4:
                        if company_span:
                            company_span.extract()
                        raw_title = h4.get_text(separator=" ").strip().rstrip(",").strip()
                    else:
                        raw_title = ""

                    # Location: first small.d-block inside the link
                    smalls = link.select("small.d-block")
                    location = smalls[0].get_text(strip=True) if smalls else ""

                    # Remote and tags from badge spans in the right column
                    right_col = card.select_one("div.col-3")
                    is_remote = False
                    tags: list[str] = []
                    if right_col:
                        for badge_a in right_col.select("a[href]"):
                            badge_text = badge_a.get_text(strip=True)
                            badge_href = badge_a.get("href", "")
                            if "remote" in badge_href or badge_text == "remote":
                                is_remote = True
                            elif badge_href.endswith("-jobs") and badge_text:
                                tags.append(badge_text)

                        date_el = right_col.select_one("small.float-right")
                        date_text = date_el.get_text(strip=True) if date_el else ""
                    else:
                        date_text = ""

                    seen_ids.add(job_id)
                    records.append({
                        "id": job_id,
                        "url": job_url,
                        "role": raw_title,
                        "company_name": company,
                        "location": location,
                        "remote": is_remote,
                        "keywords": tags,
                        "date_posted": _parse_relative_date(date_text),
                        "card": card_html,
                    })

                enough = self.enough_jobs(records)
                # If fewer cards than expected, no more pages
                if enough or len(card_divs) < 10:
                    break

        if complete:
            self._save_cache(records)
        return records

    def _fetch_description_uncached(self, url: str, selector: str | None = None) -> str | None:
        self._count_detail(url, reused=False)
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=self.timeout_scraper)
            resp.raise_for_status()
            self._places[url] = page_work_place(resp.text)
            self._job_pages[url] = page_job_data(resp.text)
            soup = BeautifulSoup(resp.text, "lxml")
            blocks = [b for b in soup.select("div.col-12.pr-md-5.pl-md-5")
                      if not b.get_text(strip=True).startswith("Keywords")]
            if blocks:
                best = max(blocks, key=lambda b: len(b.get_text(strip=True)))
                text = self._clean_description(str(best))
                if text and len(text) > 40:
                    return text
        except Exception as exc:
            print(f"  WARN [findwork] description fetch failed for {url}: {exc}")
            return None
        return super()._fetch_description_uncached(url, selector)

    def normalize(self, raw: dict) -> dict:
        location_str = raw.get("location", "")
        title = raw.get("role", "")
        keywords_list = raw.get("keywords") or []
        is_remote = bool(raw.get("remote")) or "remote" in (title + location_str).lower()
        url = raw.get("url", "")
        description = self._fetch_description(url)
        place = None
        if not self._defer_details:
            place = self._places.get(url) or (self._known_job(url) or {}).get("detail") or {}
            is_remote = is_remote or bool(place.get("remote"))
            if not location_str:
                where = place.get("city") or ", ".join(place.get("countries") or []) or place.get("country")
                location_str = where or ("Remote" if is_remote else "")

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": title,
            "company_name": raw.get("company_name", ""),
            "company_domain": None,
            "url": raw.get("url", ""),
            "location": location_str,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": raw.get("date_posted"),
            "date_found": date.today().isoformat(),
            "tags": keywords_list if isinstance(keywords_list, list) else [],
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": self._with_job_page({**raw, "detail": place} if place else raw, url),
        }
