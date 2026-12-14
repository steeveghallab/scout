"""remote_es_list — JSON API scraper. Public /api/jobs endpoint.

Probe 2026-09-08: https://remote.es/api/jobs returns JSON {html, page, hasMore, total}.
HTML contains <article class="job-row" data-href="/{slug}-{id}"> cards.
Card structure: h3 > a (title), .company (company), .chip-green (remote badge), .posted (date, "1 month ago"),
span.salary (pay converted to euros: data-min, data-max, data-currency, data-period).
The card names no place. The job page's first green chip names where applicants must be ("Remote · United
Kingdom", "Remote · Worldwide"): the text after "Remote · " is the location, read by the keep filter; a town only
in other countries than the profile's drops the job (REMOTE_PLACE_IS_RESIDENCE). The page's JSON-LD datePosted
is the date, the card's "x ago" only when the page has none. The job page is loaded on every
run (DATE_FROM_DETAIL), so the place and date are always the page's. The pay is the page's JSON-LD baseSalary
(the employer's own currency), the card's when the page has none: a yearly pay in the salary fields, any other
period as a tag ("GBP 14 per hour").
Search: ?q=<keyword>&page=N, newest first. The search matches the exact capital letters, so each keyword is
searched as written, in lower case and with each word capitalised. A search stops when hasMore=False, at an
empty page, or at the first card older than fetch_since() (the card's "1 month ago" is rounded down: an older
card is an older job); still going at limits.max_pages_per_source: reported (mark_page_limit_reached). A job
its page dates before fetch_since() is dropped (_older_than_asked).
The site has no date filter. The fetch is complete when no search stopped at the page limit.
~12 articles per page. A job found by several searches is kept once.
All jobs on this board are remote (chip-green present on every card).
The card is kept whole in raw_data["card"], the job page's JobPosting in raw_data["job_page"].
The job's own ad sits in the page's .job-body panel; a "Similar jobs" list of other companies'
postings follows it on the same page, so the description is read from .job-body only.
A first page with no job card says which kind of answer it was (empty_answer): an empty html (the site's answer to
no match: html "", total 0) an empty data list; no html, or html with no job list, a page with no job list, its
search not fetched. The site has no "no results" text (neither in the answer nor in its own page) and no check page.
"""

import re
from datetime import date

import requests
from bs4 import BeautifulSoup

from discovery.base import NO_JOB_LIST, BaseSource
from discovery.dates import page_salary, relative_date

SOURCE_NAME = "remote_es_list"
SOURCE_TIER = "experimental"
NEEDS_BROWSER = False
_PLACE_SEP_RE = re.compile(r"\s*·\s*")

_API_URL = "https://remote.es/api/jobs"
_BASE_URL = "https://remote.es"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}
_SLUG_ID_RE = re.compile(r"-(\d+)$")
_JOB_LIST = ('class="job-row',)


def _parse_articles(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    articles = soup.find_all("article", class_="job-row")
    records = []
    for article in articles:
        href = article.get("data-href", "")
        id_match = _SLUG_ID_RE.search(href)
        if not id_match:
            continue
        external_id = id_match.group(1)
        url = _BASE_URL + href

        title_el = article.find("h3")
        title = title_el.get_text(strip=True) if title_el else ""

        company_el = article.find(class_="company")
        company_name = company_el.get_text(strip=True) if company_el else ""

        posted_el = article.find(class_="posted")
        date_text = posted_el.get_text(strip=True) if posted_el else ""

        is_remote = bool(article.find(class_="chip-green"))

        record = {
            "external_id": external_id,
            "title": title,
            "company_name": company_name,
            "url": url,
            "remote": is_remote,
            "date_text": date_text,
            "card": str(article),
        }
        salary_el = article.select_one("span.salary")
        if salary_el:
            record["salary"] = {"min": _number(salary_el.get("data-min")), "max": _number(salary_el.get("data-max")),
                                "currency": salary_el.get("data-currency") or None,
                                "unit": salary_el.get("data-period") or None}
        records.append(record)
    return records


def _number(text: str | None) -> int | float | None:
    try:
        value = float(text or "")
    except ValueError:
        return None
    return int(value) if value.is_integer() else value


def _spellings(keyword: str) -> list[str]:
    return list(dict.fromkeys([keyword, keyword.lower(), keyword.title()]))


def _page_place(html: str) -> str | None:
    """Where the job page's first green chip says applicants must be: "Remote · United Kingdom" →
    "United Kingdom"; None when the chip names no place."""
    chip = BeautifulSoup(html, "lxml").select_one("span.chip.chip-green")
    parts = _PLACE_SEP_RE.split(chip.get_text(strip=True), maxsplit=1) if chip else []
    return (parts[1] or None) if len(parts) == 2 else None


class RemoteEsListSource(BaseSource):
    DATE_FROM_DETAIL = True
    REMOTE_PLACE_IS_RESIDENCE = True   # the page's chip "Remote · Manchester" says where applicants must be
    KEEPS_JOB_PAGE = True

    _since = date.min   # set by fetch() to fetch_since()'s date; date.min lets a direct _older_than_asked call
                        # (no fetch()) through

    def __init__(self, config: dict):
        super().__init__(config)
        self._places: dict[str, str | None] = {}  # url → place read from its job page
        self._salaries: dict[str, dict] = {}  # url → pay read from its job page

    def _load_job_page(self, url: str):
        resp = super()._load_job_page(url)
        if resp is not None:
            self._places[url] = _page_place(resp.text)
            self._salaries[url] = page_salary(resp.text)
        return resp

    def fetch(self, profile: dict) -> list[dict]:
        # Set before the cache check: _older_than_asked drops a job its page dates before it, cached or not.
        self._since = self.fetch_since()
        cached = self._load_cache()
        if cached is not None:
            return cached

        since = self._since.isoformat()
        searches = [s for keyword in profile.get("keywords", []) for s in _spellings(keyword)]
        records = []
        seen_ids: set[str] = set()
        # One spelling of a keyword is one search (run_search): a failed request is printed and the search listed
        # as not fetched, the jobs of its pages read kept; the next search still runs, and nothing is cached.
        for keyword in searches:
            read: list[dict] = []
            found = self.run_search(f"'{keyword}'", lambda: self._search(keyword, since, seen_ids, records, read),
                                    jobs_of=lambda f: f, read=read)
            records += found or []
            if self.enough_jobs(records):
                break

        self._save_cache(records)   # not saved when a search was not fetched
        if not self.page_limit_reached:
            self.mark_fetch_complete()   # not when a search was not fetched (search_not_fetched)
        return records

    def _older_than_asked(self, normalized: dict) -> bool:
        """R7: the card's "5 months ago" is rounded down, so a job its job page dates before fetch_since()'s date
        is dropped after its page is read."""
        posted = normalized.get("date_posted")
        return bool(posted) and date.fromisoformat(posted) < self._since

    def _search(self, keyword: str, since: str, seen_ids: set[str], records: list[dict],
                found: list[dict]) -> list[dict]:
        """The new jobs of one search, read page by page into `found`, until the site says it has no more, an
        empty page, the first card older than `since` or enough jobs with those of `records`; still going at the
        page limit: reported. An error answer, a timeout or an answer that is not JSON raises."""
        for page in range(1, self.max_pages + 1):
            with self.site_request(_API_URL):
                resp = requests.get(_API_URL, params={"q": keyword, "page": page}, headers=_HEADERS,
                                    timeout=self.timeout_scraper)
            resp.raise_for_status()
            data = resp.json()

            html = data.get("html") if isinstance(data, dict) else None
            cards = _parse_articles(html) if isinstance(html, str) else []
            if not cards:
                # A first page with no job: its answer's kind is said; one with no job list is not fetched.
                what = f"'{keyword}'"
                if page == 1 and isinstance(html, str) and html:
                    kind = self.empty_answer(what, html, job_list=_JOB_LIST)
                elif page == 1:   # no html: an empty one is the site's answer to no match
                    kind = self.empty_answer(what, {"cards": [] if html == "" else None}, data_list=("cards",))
                else:
                    kind = None
                if kind == NO_JOB_LIST:
                    raise ValueError(NO_JOB_LIST)
                break
            older = False
            for record in cards:
                posted = relative_date(record["date_text"])
                if posted and posted < since:
                    older = True    # newest first: every card after this one is older too
                    break
                if record["external_id"] not in seen_ids:
                    seen_ids.add(record["external_id"])
                    found.append(record)

            if older or not data.get("hasMore", False) or self.enough_jobs(records + found):
                break
        else:
            if not self.page_limit_reached:
                self.mark_page_limit_reached()
        return found

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""
        description = self._fetch_description(url, ".job-body")
        # Read after the job page: none while the keep filter decides from the list (no job page then).
        read = not self._defer_details and url in self._places
        place = self._places[url] if read else None
        page_pay = self._salaries[url] if read else {}
        detail = {"place": place, **({"salary": page_pay} if page_pay else {})}
        salary_min, salary_max, salary_currency, salary_tag = self._salary_by_period(page_pay or raw.get("salary") or {})
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": place,
            "remote": raw.get("remote", True),
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(title),
            "date_posted": self._detail_dates.get(url) or relative_date(raw.get("date_text", "")),
            "date_found": date.today().isoformat(),
            "tags": [salary_tag] if salary_tag else [],
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": self._with_job_page({**raw, "detail": detail} if read else raw, url),
        }
