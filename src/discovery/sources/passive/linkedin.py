"""linkedin — JobSpy-based fetcher for LinkedIn's guest job search. No login, no browser.

One search per profile keyword and per profile city, with the smallest of LinkedIn's radius choices
(0, 5, 10, 25, 50 miles) that covers the profile's `nearby_km`. JobSpy reads every page (10 jobs
each) until LinkedIn has no more, up to `limits.max_pages_per_source` pages.
Jobs of the last `linkedin.days_back` days (P334). No remote search: the guest search ignores
`f_WT` and the visitor page has no Remote filter (P335); a remote job is found when it is listed
under one of the cities, and remote comes from `work_mode()` on its description.
Each search and each job page waits for LinkedIn as `rate_limits` says (wait_for_site), counted from
the end of the previous search; within a search JobSpy waits 3–7 s between pages on its own.
JobSpy only logs an error (429, block) and returns what it has: the plugin catches the log line,
prints it and stops, and the fetch is neither cached nor marked complete.
"""

import logging
import math
import time
from datetime import date

from discovery.base import BaseSource
from discovery.places import DEFAULT_NEARBY_KM
from discovery.work_mode import work_mode

SOURCE_NAME = "linkedin"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_PAGE_SIZE = 10                      # jobs LinkedIn's guest search answers per page
_RADIUS_MILES = (0, 5, 10, 25, 50)   # the radius choices of LinkedIn's search page
_KM_PER_MILE = 1.609344
_JOBSPY_LOGGER = "JobSpy:LinkedIn"
_SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"   # JobSpy's search


class _Errors(logging.Handler):
    """Keeps the error lines JobSpy logs instead of raising."""

    def __init__(self):
        super().__init__(logging.ERROR)
        self.lines: list[str] = []

    def emit(self, record):
        self.lines.append(record.getMessage())


class LinkedInSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        from jobspy import scrape_jobs

        keywords = profile.get("keywords") or []
        if not keywords:
            print(f"  WARN [{SOURCE_NAME}]: profile has no keywords — nothing searched")
            return []
        cities = [loc for loc in profile.get("locations") or [] if loc.strip().lower() != "remote"]
        if not cities:
            print(f"  WARN [{SOURCE_NAME}]: profile has no city — nothing searched (no remote search, P335)")
            return []

        radius = _radius(profile.get("nearby_km") or DEFAULT_NEARBY_KM)
        hours = (self.config.get("linkedin") or {})["days_back"] * 24

        errors = _Errors()
        logger = logging.getLogger(_JOBSPY_LOGGER)
        logger.addHandler(errors)
        raw_list, seen = [], set()
        try:
            for keyword in keywords:
                for city in cities:
                    self.wait_for_site(_SEARCH_URL)
                    try:
                        df = scrape_jobs(
                            site_name=["linkedin"],
                            search_term=keyword,
                            location=city,
                            distance=radius,
                            hours_old=hours,
                            # JobSpy reads every page until LinkedIn has no more, up to this many jobs
                            results_wanted=self.max_pages * _PAGE_SIZE,
                            verbose=0,
                        )
                    except Exception as e:
                        self._search_ended()
                        print(f"  WARN [{SOURCE_NAME}]: stopped at '{keyword}' in {city} — JobSpy error {e}; "
                              f"{len(raw_list)} jobs kept, fetch not complete")
                        return raw_list
                    self._search_ended()
                    for r in df.to_dict("records"):
                        rec = _sanitize(r)
                        if rec.get("id") in seen:
                            continue
                        seen.add(rec.get("id"))
                        raw_list.append(rec)
                    if errors.lines:
                        print(f"  WARN [{SOURCE_NAME}]: stopped at '{keyword}' in {city} — {errors.lines[0]}; "
                              f"{len(raw_list)} jobs kept, fetch not complete")
                        return raw_list
        finally:
            logger.removeHandler(errors)

        self._save_cache(raw_list)
        self.mark_fetch_complete()
        return raw_list

    def _search_ended(self) -> None:
        """JobSpy's last page request is the site's last request: the next search and the first job
        page wait from now."""
        self._last_request[self._site(_SEARCH_URL)] = time.monotonic()

    def normalize(self, raw: dict) -> dict:
        job_id = str(raw.get("id") or "").removeprefix("li-")
        title = raw.get("title") or ""
        location = raw.get("location") or ""
        url = f"https://www.linkedin.com/jobs/view/{job_id}/" if job_id else ""
        description = self._fetch_description(url)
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
            "date_posted": _iso_day(raw.get("date_posted")),
            "date_found": date.today().isoformat(),
            "tags": [mode] if mode else [],
            "description": description,
            "apply_url": raw.get("job_url_direct") or None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }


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


def _iso_day(value) -> str | None:
    """"2026-10-05" from the ISO text JobSpy's date became."""
    return value[:10] if isinstance(value, str) and len(value) >= 10 else None
