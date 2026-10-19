"""Jobfluent — Spanish startup job board, Spain only. It has only 3 cities, Barcelona, Madrid and
Valencia (`/jobs-<city>`), and Remote (`/jobs-remote`): the lists of its home page and Site Directory.
It has no list per town: any other place, in Spain or not, shows the Barcelona list, and the page
heading ("Startup jobs in <place>") names the list shown; such a place is skipped with a printed line,
and when it is in a country of `countries` (config/sources.yaml) its list is also listed as not fetched
(the run ends PARTIAL); a place outside those countries is outside what the site covers.
A remote job belongs to a city ("in Madrid or Remote"); a job link ends with that city
(`/jobs/product-owner-ux-madrid-2694a2`). A job of a city list that can be done remotely is also in
the Remote list. The job page's "Workplace" says Remote (microdata TELECOMMUTE in its jobLocation) or
Onsite, never hybrid: it is the site's remote flag, and the ad's words decide (`work_mode`). Kept in
`raw_data["detail"]` and reused; a job with no page data falls back to the lists it is in. The location
is the job's office city, not a limit on where the person lives: no country is added.

Server-rendered lists, `?page=N`, 25 jobs a page, newest first; past the last page a page comes back
empty. Job title links are <h3 class="offer-title"><a> with text "Title at Company".
Every card shows "added N days ago", one day later than the real date; every job page carries its own
date as `<meta itemprop="datePosted" content="YYYY-MM-DD">` in the ad's summary box. A job with no
date saved yet has its page loaded for it once (`_needs_page_for_date`); a saved date is reused. The
card's count is the date only when neither the page nor a saved date gives one.
The site has no "published since" filter: a list is read newest first and stops at the first card whose
date is older than fetch_since(); the card's count is one day too late, so an older card is an older job.
Cards are dated only up to `dated_cards_days` (config/sources.yaml) back, and every undated card comes
after the dated ones: once a dated card was seen, an undated card stops the list when fetch_since() is
within those days (it is an older job); further back, it can be newer, and the list goes on.
posting_language = "es".
"""

import re
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource
from discovery.dates import relative_date
from discovery.places import city_countries, city_name
from discovery.work_mode import _fold, wants_remote, work_mode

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


def _page_place(html: str) -> dict:
    """The job page's work place: {"remote": its Workplace is Remote, "city": its addressLocality}; empty
    when the page has no jobLocation."""
    place = BeautifulSoup(html, "lxml").find(attrs={"itemprop": "jobLocation"})
    if not place:
        return {}
    city = place.find(attrs={"itemprop": "addressLocality"})
    return {"remote": bool(place.find("meta", attrs={"itemprop": "value", "content": "TELECOMMUTE"})),
            "city": city.get_text(strip=True) if city else None}


class JobfluentSource(BaseSource):

    def __init__(self, config: dict):
        super().__init__(config)
        self._places: dict[str, dict] = {}   # url → _page_place() of the job page loaded this run

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        since = self.fetch_since().isoformat()
        covered = ((((self.config.get("sources") or {}).get(SOURCE_NAME) or {}).get("countries") or {}).get("value")) or []
        self._covered_cities = {city for city, cc in city_countries(profile) if cc in covered}
        records: list[dict] = []
        by_id: dict[str, dict] = {}   # a job found in several lists is kept once, with every list named
        # One list is one search (run_search): a failed request is printed and the list is listed as not
        # fetched, the jobs of its pages read kept; the next list still runs, and nothing is cached.
        for place in _list_places(profile):
            read: list[dict] = []
            found = self.run_search(f"the {place} list", lambda: self._read_list(place, by_id, since, read),
                                    jobs_of=lambda f: [r for r in f if r["external_id"] not in by_id], read=read)
            for r in found or []:
                if r["external_id"] in by_id:
                    by_id[r["external_id"]]["lists"].append(place)
                else:
                    by_id[r["external_id"]] = r
                    records.append(r)
            if self.enough_jobs(records):
                break
        self._save_cache(records)   # not saved when a list was not fetched
        if not self.page_limit_reached:
            self.mark_fetch_complete()   # not when a list was not fetched (search_not_fetched)
        return records

    def _read_list(self, place: str, by_id: dict[str, dict], since: str, found: list[dict]) -> list[dict]:
        """The jobs of one list, read page by page into `found`, each with `lists` = [place]. Stops at an
        empty page, at the first card older than `since`, at an undated card after a dated one when `since` is
        within the days cards are dated, or once enough jobs are found with those of `by_id`.
        A failed request raises."""
        ids: set[str] = set()
        dated_days = self.config["sources"][SOURCE_NAME]["dated_cards_days"]["value"]
        undated_is_older = since >= relative_date(f"added {dated_days} days ago")   # the oldest dated card's day
        dated_seen = False
        for page in range(1, self.max_pages + 1):
            url = _list_url(place)
            with self.site_request(url):
                resp = requests.get(url, params={"page": page}, headers=_HEADERS, timeout=self.timeout_scraper)
            resp.raise_for_status()
            if page == 1:
                shown = _shown_place(resp.text)
                if shown and _fold(shown) != _fold(place):
                    print(f"  [jobfluent] no list for {place}: the site shows the {shown} list; "
                          f"{place} skipped")
                    if place in self._covered_cities:
                        self.search_not_fetched(f"the {place} list", "no Jobfluent list")
                    break
            cards = [r for r in _parse_page(resp.text) if r["external_id"] not in ids]
            if not cards:
                break
            new, older = {}, False
            for r in cards:
                posted = relative_date(r["date_raw"])
                if (posted and posted < since) or (not posted and dated_seen and undated_is_older):
                    older = True    # newest first: every card after this one is older too
                    break
                dated_seen = dated_seen or bool(posted)
                r["lists"] = [place]
                new[r["external_id"]] = r
            found += new.values()
            ids.update(new)
            if older or self.enough_jobs([*by_id.values(), *(r for r in found if r["external_id"] not in by_id)]):
                break
        else:
            self.mark_page_limit_reached()
        return found

    def _needs_page_for_date(self, url: str) -> bool:
        """Load the job page for its date only when no date was saved for this job yet."""
        return not (self._known_job(url) or {}).get("date_posted")

    def _load_job_page(self, url: str):
        """The job page, its work place kept for normalize."""
        resp = super()._load_job_page(url)
        if resp is not None:
            self._places[url] = _page_place(resp.text)
        return resp

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""
        in_lists = raw.get("lists") or []
        description = self._fetch_description(url)   # loads the job page, which gives its date and work place
        posted = self._detail_dates.get(url) or (self._known_job(url) or {}).get("date_posted")
        detail = self._places.get(url) or (self._known_job(url) or {}).get("detail") or {}
        city = (detail.get("city") or next((p for p in in_lists if p != "Remote"), None)
                or _city_from_link(raw.get("external_id", "")))
        mode = work_mode(title, description or "", detail["remote"] if detail else "Remote" in in_lists)
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": f"{city} (hybrid)" if city and mode == "hybrid" else city or "",
            "remote": mode == "remote",
            "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"),
            "salary_currency": raw.get("salary_currency"),
            "posting_language": "es",
            "date_posted": posted or relative_date(raw.get("date_raw")),   # card: "added 4 days ago"
            "date_found": date.today().isoformat(),
            "tags": ["hybrid"] if mode == "hybrid" else [],
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": {**raw, "detail": detail} if detail else raw,
        }
