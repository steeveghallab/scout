"""Jobgether — Global remote jobs board with match scoring.

Server-rendered. Cards are div.group with data-hk attribute. Job offer links: <a href="/offer/[hex-id]-[slug]">.
Company: p.text-muted-foreground sibling. Location tags: <a href="/remote-jobs/[location]">.
Search: /search-offers/<page>?keyword=<word>, page 1 same as /search-offers?keyword=<word>. Asking for a page
past the last one redirects (301) back to an earlier page (checked live 2026-11-17) — the signal a search has
no more pages. A search also stops at an empty page, or at limits.max_pages_per_source: reported.
The card (div.group) is kept whole in raw_data["card"], the job page's JSON-LD JobPosting in raw_data["job_page"].
"""

import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource

SOURCE_NAME = "jobgether"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 20
NEEDS_BROWSER = False

_BASE_URL = "https://jobgether.com"
_SEARCH_URL = "https://jobgether.com/search-offers"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}


def _parse_cards(html: str) -> list[dict]:
    """The job cards (div.group) of one search results page."""
    soup = BeautifulSoup(html, "lxml")
    records = []
    seen_hrefs: set[str] = set()

    for card in soup.find_all("div", class_="group"):
        offer_a = card.find("a", href=lambda h: h and h.startswith("/offer/"))
        if not offer_a:
            continue
        href = offer_a.get("href", "")
        if href in seen_hrefs:
            continue
        seen_hrefs.add(href)

        title = offer_a.get_text(strip=True)
        if not title:
            continue

        # hex ID from /offer/[hex]-[slug]
        parts = href.lstrip("/offer/").split("-", 1)
        external_id = parts[0] if parts else href

        # Company: p.text-muted-foreground sibling of the offer link
        company_name = ""
        parent_div = offer_a.parent
        company_p = parent_div.find("p", class_=lambda c: c and "text-muted-foreground" in c)
        if company_p:
            company_name = company_p.get_text(strip=True)

        # Location: <a href="/remote-jobs/[location]"> links inside card.
        # The last such link is always the role category (e.g. "Solutions Architect"),
        # not a geographic location — exclude it when there are multiple.
        location_links = card.find_all(
            "a", href=lambda h: h and h.startswith("/remote-jobs/") and h != "/remote-jobs/"
        )
        if len(location_links) > 1:
            location_links = location_links[:-1]
        location = ", ".join(a.get_text(strip=True) for a in location_links) or "Remote"

        records.append({
            "external_id": external_id,
            "title": title,
            "company_name": company_name,
            "url": _BASE_URL + href,
            "location": location,
            "card": str(card),
        })
    return records


class JobgetherSource(BaseSource):
    DATE_FROM_DETAIL = True   # publication date only on the job page (JSON-LD datePosted)
    KEEPS_JOB_PAGE = True

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records: list[dict] = []
        seen_ids: set[str] = set()
        for keyword in profile.get("keywords", []):
            found: list[dict] = []
            self.run_search(f"'{keyword}'", lambda: self._search(keyword, seen_ids, records, found),
                            jobs_of=lambda f: f, read=found)
            records += found or []
            if self.enough_jobs(records):
                break

        self._save_cache(records)
        if not self.page_limit_reached:
            self.mark_fetch_complete()
        return records

    def _search(self, keyword: str, seen_ids: set[str], records: list[dict], found: list[dict]) -> list[dict]:
        """The new jobs of one search, read page by page into `found`, until the site redirects to an earlier
        page (no more pages for this keyword), an empty page, or enough jobs with those of `records`; still
        going at the page limit: reported."""
        for page in range(1, self.max_pages + 1):
            with self.site_request(_SEARCH_URL):
                resp = requests.get(f"{_SEARCH_URL}/{page}", params={"keyword": keyword}, headers=_HEADERS,
                                    timeout=self.timeout_scraper)
            resp.raise_for_status()
            if resp.history:
                break
            # The page declares no charset: requests then decodes it as Latin-1 ("Managerâ€”AI" for
            # "Manager—AI"). Take UTF-8 when the bytes are valid UTF-8.
            if "charset" not in resp.headers.get("Content-Type", "").lower():
                try:
                    resp.content.decode("utf-8")
                    resp.encoding = "utf-8"
                except UnicodeDecodeError:
                    pass
            cards = _parse_cards(resp.text)
            if not cards:
                break
            for record in cards:
                if record["external_id"] not in seen_ids:
                    seen_ids.add(record["external_id"])
                    found.append(record)
            if self.enough_jobs(records + found):
                break
        else:
            if not self.page_limit_reached:
                self.mark_page_limit_reached()
        return found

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
            "location": raw.get("location") or "Remote",
            "remote": True,  # Jobgether is a remote-only board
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
            "raw_data": self._with_job_page(raw, url),
        }
