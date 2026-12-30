"""Daily Remote — Remote jobs board.

One search per profile keyword, sent as the site's search box sends it (`listing.js` on
dailyremote.com, checked 2026-10-17), sorted newest first: `?search=<keyword>&sort_by=time&page=<n>`
(`sort_by=time` is the "Latest jobs" option of the page's own sort filter — the default, "relevance",
does not come back newest first; checked 2026-10-29). Asked for a page past the last one, the site
redirects to page 1. The list is read page by page and stops at the first ad older than
`fetch_since()` (first run: one month back); every ad after it, sorted newest first, is older too.
Server-rendered HTML. Job cards are <article class="lst-card">; the card's byline holds the job type
("Full Time") and when it was posted (`data-posted` of `lst-card__posted`, no text), no company.
All jobs are remote: the site's own hybrid filter (`work_arrangement=hybrid`) lists 0 jobs in all
(checked 2026-10-17).

The detail page has no usable description: that block is paywalled and shows placeholder Latin
text (checked 2026-09-25), and there is no JobPosting JSON. What it does show is the skill tags
(`div.dj-tags a.dj-tag`), the company size and industry (`.dj-company-card__tag`) and sometimes
the company name (`.dj-company-card__name`, "[Hidden Company]" when hidden). Those go into `tags` /
`company_name`, the company empty when hidden or when the page is not loaded, and the
parsed values are kept in `raw_data["detail"]` so later runs reuse them instead of loading the
page again. `description` is the few-sentence summary the job card shows (`p.lst-card__summary`),
when it has one. The card (article.lst-card) is kept whole in raw_data["card"].

One search is one keyword, over all of its pages. A 403, 404, 429 or other error (run_search) is
printed and lists that keyword not fetched; the jobs of its pages read so far are kept, the next
keyword still runs, and the fetch is neither complete nor cached.
A first page with no job card says which kind of answer it was (`empty_answer`): the site's own "no results" box
(`lst-empty`), a page with no job list, or the site's check page ("Just a moment...", sent with a 403); the last
two list that keyword not fetched.
"""

import re
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import NO_JOB_LIST, REFUSAL_PAGE, BaseSource
from discovery.dates import relative_date

SOURCE_NAME = "dailyremote"
NEEDS_BROWSER = False

_BASE_URL = "https://dailyremote.com"
_SEARCH_URL = "https://dailyremote.com/remote-jobs"
_SORT_BY_TIME = "time"   # listing.js: data-sort="time" ("Latest jobs") → query param sort_by=time
_CHECK_PAGE = ("<title>Just a moment...</title>",)
_NO_RESULTS = ('class="lst-empty"',)
_JOB_LIST = ('class="lst-card',)
# A pay as the card writes it, with or without a currency sign: "$15 - $18 per hour", "50000 - 55000 per month"
_AMOUNT = r"[^\d\s]{0,4}\d[\d.]*[kKmM]?"
_PAY = re.compile(rf"{_AMOUNT}(?:\s*[-–]\s*{_AMOUNT})? per (hour|day|week|month|year)", re.I)
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}


class DailyremoteSource(BaseSource):

    def __init__(self, config: dict):
        super().__init__(config)
        self._detail_cache: dict[str, dict] = {}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = profile.get("keywords") or []
        if not keywords:
            return self.not_run("keywords missing: the profile has no keywords")

        since = self.fetch_since().isoformat()
        records, seen = [], set()

        def search(keyword: str, read: list) -> list:
            for page in range(1, self.max_pages + 1):
                with self.site_request(_SEARCH_URL):
                    resp = requests.get(
                        _SEARCH_URL, params={"search": keyword, "sort_by": _SORT_BY_TIME, "page": page},
                        headers=_HEADERS, timeout=self.timeout_scraper, allow_redirects=False,
                    )
                if resp.status_code in (403, 404, 429):
                    kind = self.empty_answer(f"'{keyword}'", resp.text, refusal=_CHECK_PAGE)
                    raise RuntimeError(f"HTTP {resp.status_code} on page {page}" + (f", {kind}" if kind else ""))
                if 300 <= resp.status_code < 400:   # past the last page: the site sends back to page 1
                    break
                resp.raise_for_status()

                soup = BeautifulSoup(resp.text, "lxml")
                cards = soup.find_all("article", class_="lst-card")
                if not cards:
                    kind = page == 1 and self.empty_answer(f"'{keyword}'", resp.text, refusal=_CHECK_PAGE,
                                                           no_results=_NO_RESULTS, job_list=_JOB_LIST)
                    if kind in (REFUSAL_PAGE, NO_JOB_LIST):   # not the site's own "no results": not fetched
                        raise RuntimeError(kind)
                    break

                older = False
                for card in cards:
                    title_h2 = card.find("h2", class_="lst-card__title")
                    if not title_h2:
                        continue
                    title_a = title_h2.find("a", href=True)
                    if not title_a:
                        continue
                    title = title_a.get_text(strip=True)
                    href = title_a.get("href", "")
                    url_full = _BASE_URL + href if href.startswith("/") else href

                    external_id = card.get("data-id", href.split("-")[-1])

                    # Byline: job type and when it was posted ("40 mins ago"), in the `data-posted` of
                    # `lst-card__posted`, else in a span's text; the company is the job page's
                    date_text = ""
                    byline = card.find("div", class_="lst-card__byline")
                    if byline:
                        date_text = next((t for s in byline.find_all("span")
                                          for t in (s.get("data-posted", "").strip() or s.get_text(strip=True),)
                                          if relative_date(t)), "")

                    # Sorted newest first (sort_by=time): the first ad older than `since` ends the search.
                    posted = relative_date(date_text)
                    if posted and posted < since:
                        older = True
                        break

                    # Location: lst-pill spans in lst-card__meta
                    meta_div = card.find("div", class_="lst-card__meta")
                    location = ""
                    if meta_div:
                        pills = meta_div.find_all("span", class_="lst-pill")
                        parts = [p.get_text(strip=True) for p in pills if p.get_text(strip=True)]
                        location = ", ".join(parts) if parts else "Remote"

                    summary_p = card.find("p", class_="lst-card__summary")
                    summary = " ".join(summary_p.get_text(" ", strip=True).split()) if summary_p else ""

                    if str(external_id) in seen:   # already found by an earlier keyword
                        continue
                    seen.add(str(external_id))
                    record = {
                        "external_id": str(external_id),
                        "title": title,
                        "url": url_full,
                        "location": location or "Remote",
                        "date_text": date_text,
                        "summary": summary,
                        "card": str(card),
                    }
                    read.append(record)
                    records.append(record)

                if older or self.enough_jobs(records):
                    break
            else:   # the page limit came before the site's last page: the search may have more
                if not self.page_limit_reached:
                    self.mark_page_limit_reached()
            return read

        for keyword in keywords:
            read: list = []
            self.run_search(f"'{keyword}'", lambda k=keyword, r=read: search(k, r), jobs_of=lambda f: f, read=read)
            if self.enough_jobs(records):
                break

        if not self.page_limit_reached:
            self.mark_fetch_complete()   # not when a search stopped at the page limit (may have more, older, jobs)
        self._save_cache(records)
        return records

    @staticmethod
    def _parse_detail(html: str) -> dict:
        """Skills, company facts and company name from a detail page (empty pieces left out)."""
        soup = BeautifulSoup(html, "lxml")
        skills = [a.get_text(strip=True) for a in soup.select("div.dj-tags a.dj-tag")]
        facts = [" ".join(s.get_text(" ", strip=True).split())
                 for s in soup.select(".dj-company-card__tag")]
        name_el = soup.select_one(".dj-company-card__name")
        name = name_el.get_text(strip=True) if name_el else ""
        detail: dict = {}
        if skills:
            detail["skills"] = skills
        if facts:
            detail["facts"] = [f for f in facts if f]
        if name and "hidden" not in name.lower():
            detail["company"] = name
        return detail

    def _detail(self, url: str) -> dict:
        """Detail-page data for a job: reused from an earlier run when saved, else loaded once through the
        shared `_load_job_page`. Nothing is loaded while run() is only deciding keep/drop."""
        if not url or self._defer_details:
            return {}
        known = (self._known_job(url) or {}).get("detail")
        if known is not None:
            self._count_detail(url, reused=True)
            return known
        if url in self._detail_cache:
            return self._detail_cache[url]
        try:
            resp = self._load_job_page(url)   # shared: site wait, 429 retry, a gone page drops its job
            detail = self._parse_detail(resp.text) if resp is not None else {}
        except Exception as exc:
            if url not in self._gone:   # a gone page is printed once, by _load_job_page
                print(f"  WARN [dailyremote] detail page failed for {url}: {exc}")
            detail = {}
        self._detail_cache[url] = detail
        return detail

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""

        # `location` is a comma-joined blob, e.g.
        # "United States, $60000 - $78000 per year, 0-2 yrs exp" — split it back out.
        parts = [p.strip() for p in (raw.get("location") or "").split(",") if p.strip()]
        location_parts, salary_text, exp_tag = [], "", None
        for p in parts:
            if "$" in p or "€" in p or "£" in p or _PAY.fullmatch(p):
                salary_text = p
            elif "yrs exp" in p.lower() or "yr exp" in p.lower():
                exp_tag = p
            else:
                location_parts.append(p)
        location = ", ".join(location_parts) or "Remote"
        low, high, currency = self._parse_salary_range(salary_text)
        period = _PAY.fullmatch(salary_text)
        salary_min, salary_max, salary_currency, salary_tag = self._salary_by_period(
            {"min": low, "max": high, "currency": currency, "unit": period[1] if period else None})
        if salary_text and not currency:   # no currency sign: none is guessed, the pay is kept as the site writes it
            salary_min, salary_max, salary_tag = None, None, salary_text

        detail = self._detail(url)
        tags = [t for t in (salary_tag, exp_tag) if t] + detail.get("skills", []) + detail.get("facts", [])

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": detail.get("company", ""),
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": True,  # Daily Remote is a remote-only board
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": relative_date(raw.get("date_text")),   # "40 mins ago", "3 days ago"
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": raw.get("summary") or None,  # the card's summary: the ad is paywalled, see the module docstring
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": {**raw, "detail": detail} if detail else raw,
        }
