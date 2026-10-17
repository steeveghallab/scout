"""Jobfluent — Spanish startup job board. Its only lists (home page, Site Directory) are Barcelona,
Madrid, Valencia (`/jobs-<city>`) and Remote (`/jobs-remote`). It has no list per town: a place it
does not know shows the Barcelona list, and the page heading ("Startup jobs in <place>") names the
list shown. A remote job belongs to a city ("in Madrid or Remote"); a job link ends with that city
(`/jobs/product-owner-ux-madrid-2694a2`). A job of a city list that can be done remotely is also in
the Remote list.

Server-rendered lists, `?page=N`, 25 jobs a page, newest first; past the last page a page comes back
empty. Job title links are <h3 class="offer-title"><a> with text "Title at Company".
Every card shows "added N days ago", one day later than the real date; every job page carries its own
date as `<meta itemprop="datePosted" content="YYYY-MM-DD">` in the ad's summary box. A job with no
date saved yet has its page loaded for it once (`_needs_page_for_date`); a saved date is reused. The
card's count is the date only when neither the page nor a saved date gives one.
The site has no "published since" filter: a list is read newest first and stops at the first card whose
date is older than fetch_since(); the card's count is one day too late, so an older card is an older job.
A card with no date does not stop the list.
posting_language = "es".
"""

import re
import time
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource
from discovery.dates import relative_date
from discovery.places import city_name
from discovery.work_mode import _fold, wants_remote

SOURCE_NAME = "jobfluent"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_BASE_URL = "https://www.jobfluent.com"
_HEADING_RE = re.compile(r"jobs in (.+)", re.I)
_LINK_CITY_RE = re.compile(r"-([a-z]+)-[0-9a-f]{6}$")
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


def _list_places(profile: dict) -> list[str]:
    """The profile's cities, then Remote when the profile's locations include it."""
    cities = [city_name(loc) for loc in (profile.get("locations") or []) if loc.strip().lower() != "remote"]
    return [*cities, "Remote"] if wants_remote(profile) else cities


def _city_from_link(slug: str) -> str | None:
    """The job's city, the last word of its link: "product-owner-ux-madrid-2694a2" → "Madrid"."""
    m = _LINK_CITY_RE.search(slug)
    return m.group(1).capitalize() if m else None


def _list_url(place: str) -> str:
    return f"{_BASE_URL}/jobs-{'-'.join(_fold(place).split())}"


def _shown_place(html: str) -> str | None:
    """The place whose list the page shows, from its heading "Startup jobs in <place>"."""
    h1 = BeautifulSoup(html, "lxml").find("h1")
    m = _HEADING_RE.search(h1.get_text(" ", strip=True)) if h1 else None
    return m.group(1).strip() if m else None


class JobfluentSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        since = self.fetch_since().isoformat()
        delay = self.config.get("waits", {}).get("pause_between_requests_seconds", 2)
        records: list[dict] = []
        by_id: dict[str, dict] = {}   # a job found in several lists is kept once, with every list named
        requested = False
        enough = False
        for place in _list_places(profile):
            if enough:
                break
            in_list: set[str] = set()
            for page in range(1, self.max_pages + 1):
                if requested:
                    time.sleep(delay)
                requested = True
                try:
                    resp = requests.get(_list_url(place), params={"page": page}, headers=_HEADERS,
                                        timeout=self.timeout_scraper)
                    resp.raise_for_status()
                except requests.RequestException as exc:
                    print(f"  WARN [jobfluent] {place} page {page}: {exc} — keeping the {len(records)} jobs "
                          f"of the earlier pages, not cached")
                    return records
                if page == 1:
                    shown = _shown_place(resp.text)
                    if shown and _fold(shown) != _fold(place):
                        print(f"  [jobfluent] no list for {place}: the site shows the {shown} list; "
                              f"{place} skipped")
                        break
                cards = [r for r in _parse_page(resp.text) if r["external_id"] not in in_list]
                if not cards:
                    break
                new, older = [], False
                for r in cards:
                    posted = relative_date(r["date_raw"])
                    if posted and posted < since:
                        older = True    # newest first: every card after this one is older too
                        break
                    new.append(r)
                in_list.update(r["external_id"] for r in new)
                for r in new:
                    if r["external_id"] in by_id:
                        by_id[r["external_id"]]["lists"].append(place)
                    else:
                        r["lists"] = [place]
                        by_id[r["external_id"]] = r
                        records.append(r)
                enough = self.enough_jobs(records)
                if enough or older:
                    break
            else:
                self.mark_page_limit_reached()

        self._save_cache(records)
        if not self.page_limit_reached:
            self.mark_fetch_complete()
        return records

    def _needs_page_for_date(self, url: str) -> bool:
        """Load the job page for its date only when no date was saved for this job yet."""
        return not (self._known_job(url) or {}).get("date_posted")

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""
        in_lists = raw.get("lists") or []
        description = self._fetch_description(url)   # loads the job page, which gives its date
        posted = self._detail_dates.get(url) or (self._known_job(url) or {}).get("date_posted")
        city = next((p for p in in_lists if p != "Remote"), None) or _city_from_link(raw.get("external_id", ""))
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": city or "",
            "remote": "Remote" in in_lists,
            "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"),
            "salary_currency": raw.get("salary_currency"),
            "posting_language": "es",
            "date_posted": posted or relative_date(raw.get("date_raw")),   # card: "added 4 days ago"
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
