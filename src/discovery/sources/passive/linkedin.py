"""linkedin — JobSpy-based fetcher for LinkedIn's guest job search. No login, no browser.

One search per profile keyword and per profile city, with the smallest of LinkedIn's radius choices
(0, 5, 10, 25, 50 miles) that covers the profile's `nearby_km`. When the profile's locations include
`Remote`, one more search per keyword: "<keyword> remote" in the profile's country (the last part of
its first city), then in each of the profile's `remote_countries` (places.py), because the guest search
ignores `f_WT`, `sortBy`, quotes and AND, and the visitor page has no Remote filter. Every city search
runs first, then the remote searches, country by country. The job pages of a remote search are loaded
in `fetch()` and saved in `raw_data["detail"]`: the keep filter needs the ad to see that a job listed
in another city is remote.
The guest search matches loosely (200 jobs a day in Spain for one keyword, remote ones spread over
every page), so a city search reads `linkedin.search_pages` pages (10 jobs each) only and a remote
search, whose job pages are all loaded, `linkedin.remote_search_pages`, or fewer when LinkedIn has no more. A search that returns all its pages' jobs
marks the page limit reached. Jobs of the last `linkedin.days_back` days (P334).
Remote comes from `work_mode()` on the description, read from LinkedIn's light job address
(`jobs-guest/jobs/api/jobPosting/<id>`, 1/5 the size of `/jobs/view/<id>/`, the job's saved url).
Each search, each of JobSpy's search pages and each job page waits for LinkedIn as its `wait_seconds` says
(site_request): JobSpy's own wait between search pages (its `time.sleep`) is the plugin's wait_for_site.
Each search (one `scrape_jobs` call and, for the remote search, its job pages) runs under
`limits.stop_search_after_seconds` (run_search): a search over it stops at its next search or job page,
its jobs are dropped and the next search runs. The jobs of each search that ends are kept by run_search
(jobs_of), so a fetch killed or crashed keeps them.
JobSpy only logs an error (429, block) and returns what it has: the plugin catches the log line,
prints it and stops (LinkedIn blocks after a few requests); the search that got it is listed not fetched
with the error, each search after it as not run, and the fetch is neither cached nor marked complete.
"""

import logging
import math
from datetime import date

from discovery.base import BaseSource
from discovery.dates import date_value
from discovery.places import DEFAULT_NEARBY_KM, remote_countries
from discovery.work_mode import wants_remote, work_mode

SOURCE_NAME = "linkedin"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_PAGE_SIZE = 10                      # jobs LinkedIn's guest search answers per page
_RADIUS_MILES = (0, 5, 10, 25, 50)   # the radius choices of LinkedIn's search page
_KM_PER_MILE = 1.609344
_JOBSPY_LOGGER = "JobSpy:LinkedIn"
_SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"   # JobSpy's search
_JOB_PAGE = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{}"   # the job's description only
_DESCRIPTION = "div.show-more-less-html__markup"


class _Errors(logging.Handler):
    """Keeps the error lines JobSpy logs instead of raising."""

    def __init__(self):
        super().__init__(logging.ERROR)
        self.lines: list[str] = []

    def emit(self, record):
        self.lines.append(record.getMessage())


class _SiteWait:
    """Stands in for the `time` module of JobSpy's LinkedIn scraper, whose only use is the wait between
    search pages, made once the last page is read: that page's request ended, and the wait is the source's
    wait_for_site, so a search over its time limit stops there."""

    def __init__(self, source: "LinkedInSource"):
        self.source = source

    def sleep(self, seconds: float) -> None:
        self.source.request_ended(_SEARCH_URL)
        self.source.wait_for_site(_SEARCH_URL)


class LinkedInSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        import jobspy.linkedin as jobspy_linkedin
        from jobspy import scrape_jobs

        keywords = profile.get("keywords") or []
        if not keywords:
            print(f"  WARN [{SOURCE_NAME}]: profile has no keywords — nothing searched")
            return []
        cities = [loc for loc in profile.get("locations") or [] if loc.strip().lower() != "remote"]
        if not cities:
            print(f"  WARN [{SOURCE_NAME}]: profile has no city — nothing searched")
            return []

        radius = _radius(profile.get("nearby_km") or DEFAULT_NEARBY_KM)
        country = cities[0].rsplit(",", 1)[-1].strip()
        settings = self.config.get("linkedin") or {}
        city_pages, remote_pages = settings["search_pages"], settings["remote_search_pages"]
        # (search term, place, radius); no radius: a remote search in a country
        searches = [(keyword, city, radius) for city in cities for keyword in keywords]
        if wants_remote(profile):
            searches += [(f"{keyword} remote", place, None)
                         for place in [country, *remote_countries(profile, self.config)] for keyword in keywords]
        hours = settings["days_back"] * 24

        def search(keyword, place, distance):
            """One search: (its new jobs, the error that stops the fetch, else None)."""
            pages = remote_pages if distance is None else city_pages
            try:
                # JobSpy's last page request is the site's last request: the next search and the first job
                # page wait from its end.
                with self.site_request(_SEARCH_URL):
                    df = scrape_jobs(
                        site_name=["linkedin"],
                        search_term=keyword,
                        location=place,
                        distance=distance,
                        hours_old=hours,
                        # JobSpy reads every page until LinkedIn has no more, up to this many jobs
                        results_wanted=pages * _PAGE_SIZE,
                        verbose=0,
                    )
            except Exception as e:
                print(f"  WARN [{SOURCE_NAME}]: stopped at '{keyword}' in {place} — JobSpy error {e}; "
                      f"{len(raw_list)} jobs kept, fetch not complete")
                return [], f"JobSpy error {e}"
            if len(df) >= pages * _PAGE_SIZE and not self.page_limit_reached:
                self.mark_page_limit_reached()   # JobSpy stopped at results_wanted: more jobs may exist
            new = {}
            for r in df.to_dict("records"):
                rec = _sanitize(r)
                if rec.get("id") not in seen:
                    new.setdefault(rec.get("id"), rec)
            if errors.lines:
                print(f"  WARN [{SOURCE_NAME}]: stopped at '{keyword}' in {place} — {errors.lines[0]}; "
                      f"{len(raw_list) + len(new)} jobs kept, fetch not complete")
                return list(new.values()), errors.lines[0]
            if distance is None:   # a remote search: its jobs can be listed anywhere in the country
                for rec in new.values():
                    rec["detail"] = {"description": self._fetch_description(_job_url(rec), _DESCRIPTION)}
            return list(new.values()), None

        errors = _Errors()
        logger = logging.getLogger(_JOBSPY_LOGGER)
        logger.addHandler(errors)
        jobspy_time, jobspy_linkedin.time = jobspy_linkedin.time, _SiteWait(self)
        raw_list, seen = [], set()
        try:
            for i, (keyword, place, distance) in enumerate(searches):
                what = f"'{keyword}' in {place}"
                found = self.run_search(what, lambda: search(keyword, place, distance), jobs_of=lambda f: f[0])
                if found is None:   # stopped at its time limit or by an error: its jobs are dropped
                    continue
                new, error = found
                raw_list += new
                seen.update(rec.get("id") for rec in new)
                if error:
                    self.search_not_fetched(what, f"error: {error}")
                    for k, p, _ in searches[i + 1:]:
                        self.search_not_fetched(f"'{k}' in {p}",
                                                f"not run: LinkedIn stopped after the error at {what}")
                    return raw_list
        finally:
            jobspy_linkedin.time = jobspy_time
            logger.removeHandler(errors)

        self._save_cache(raw_list)
        self.mark_fetch_complete()
        return raw_list

    def _detail_page_url(self, url: str) -> str:
        """The light job address of a /jobs/view/<id>/ url."""
        return _JOB_PAGE.format(url.rstrip("/").rsplit("/", 1)[-1])

    def normalize(self, raw: dict) -> dict:
        job_id = str(raw.get("id") or "").removeprefix("li-")
        title = raw.get("title") or ""
        location = raw.get("location") or ""
        url = _job_url(raw)
        description = (raw.get("detail") or {}).get("description") or self._fetch_description(url, _DESCRIPTION)
        mode = work_mode(title, description or "")
        if mode == "hybrid" and location:
            location += " (hybrid)"

        return {
            "source": SOURCE_NAME,
            "external_id": job_id,
            "title": title,
            "company_name": raw.get("company") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": mode == "remote",
            "salary_min": raw.get("min_amount"),
            "salary_max": raw.get("max_amount"),
            "salary_currency": raw.get("currency") or None,
            "posting_language": self._detect_language(title),
            "date_posted": date_value(raw.get("date_posted")),
            "date_found": date.today().isoformat(),
            "tags": [mode] if mode else [],
            "description": description,
            "apply_url": raw.get("job_url_direct") or None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }


def _job_url(raw: dict) -> str:
    job_id = str(raw.get("id") or "").removeprefix("li-")
    return f"https://www.linkedin.com/jobs/view/{job_id}/" if job_id else ""


def _radius(nearby_km: float) -> int:
    """The smallest of LinkedIn's radius choices that covers nearby_km, else the largest."""
    miles = nearby_km / _KM_PER_MILE
    return next((r for r in _RADIUS_MILES if r >= miles), _RADIUS_MILES[-1])


def _sanitize(record: dict) -> dict:
    """Replace pandas NaN with None, and a date with its ISO text, in a DataFrame record dict."""
    out = {}
    for k, v in record.items():
        if isinstance(v, float) and math.isnan(v):
            v = None
        elif hasattr(v, "isoformat"):
            v = v.isoformat()
        out[k] = v
    return out
