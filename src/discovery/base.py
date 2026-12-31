import json
import re
import sys
import time
from abc import ABC, abstractmethod
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

import requests
from urllib3.exceptions import NewConnectionError

from discovery.dates import page_description, page_job_data, page_posted_date
from discovery.language import ad_language, asked_languages, detect_language, profile_languages, spoken_languages
from discovery.offers import dedup_hash, norm, records_of
from discovery.places import (city_name, outside_country, profile_cities, remote_countries, remote_only,
                              remote_open_to, within_reach)
from discovery.work_mode import names_place, wants_remote


# The config/settings.yaml settings the plugins, run_jobs.py and run_companies.py read, as "section.key"; all
# numbers but identify_as.
BASE_SETTINGS = ("identify_as", "waits.api_seconds", "waits.website_seconds", "waits.browser_render_seconds",
                 "waits.browser_consent_seconds", "waits.browser_settle_seconds", "waits.apify_run_seconds",
                 "waits.pause_between_requests_seconds", "waits.after_429_seconds", "waits.check_sources_seconds",
                 "waits.stopped_source_seconds", "waits.save_retry_seconds",
                 "limits.stop_search_after_seconds", "limits.max_pages_per_source", "limits.sources_at_once",
                 "limits.detail_429s_in_a_row", "limits.language_min_words", "first_run.days_back",
                 "reuse_saved.job_results_hours", "reuse_saved.company_lists_days")


def check_settings(config: dict) -> None:
    """Raises a ValueError naming the first of BASE_SETTINGS missing from the config, or not a number (YAML
    reads `1e-07` as text): run_jobs.py, run_companies.py and check_source_facts.py call it before any
    source is asked, so the run stops."""
    for name in BASE_SETTINGS:
        *sections, key = name.split(".")
        where = config
        for section in sections:
            where = where.get(section) or {}
        if key not in where:
            raise ValueError(f"config/settings.yaml has no {name}")
        value = where[key]
        if name != "identify_as" and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise ValueError(f"config/settings.yaml: {name} is not a number: {value!r}")


def profile_slug(name: str) -> str:
    """A profile name made safe for a file name."""
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(name)).strip("_") or "profile"


# Reasons run() counts a raw record as dropped (BaseSource.dropped).
OUTSIDE_PLACES = "outside the profile's places or remote rules"
OLDER_THAN_ASKED = "older than the date asked"
OTHER_LANGUAGE = "in a language the profile does not search"
OTHER_LANGUAGE_ASKED = "asks for another language"

# Kinds of a site's answer that holds no job (BaseSource.empty_answer), in the order they are checked.
REFUSAL_PAGE = "check or refusal page"
SITE_NO_RESULTS = 'the site\'s own "no results"'
NO_JOB_LIST = "page with no job list"
EMPTY_DATA_LIST = "empty data list"


class SearchTimedOut(BaseException):
    """Raised by wait_for_site() once the search run by run_search() is over its time limit. Not an
    Exception, so a plugin's own `except Exception` does not swallow it."""


class BaseSource(ABC):
    SOURCE_NAME: str = ""
    NEEDS_BROWSER: bool = False
    # True when a remote job's place is where the person must live ("Remote · Manchester", checked on the site):
    # the keep filter then drops a remote job whose place is only in other countries than the profile's.
    REMOTE_PLACE_IS_RESIDENCE: bool = False
    # True for a source whose publication date is only on the job page: the page is loaded on every
    # run (no reuse of the saved description), so the latest date is always read.
    DATE_FROM_DETAIL: bool = False
    # The source's own name(s) for the publication date in its job page's data, tried after datePosted.
    DETAIL_DATE_FIELDS: tuple[str, ...] = ()
    # True when the job page's JSON-LD holds the full ad and its visible text is cut or cluttered:
    # the JSON-LD description is taken first.
    DESCRIPTION_FROM_JSONLD: bool = False
    # True for a source that keeps its job page's own data in raw_data["job_page"] (_with_job_page): a job saved
    # without it has its page loaded once.
    KEEPS_JOB_PAGE: bool = False

    def __init__(self, config: dict):
        check_settings(config)
        self.config = config
        self.cache_dir = Path(config["cache_dir"])  # set by run_jobs.py
        self.identify_as = config["identify_as"]    # the name Scout gives itself to every site (User-Agent)
        self.timeout_api = config["waits"]["api_seconds"]
        self.timeout_scraper = config["waits"]["website_seconds"]
        self.timeout_browser = config["waits"]["browser_render_seconds"]
        # Safety ceiling, not a target: paginating sources stop earlier on an empty page.
        # It exists because some sites ignore the page number and keep serving page 1.
        self.max_pages = config["limits"]["max_pages_per_source"]
        # How far back fetch_since() reaches when the profile has no complete run of the source yet.
        self.first_run_days = config["first_run"]["days_back"]
        self._description_cache: dict[str, str | None] = {}
        self._detail_dates: dict[str, str] = {}   # url → publication date read from the job page
        self._job_pages: dict[str, dict | str | None] = {}   # url → page_job_data() of its job page loaded this run
        self._republished: set[str] = set()       # urls whose page says the ad was published again
        self._gone: set[str] = set()              # urls whose job page answers 404 or 410: the job is dropped
        self._known_jobs: dict[str, dict] | None = None  # loaded on first use
        self._defer_details = False  # True while run() decides keep/drop: no detail pages yet
        self._detail_loaded = 0   # job pages opened this run
        self._throttled_in_a_row = 0
        self._details_paused = False
        self._last_request: dict[str, float] = {}  # site → time.monotonic() this source's last request to it ended
        self._detail_reused = 0   # job pages reused from an earlier run
        self._detail_counted: set[str] = set()   # urls already in one of the two counts
        self._cache_announced = False  # the "served from cache" line is printed once per source
        # Set by run_jobs.py before run(): the day of this profile's last complete fetch of this source
        # (a `date`, or None). A source that supports it fetches from that day on, that day included.
        self.since_date = None
        # Set by run_jobs.py: the profile this run is for. It goes into the cache file name, so two
        # profiles never read each other's cached results. None = old name (scripts without a profile).
        self.profile_name = None
        # A source sets this True only when its fetch finished, so run_jobs.py may move the last-run day.
        self.fetch_completed = False
        # Set by mark_page_limit_reached(): the fetch stopped at limits.max_pages_per_source.
        self.page_limit_reached = False
        # Money spent by this run, one dict per paid call (see infojobs_api.py); run_jobs.py stores them.
        self.spend_events: list[dict] = []
        self._search_deadline: float | None = None  # time.monotonic() the running search must end by
        # Set by search_not_fetched(): a search was not fetched, so the fetch is neither complete nor cached.
        self.search_stopped = False
        # Each search not fetched, {"search", "reason"}: its time limit, an error, or the plugin's own reason.
        self.searches_not_fetched: list[dict] = []
        # Set by run_jobs.py: the file run_search() writes the jobs of each ended search to, so a source
        # killed or crashed keeps them. None = not written.
        self.partial_path: Path | None = None
        self._partial_jobs: list[dict] = []
        self._profile: dict | None = None  # set by run(): the jobs of each ended search are kept-filtered
        self._max_jobs_announced = False  # the "stopped at max_jobs_per_source" line is printed once
        self._since_announced: set = set()  # fetch_since()'s lines printed: (search, day), each printed once
        # A source with `requests_per_run` (config/sources.yaml): its searches read in full, and those asked at all;
        # run_jobs.py records their day, so the next run asks the others first.
        self.searches_done: list[str] = []
        self.searches_tried: list[str] = []
        # What run() saw, for the run status: raw records received from the site, the earliest day asked for
        # (fetch_since; None when the site was asked for no date), each search with the raw records it
        # returned (None when its plugin gives run_search() no jobs_of), and each reason a record was dropped.
        self.received: int | None = None
        self.asked_since: date | None = None
        self.searches_run: list[dict] = []
        self.dropped: dict[str, int] = {}
        # Each answer empty_answer() named, {"search", "kind"}: the status note says it next to its search.
        self.empty_answers: list[dict] = []
        # Set by not_run(): why the source did not run (what is missing); run_jobs.py reports it NOT RUN.
        self.not_run_reason: str | None = None
        self._why_dropped = ""  # set by _prepare() and _passes_from_list() when they return None

    @abstractmethod
    def fetch(self, profile: dict) -> list[dict]:
        """Fetch raw records from the source. Must call _save_cache() before returning."""
        ...

    @abstractmethod
    def normalize(self, raw: dict) -> dict:
        """Normalize one raw record to Scout's job schema.

        Required fields: source, external_id, title, company_name, company_domain,
        url, location, remote, salary_min, salary_max, salary_currency,
        posting_language, date_posted, date_found, tags, description, raw_data.

        `description` — full plain-text job posting body. Populated for every record,
        every source, no exceptions: extract it from the raw payload if present there,
        otherwise fetch it from the job's own detail page/endpoint before returning.
        `null` only if the detail fetch itself fails (soft-fail per source rules).

        Contact fields (null when not provided by source):
          apply_url     — direct application form URL (distinct from job posting url)
          contact_email — recruiter / HR inbox / ATS mailbox email
          contact_name  — recruiter or hiring manager name
          contact_phone — phone number
        """
        ...

    def fetch_since(self, what: str | None = None, last_searched: date | None = None) -> date:
        """First publication day to fetch: the day of this profile's last complete fetch of this
        source (that day included), else today − `first_run.days_back`. With `what` (one search run on
        its own days), `last_searched`, the day that search was last run in full, replaces the
        source's. Prints where it comes from, once per search and day."""
        last, origin = (last_searched, "last searched") if what else (self.since_date, "last complete run")
        if last:
            since = last
        else:
            since = date.today() - timedelta(days=self.first_run_days)
            origin = f"first run: {self.first_run_days} days back"
        if (what, since) not in self._since_announced:
            self._since_announced.add((what, since))
            print(f"  [{self._src_name()}] {f'{what!r}: ' if what else ''}jobs from {since.isoformat()} ({origin})")
        self.asked_since = min(self.asked_since or since, since)
        return since

    def not_run(self, reason: str) -> list:
        """The source does not run, for `reason`: what is missing, in words ("key missing: careerjet.api_key in
        config/secrets.yaml"). Printed; run_jobs.py reports the source NOT RUN with it. Returns [] for fetch()."""
        print(f"  NOT RUN [{self._src_name()}]: {reason}")
        self.not_run_reason = reason
        return []

    def mark_fetch_complete(self) -> None:
        """Call only after every page was read: run_jobs.py then moves the last-run day to today.
        Does nothing when a search was not fetched (search_not_fetched)."""
        self.fetch_completed = not self.search_stopped

    def enough_jobs(self, records) -> bool:
        """Call after each list page with the raw records fetched so far; stop fetching when True (the
        fetch is complete). True once the profile's `max_jobs_per_source` of them pass _prepare, their job
        page included (loaded once: run() reuses it); no job page opened after the last one. Always False for a
        profile without the key."""
        cap = (self._profile or {}).get("max_jobs_per_source")
        if not cap:
            return False
        kept = 0
        for raw in records:
            if kept >= cap:
                break
            kept += self._prepare(raw, self._profile) is not None
        if kept < cap:
            return False
        if not self._max_jobs_announced:
            print(f"  [{self._src_name()}] stopped at {cap} jobs (max_jobs_per_source)")
        self._max_jobs_announced = True
        return True

    def run_search(self, what: str, search, jobs_of=None, read: list | None = None):
        """Run one search (one keyword in one place; a plugin with one request only is one search):
        returns what `search()` returns. A search still running after `limits.stop_search_after_seconds`
        stops at its next request (wait_for_site); a search that raises an error stops there. Either is
        printed with `what` ("'Jira' in Barcelona") and listed in searches_not_fetched; the next search
        runs, and the fetch is neither complete nor cached. A search stopped at its time limit returns
        None. A search stopped by an error returns `read`, the list `search()` adds the records of each
        page to as it reads them (None without it).
        `jobs_of(result)`: the raw records of `search()`'s result. With it, the jobs of each search that
        ends, or fails with `read`, go through run()'s steps (up to the profile's `max_jobs_per_source`
        kept) and are written to partial_path, with the searches not fetched and the search running, so a
        source killed or crashed keeps them."""
        limit = self.config["limits"]["stop_search_after_seconds"]
        self._write_partial(running=what)
        self._search_deadline = time.monotonic() + limit
        try:
            found = search()
        except SearchTimedOut:
            print(f"  WARN [{self._src_name()}]: search {what} stopped after {limit}s "
                  f"(limits.stop_search_after_seconds): its pages not read yet are not fetched, so some of its jobs "
                  f"may be missing; next search, fetch not complete")
            self.search_not_fetched(what, f"stopped: time limit {limit}s (limits.stop_search_after_seconds)")
            return None
        except Exception as e:
            reason = f"error: {str(e) or type(e).__name__}"
            kept = f"the {len(read)} jobs of the pages read kept" if read is not None else "its jobs dropped"
            print(f"  WARN [{self._src_name()}]: search {what} failed, {reason}; {kept}; "
                  f"next search, fetch not complete")
            self.search_not_fetched(what, reason)
            if read is None:
                return None
            found = read
        finally:
            self._search_deadline = None
        self.searches_run.append({"search": what, "received": len(jobs_of(found) or []) if jobs_of else None})
        if jobs_of is not None and self.partial_path is not None:
            cap = (self._profile or {}).get("max_jobs_per_source")
            for raw in jobs_of(found) or []:
                if cap and len(self._partial_jobs) >= cap:   # run() saves no more: no job page opened past them
                    break
                job = self._prepare(raw, self._profile)
                if job is not None:
                    self._partial_jobs.append(job)
        self._write_partial()
        return found

    def search_not_fetched(self, what: str, reason: str) -> None:
        """List a search as not fetched, with its reason: run_jobs.py prints it at the end of the run and
        reports the source PARTIAL; the fetch is neither complete nor cached."""
        self.search_stopped = True
        self.searches_not_fetched.append({"search": what, "reason": reason})
        self._write_partial()

    def empty_answer(self, what: str, answer, refusal: tuple[str, ...] = (), no_results: tuple[str, ...] = (),
                     job_list: tuple[str, ...] = (), data_list: tuple[str, ...] | None = None) -> str | None:
        """The kind of an answer of the search `what` that holds no job, from the site's own marks; None when it
        is none of them. `answer`: a page's text, or a JSON answer parsed. Checked in this order, a mark's case
        ignored: REFUSAL_PAGE (a text of `refusal` in the answer), SITE_NO_RESULTS (a text of `no_results`);
        a page: NO_JOB_LIST (none of `job_list`'s texts in it); a JSON answer: NO_JOB_LIST (no list at the keys
        `data_list`), EMPTY_DATA_LIST (that list is empty). A kind found is printed and listed in empty_answers."""
        is_page = isinstance(answer, str)
        text = (answer if is_page else json.dumps(answer, ensure_ascii=False)).lower()
        kind = None
        if any(mark.lower() in text for mark in refusal):
            kind = REFUSAL_PAGE
        elif any(mark.lower() in text for mark in no_results):
            kind = SITE_NO_RESULTS
        elif is_page:
            if job_list and not any(mark.lower() in text for mark in job_list):
                kind = NO_JOB_LIST
        elif data_list is not None:
            found = answer
            for key in data_list:
                found = found.get(key) if isinstance(found, dict) else None
            kind = NO_JOB_LIST if not isinstance(found, list) else None if found else EMPTY_DATA_LIST
        if kind:
            print(f"  [{self._src_name()}] {what}: no job, {kind}")
            self.empty_answers.append({"search": what, "kind": kind})
        return kind

    def _write_partial(self, running: str | None = None) -> None:
        """Write partial_path whole (temp file, then swap): the jobs of the ended searches, the searches
        not fetched, and the search `running` now."""
        if self.partial_path is None:
            return
        tmp = self.partial_path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"jobs": self._partial_jobs, "searches_not_fetched": self.searches_not_fetched,
                                   "running": running}, ensure_ascii=False, default=str), encoding="utf-8")
        tmp.replace(self.partial_path)

    def mark_page_limit_reached(self, what: str | None = None, setting: str = "limits.max_pages_per_source",
                                pages: int | None = None) -> None:
        """Call when the fetch, or its search `what`, stopped at the page limit (`setting`, `pages`; default
        limits.max_pages_per_source): the run status then says "page limit reached"."""
        self.page_limit_reached = True
        print(f"  WARN [{self._src_name()}]: {f'{what}: ' if what else ''}stopped at the page limit "
              f"({setting}={pages or self.max_pages}); more jobs may exist")

    def days_since(self, what: str | None = None, last_searched: date | None = None) -> int:
        """Days to ask a site for, counted back from today, that reach the start of fetch_since()'s
        day (of the search `what` when given): 1 on a same-day rerun."""
        return (date.today() - self.fetch_since(what, last_searched)).days + 1

    def seconds_since(self) -> int:
        """Seconds to ask a site for, counted back from now, that reach the start of fetch_since()'s day."""
        return int((datetime.now() - datetime.combine(self.fetch_since(), datetime.min.time())).total_seconds()) + 1

    def pick_window(self, choices) -> int | None:
        """Smallest of a site's fixed "last N days" choices that reaches fetch_since()'s day; None
        when the day is older than the largest choice (send no date filter)."""
        days = self.days_since()
        fitting = [c for c in choices if c >= days]
        return min(fitting) if fitting else None

    @staticmethod
    def window_start(days: int | None) -> str | None:
        """First day (ISO) of a site's "last `days` days" window (pick_window's choice); None for no window."""
        return (date.today() - timedelta(days=days)).isoformat() if days else None

    def run(self, profile: dict) -> list[dict]:
        """Fetch → normalize → keep-filter → dedup-hash. Returns ready-to-write records: at most the
        profile's `max_jobs_per_source`, with no job page opened after the last one."""
        self._profile = profile
        raw_records = self.fetch(profile)
        self.received = len(raw_records)
        cap = profile.get("max_jobs_per_source")
        jobs = []
        for i, raw in enumerate(raw_records):
            if cap and len(jobs) >= cap:
                self._count_drop("not read: max_jobs_per_source reached", len(raw_records) - i)
                break
            job = self._prepare(raw, profile)
            if job is not None:
                jobs.append(job)
            else:
                self._count_drop(self._why_dropped)
        return jobs

    def _count_drop(self, reason: str, n: int = 1) -> None:
        self.dropped[reason] = self.dropped.get(reason, 0) + n

    def _prepare(self, raw: dict, profile: dict) -> dict | None:
        """One raw record → a ready-to-write job (normalize, keep filter, job page, date and keep filter again,
        language, tags, dedup hash); None when it is dropped (keep filter, its job page gone, a date older than
        asked, a detected language not in the profile's, or a language asked that the person does not speak), with
        its reason in _why_dropped."""
        # A job dropped from the list's own data never needs its job page (one request saved per job).
        if self._passes_from_list(raw, profile) is None:
            return None
        normalized = self.normalize(raw)  # second pass for kept jobs: loads the description
        if (normalized.get("url") or "") in self._gone:
            self._why_dropped = "job page gone"
            return None
        # The job page can date the job before the date asked (a list card's "5 months ago" is rounded).
        if self._older_than_asked(normalized):
            self._why_dropped = OLDER_THAN_ASKED
            return None
        # The job page can change the work mode or the place ("Hybrid model" in the ad of a remote job).
        if not self._matches_profile(normalized, profile):
            self._why_dropped = OUTSIDE_PLACES
            return None
        if not normalized.get("date_posted"):
            # The list gave no date: the job page's own (loaded just now), else the one saved earlier.
            url = normalized.get("url") or ""
            normalized["date_posted"] = (self._detail_dates.get(url)
                                         or (self._known_job(url) or {}).get("date_posted") or None)
        # The site itself says the ad was put online again (e.g. created in May, online again in
        # September); consolidate_jobs.py adds the same tag when a saved job's date moves forward.
        if (normalized.get("url") or "") in self._republished:
            normalized["tags"] = list(normalized.get("tags") or []) + ["republished"]
        # Language from the ad's own words (title + full description); the plugin's value only
        # when there is too little text to tell. A language detected and not in the profile's: dropped.
        lang = self._ad_language(normalized, profile)
        if lang:
            if lang not in profile_languages(profile):
                self._why_dropped = OTHER_LANGUAGE
                return None
            normalized["posting_language"] = lang
        if self._asks_other_language(normalized, profile):
            self._why_dropped = OTHER_LANGUAGE_ASKED
            return None
        if normalized.get("tags"):
            seen_tags = set()
            deduped = []
            for t in normalized["tags"]:
                key_t = t.strip().lower() if isinstance(t, str) else t
                if key_t and key_t not in seen_tags:
                    seen_tags.add(key_t)
                    deduped.append(t)
            normalized["tags"] = deduped
        key = normalized.get("company_domain") or self._norm(normalized.get("company_name", ""))
        normalized["dedup_hash"] = self.compute_dedup_hash(
            normalized["title"], key, normalized.get("external_id", "")
        )
        return normalized

    def _passes_from_list(self, raw: dict, profile: dict) -> dict | None:
        """One raw record normalized with no job page opened; None when the list's own data drops it: no
        title, a date older than fetch_since()'s (_older_than_asked), the keep filter, a language detected
        from the list's text (title + description) not in the profile's, or a language that text asks for and the
        person does not speak, with its reason in _why_dropped. A job whose language needs its job page passes."""
        self._defer_details = True
        try:
            normalized = self.normalize(raw)
        finally:
            self._defer_details = False
        if not normalized.get("title"):
            self._why_dropped = "no title"
            return None
        if self._older_than_asked(normalized):
            self._why_dropped = OLDER_THAN_ASKED
            return None
        if not self._matches_profile(normalized, profile):
            self._why_dropped = OUTSIDE_PLACES
            return None
        lang = self._ad_language(normalized, profile)
        if lang and lang not in profile_languages(profile):
            self._why_dropped = OTHER_LANGUAGE
            return None
        if self._asks_other_language(normalized, profile):
            self._why_dropped = OTHER_LANGUAGE_ASKED
            return None
        return normalized

    def _older_than_asked(self, normalized: dict) -> bool:
        """True when the job is older than the date the site was asked for; checked on the list's data, then again
        after the job page. Default False: the site itself sends only jobs from that date; a plugin whose site sends
        older ones, or whose job page gives the date, overrides it."""
        return False

    @staticmethod
    def _asks_other_language(normalized: dict, profile: dict) -> bool:
        """True when the job asks for a language (asked_languages) the person does not speak (spoken_languages)."""
        asked = asked_languages(normalized.get("title"), normalized.get("description"))
        return bool(asked) and bool(asked - set(spoken_languages(profile)))

    def _ad_language(self, normalized: dict, profile: dict) -> str | None:
        """The ad's language from its title + description (ad_language), None when too little text to tell."""
        return ad_language(normalized.get("title"), normalized.get("description"), profile.get("languages") or [],
                           self.config["limits"]["language_min_words"])

    # ── rate limit ────────────────────────────────────────────────────────────

    def _site(self, url: str) -> str:
        """The url's host: waits are counted per host."""
        return (urlparse(url).hostname or "").lower()

    def site_wait_seconds(self, url: str) -> float:
        """Seconds between two requests of this source to the url's host: the source's `wait_seconds`
        (config/sources.yaml), else `waits.pause_between_requests_seconds` (config/settings.yaml)."""
        own = ((self.config.get("sources") or {}).get(self._src_name()) or {}).get("wait_seconds")
        return own if own is not None else self.config["waits"]["pause_between_requests_seconds"]

    def requests_per_run(self) -> int | None:
        """The most search requests one run sends to the site: the source's `requests_per_run`
        (config/sources.yaml); None = no limit."""
        return ((self.config.get("sources") or {}).get(self._src_name()) or {}).get("requests_per_run")

    @contextmanager
    def site_request(self, url: str):
        """Wrap each request to a site (R11): waits as wait_for_site(); the next wait for the same host
        counts from the moment this request ended (its answer received, or its error)."""
        self.wait_for_site(url)
        try:
            yield
        finally:
            self.request_ended(url)

    def send_retrying(self, url: str, send, resend: bool = True):
        """`send()`, one request to the url, inside site_request(): a lost connection (requests' ConnectionError)
        is printed and sent once more after the site's wait; lost again, it raises. With resend=False (a request
        that starts something billed or changed on the site), sent once more only when the connection never
        opened, so the site never got it."""
        for attempt in (1, 2):
            try:
                with self.site_request(url):
                    return send()
            except requests.ConnectionError as e:
                never_sent = isinstance(e, requests.ConnectTimeout) or isinstance(
                    getattr(e.args[0] if e.args else None, "reason", None), NewConnectionError)
                if attempt == 2 or not (resend or never_sent):
                    raise
                print(f"  WARN [{self._src_name()}]: lost the connection to {self._site(url)} "
                      f"({type(e).__name__}), sending once more")

    def request_ended(self, url: str) -> None:
        """This source's request to the url's host just ended: its next wait for that host counts from now."""
        self._last_request[self._site(url)] = time.monotonic()

    def wait_for_site(self, url: str) -> None:
        """Sleeps until site_wait_seconds() have passed since this source's last request to the same host
        ended (request_ended), else since this wait (a request site_request() does not wrap). Inside
        run_search(), raises SearchTimedOut once the search is over its time limit, before or after the wait."""
        self.stop_if_search_over()
        site = self._site(url)
        last = self._last_request.get(site)
        if last is not None:
            left = self.site_wait_seconds(url) - (time.monotonic() - last)
            if left > 0:
                time.sleep(left)
                self.stop_if_search_over()
        self._last_request[site] = time.monotonic()

    def pause(self, seconds: float) -> None:
        """Waits `seconds` that a site's own docs ask for before reading an answer (a rate limit: site_request)."""
        time.sleep(seconds)

    def stop_if_search_over(self) -> None:
        """Inside run_search(), raises SearchTimedOut once the search is over its time limit."""
        if self._search_deadline is not None and time.monotonic() >= self._search_deadline:
            raise SearchTimedOut()

    def search_timeout(self, seconds: float) -> float:
        """A request's timeout: `seconds`, cut inside run_search() to the time the search has left, so one
        long request ends within the search's time limit (then stop_if_search_over())."""
        if self._search_deadline is None:
            return seconds
        return max(min(seconds, self._search_deadline - time.monotonic()), 0.001)

    def retry_wait_seconds(self) -> float:
        """Wait after a 429 that gives no Retry-After (`waits.after_429_seconds`)."""
        return self.config["waits"]["after_429_seconds"]

    def max_throttled(self) -> int:
        """429s in a row (after the retry) before detail pages are skipped (`limits.detail_429s_in_a_row`)."""
        return self.config["limits"]["detail_429s_in_a_row"]

    # ── source name resolution ────────────────────────────────────────────────

    def _src_name(self) -> str:
        """Get SOURCE_NAME from the concrete plugin module.

        Plugins define SOURCE_NAME at module level (not as a class attribute),
        so self.SOURCE_NAME always resolves to BaseSource.SOURCE_NAME = "".
        This method looks it up from the plugin's own module instead.
        """
        cls_val = type(self).__dict__.get("SOURCE_NAME")
        if cls_val:
            return cls_val
        mod = sys.modules.get(type(self).__module__)
        return (getattr(mod, "SOURCE_NAME", "") or "").strip() or type(self).__name__.lower()

    # ── dedup hash ────────────────────────────────────────────────────────────

    def compute_dedup_hash(self, title: str, key: str, external_id: str = "") -> str:
        return dedup_hash(title, key, self._src_name(), external_id)

    # ── cache ─────────────────────────────────────────────────────────────────

    def _cache_path(self) -> Path:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        who = f"_{profile_slug(self.profile_name)}" if self.profile_name else ""
        return self.cache_dir / f"{self._src_name()}{who}_{date.today().isoformat()}.json"

    def _load_cache(self) -> list[dict] | None:
        path = self._cache_path()
        if not path.exists():
            return None
        age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
        if age > timedelta(hours=self.config["reuse_saved"]["job_results_hours"]):
            return None
        with path.open(encoding="utf-8") as f:
            records = json.load(f)
        if not self._cache_announced:
            self._cache_announced = True
            saved = datetime.fromtimestamp(path.stat().st_mtime).strftime("%H:%M")
            print(f"  [{self._src_name()}] served from cache: {len(records)} records saved at {saved} "
                  f"today, no request to the site ({path.name}; --refresh fetches again)")
        return records

    def _save_cache(self, records: list[dict]) -> None:
        if not records or self.search_stopped:
            return
        with self._cache_path().open("w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, default=str)

    # ── helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _clean_description(html_or_text: str) -> str | None:
        """Strip HTML/markup down to plain text for the `description` field.

        Some sources (e.g. greenhouse's `content=true`) return HTML that has
        already been entity-escaped once (literal "&lt;div&gt;..." in the JSON
        string) — unescape first so tag-stripping actually sees real tags.

        A paragraph, heading or other block starts a paragraph; a list item, table row or <br> a line; an
        in-line tag (bold, link…) stays inside its sentence. Text with block tags is HTML: its own line breaks
        are spaces, as a browser shows them. Text with in-line tags only keeps its line breaks.
        """
        if not html_or_text:
            return None
        import html as _html
        text = _html.unescape(html_or_text)
        if "<" in text and ">" in text:
            try:
                text = BaseSource._html_text(text)
            except Exception:
                text = re.sub(r"<[^>]+>", " ", text)
        text = text.replace("\r\n", "\n")
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r" ?\n ?", "\n", text)
        text = re.sub(r"\n\s*\n+", "\n\n", text)
        text = text.strip()
        return text or None

    _PARAGRAPH_TAGS = ["p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "dl", "table", "section",
                       "article", "header", "footer", "main", "aside", "nav", "blockquote", "pre", "figure",
                       "address", "details", "summary", "form", "hr"]
    _LINE_TAGS = ["li", "tr", "dt", "dd", "br"]

    @staticmethod
    def _html_text(html: str) -> str:
        """The text of `html` with a line break only where its tags start a paragraph or a line (_clean_description)."""
        from bs4 import BeautifulSoup, NavigableString

        soup = BeautifulSoup(html, "lxml")
        if not soup.find(BaseSource._PARAGRAPH_TAGS + BaseSource._LINE_TAGS):
            return soup.get_text()
        for string in soup.find_all(string=True):
            if type(string) is NavigableString and not string.find_parent("pre"):
                string.replace_with(re.sub(r"\s+", " ", string))
        for tag in soup.find_all(BaseSource._PARAGRAPH_TAGS):
            tag.insert_before("\n\n")
            tag.insert_after("\n\n")
        for tag in soup.find_all(BaseSource._LINE_TAGS):
            tag.insert_before("\n")
        for tag in soup.find_all(["td", "th"]):
            tag.insert_before(" ")
        return soup.get_text()

    def _fetch_description(self, url: str, selector: str | None = None) -> str | None:
        """Fetch a job's own detail page and pull the description text out of it.

        Generic fallback for scrapers whose listing page has no description.
        `selector` is a CSS selector for the description container; if omitted,
        tries a list of common content-container selectors before giving up.
        """
        if not url or self._defer_details:
            return None
        # A site that repeats the same jobs across pages must not cost a detail request per repeat.
        if url in self._description_cache:
            return self._description_cache[url]
        # A job collected on an earlier run keeps its description: no request for it.
        known = self._known_description(url)
        if known and not self._needs_page_for_date(url) and not self._needs_page_for_data(url):
            self._count_detail(url, reused=True)
            self._description_cache[url] = known
            return known
        text = self._fetch_description_uncached(url, selector)
        self._description_cache[url] = text
        return text

    def _known_job(self, url: str) -> dict | None:
        """What an earlier run saved for this url, from `config['known_jobs_files']`
        (jobs_master.json and today's file, set by run_jobs.py; each source's record of a job): {"description",
        "detail", "date_posted", "job_page_saved", "job_page"}. `detail` is the `raw_data["detail"]` a plugin stored when it loaded the
        detail page; `job_page` its `raw_data["job_page"]` (_with_job_page), `job_page_saved` True when it has one."""
        if self._known_jobs is None:
            self._known_jobs = {}
            for path in self.config.get("known_jobs_files") or []:
                try:
                    jobs = json.loads(Path(path).read_text(encoding="utf-8"))
                except Exception:
                    continue  # file missing or unreadable: nothing to reuse from it
                for job in (r for job in jobs for r in records_of(job)) if isinstance(jobs, list) else []:
                    url_ = job.get("url")
                    if not url_:
                        continue
                    raw = job.get("raw_data")
                    self._known_jobs[url_] = {
                        "description": (job.get("description") or "").strip(),
                        "detail": raw.get("detail") if isinstance(raw, dict) else None,
                        "date_posted": job.get("date_posted"),
                        "job_page_saved": isinstance(raw, dict) and "job_page" in raw,
                        "job_page": raw.get("job_page") if isinstance(raw, dict) else None,
                    }
        return self._known_jobs.get(url)

    def _needs_page_for_date(self, url: str) -> bool:
        """True when the job page must be loaded for its date: the source has it only there. Loaded
        on every run, so a re-published ad's later date is seen (the latest date wins in the merge)."""
        return self.DATE_FROM_DETAIL

    def _needs_page_for_data(self, url: str) -> bool:
        """True when the job page must be loaded for its own data: the source keeps it (KEEPS_JOB_PAGE) and the
        job was saved without it."""
        return self.KEEPS_JOB_PAGE and not (self._known_job(url) or {}).get("job_page_saved")

    def _with_job_page(self, raw: dict, url: str) -> dict:
        """`raw` with its job page's own data (page_job_data) in "job_page": the page loaded this run, else the
        data saved with the job by an earlier run; `raw` unchanged when neither has it."""
        if url in self._job_pages:
            return {**raw, "job_page": self._job_pages[url]}
        known = self._known_job(url) or {}
        return {**raw, "job_page": known["job_page"]} if known.get("job_page_saved") else raw

    def _known_description(self, url: str) -> str | None:
        """Non-empty description already saved for this url; a job with none is fetched again."""
        known = self._known_job(url)
        return (known or {}).get("description") or None

    def _count_detail(self, url: str, reused: bool) -> None:
        """Count a job's page, once per run, as opened or reused from an earlier run (run_jobs.py says both in the
        source's note), and print progress every 25 opened. _load_job_page counts the pages it opens; a plugin
        that sends its own request for a job page calls this before it."""
        if url in self._detail_counted:
            return
        self._detail_counted.add(url)
        if reused:
            self._detail_reused += 1
            return
        self._detail_loaded += 1
        if self._detail_loaded % 25 == 0:
            print(f"  [{self._src_name()}] detail pages: {self._detail_loaded} loaded, "
                  f"{self._detail_reused} reused from earlier runs")

    def _detail_page_url(self, url: str) -> str:
        """The address a job's page is loaded from: the job's url, unless the site serves the same
        page lighter elsewhere (the job keeps its url)."""
        return url

    def _load_job_page(self, url: str):
        """The loaded job page (requests response) of `url`: waits for the site, retries once after a
        429, fixes a charset the page does not declare. None when the site keeps answering 429 (after
        `limits.detail_429s_in_a_row` in a row, no more job pages this run) or job pages are paused.
        Raises on an error answer or a timeout; a page that answers 404 or 410 is gone: its job is dropped."""
        if self._details_paused:
            return None  # the site keeps answering 429: no more detail pages this run
        self._count_detail(url, reused=False)
        page_url = self._detail_page_url(url)
        headers = {"User-Agent": self.identify_as}
        with self.site_request(page_url):
            resp = requests.get(page_url, headers=headers, timeout=self.timeout_scraper)
        if resp.status_code == 429:
            try:
                wait = int(resp.headers.get("Retry-After", ""))
            except ValueError:
                wait = self.retry_wait_seconds()
            print(f"  WARN [{self._src_name()}] 429 on a detail page — waiting {wait}s, retrying once")
            time.sleep(wait)
            with self.site_request(page_url):
                resp = requests.get(page_url, headers=headers, timeout=self.timeout_scraper)
            if resp.status_code == 429:
                self._throttled_in_a_row += 1
                if self._throttled_in_a_row >= self.max_throttled():
                    self._details_paused = True
                    print(f"  WARN [{self._src_name()}] {self.max_throttled()} throttled detail pages in a "
                          f"row — no more detail pages this run; the jobs are saved without a "
                          f"description and get one on a later run")
                return None
        self._throttled_in_a_row = 0
        if resp.status_code in (404, 410):
            self._gone.add(url)
            print(f"  [{self._src_name()}] job page gone ({resp.status_code}), job dropped: {url}")
        resp.raise_for_status()
        # A page that declares no charset is decoded as Latin-1 by requests ("nÃ¤chst…" for
        # "nächst…"); take UTF-8 when the bytes are valid UTF-8.
        if "charset" not in resp.headers.get("Content-Type", "").lower():
            try:
                resp.content.decode("utf-8")
                resp.encoding = "utf-8"
            except UnicodeDecodeError:
                pass
        if self.KEEPS_JOB_PAGE:
            self._job_pages[url] = page_job_data(resp.text)
        return resp

    def _fetch_description_uncached(self, url: str, selector: str | None = None) -> str | None:
        try:
            from bs4 import BeautifulSoup

            resp = self._load_job_page(url)
            if resp is None:
                return None
            # Read before the scripts are removed below: the date sits in the page's JSON-LD / data.
            posted = page_posted_date(resp.text, self.DETAIL_DATE_FIELDS)
            if posted:
                self._detail_dates[url] = posted
            if self.DESCRIPTION_FROM_JSONLD:
                text = self._clean_description(page_description(resp.text) or "")
                if text and len(text) > 40:
                    return text
            candidates = [selector] if selector else []
            candidates += [
                "[class*='description' i]",
                "[class*='job-description' i]",
                "[id*='description' i]",
                "article",
                "main",
            ]
            # First with menus/headers/footers removed from the whole page. On malformed HTML the
            # parser can put the whole ad inside a <nav> or <header> (michaelpage.fr), so if nothing
            # is found, look again with them left in place and remove them inside the found block only.
            for whole_page_cleanup in (True, False):
                soup = BeautifulSoup(resp.text, "lxml")
                for tag in soup.select("nav, header, footer, script, style" if whole_page_cleanup
                                       else "script, style"):
                    tag.decompose()
                for sel in candidates:
                    if not sel:
                        continue
                    node = soup.select_one(sel)
                    if node:
                        if not whole_page_cleanup:
                            for tag in node.select("nav, header, footer"):
                                tag.decompose()
                        text = self._clean_description(str(node))
                        if text and len(text) > 40:
                            return text
            # No matching container — the page likely renders the text client-side (JS/React).
            # Its JSON-LD JobPosting often still carries the full ad (jobgether.com).
            text = self._clean_description(page_description(resp.text) or "")
            if text and len(text) > 40:
                return text
            # A full-body dump at this point is just site chrome (nav/menus), not the job text.
            return None
        except Exception as exc:
            if url not in self._gone:   # a gone page is printed once, by _load_job_page
                print(f"  WARN [{self._src_name()}] description fetch failed for {url}: {exc}")
            return None

    _CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY", "₹": "INR"}

    @staticmethod
    def _salary_by_period(salary: dict) -> tuple[int | float | None, int | float | None, str | None, str | None]:
        """(min, max, currency, tag) of a pay {"min", "max", "currency", "unit"} (`page_salary`'s shape): the
        salary fields hold a yearly pay; any other period is a tag ("GBP 14 per hour")."""
        low, high, currency = salary.get("min"), salary.get("max"), salary.get("currency")
        if not (low or high):
            return None, None, None, None
        unit = (salary.get("unit") or "").lower()
        if unit == "year":
            return low, high, currency, None
        amount = "–".join(f"{v:g}" for v in dict.fromkeys(v for v in (low, high) if v))
        return None, None, None, " ".join(filter(None, (currency, amount, f"per {unit}" if unit else None)))

    @classmethod
    def _parse_salary_range(cls, text: str) -> tuple[int | None, int | None, str | None]:
        """Extract (min, max, currency) from a free-text salary string.

        Handles: "$70,000 - $90,000", "€40K-€60K", "£50,000/year", "90000 EUR",
        "100.000 - 120.000 €" (EU), "CHF 90'000 - 125'000" (CH), "50 000 - 75 000 €" (FR,
        plain or narrow-no-break space as thousands separator), "$35,3k" (decimal comma), "₹2.5L"
        (lakh), "$100k • 0.01%" (a number followed by % is left out).
        Returns (None, None, None) if nothing parseable — never guess.
        """
        if not text or not isinstance(text, str):
            return None, None, None

        currency = None
        for symbol, code in cls._CURRENCY_SYMBOLS.items():
            if symbol in text:
                currency = code
                break
        if currency is None:
            m = re.search(r"\b(USD|EUR|GBP|CHF|CAD|BRL|INR)\b", text, re.I)
            if m:
                currency = m.group(1).upper()

        sep = "   .,'"  # space, NBSP, narrow-no-break space, dot, comma, apostrophe
        numbers = []
        # "L" after a rupee amount is lakh (100 000): "₹2.5L"; not an "L" starting a word ("50,000 London").
        for m in re.finditer(r"(\d(?:[\d" + sep + r"]*\d)?)\s*(?:(%)|([kK])|(L)(?![a-z]))?", text):
            raw_num, percent, k_suffix, lakh = m.group(1), m.group(2), m.group(3), m.group(4)
            if percent:
                continue  # an equity share ("$100k – $140k • 0.01% – 0.1%") is not pay
            if lakh and currency != "INR":
                lakh = None
            if re.fullmatch(r"\d{1,3}([" + sep + r"]\d{3})+", raw_num):
                # Thousands-grouped number: "100.000" (EU), "90'000" (CH), "70,000"
                # (US), "50 000" (FR) — strip the separator rather than reading it
                # as a decimal point ("100.000" is not "one hundred point zero zero zero").
                raw_num = re.sub(r"[" + sep + r"]", "", raw_num)
            elif re.fullmatch(r"\d+,\d{1,2}", raw_num):
                # Decimal comma: "35,3k" is 35 300, not 353 000.
                raw_num = raw_num.replace(",", ".")
            else:
                raw_num = raw_num.replace(",", "").replace("'", "").rstrip(".")
            if not raw_num:
                continue
            try:
                value = float(raw_num)
            except ValueError:
                continue
            if k_suffix or lakh:
                # Rounded: 2.3 × 100 000 is 229 999.99… in floating point.
                value = round(value * (1000 if k_suffix else 100000))
            numbers.append(int(value))

        # "37 - 47 k€": the "k" written once covers both ends of the range.
        if any(n >= 1000 for n in numbers) and re.search(r"\d\s*[kK]", text):
            numbers = [n * 1000 if n < 1000 else n for n in numbers]
        if not numbers:
            return None, None, currency
        if len(numbers) == 1:
            return numbers[0], numbers[0], currency
        return min(numbers), max(numbers), currency

    _norm = staticmethod(norm)

    def _detect_language(self, text: str) -> str | None:
        """en / es / fr / de / ca / pt / nl from the text's own words, None when too short to tell
        (see discovery/language.py)."""
        return detect_language(text, self.config["limits"]["language_min_words"])

    def _matches_profile(self, normalized: dict, profile: dict) -> bool:
        """Keep filter: keep if remote=True or the location says only "Remote", the profile's `locations` include "Remote" and the job is
        not limited to other countries than the profile's and its `remote_countries` ("Remote – US only"; on a source with
        REMOTE_PLACE_IS_RESIDENCE, also "Remote · Manchester", whatever region its title names; when its location and
        title name no country, by its description: "must live in the US"); else keep a job within
        the profile's `nearby_km` of one of its cities (on-site or hybrid, e.g. Sabadell for Barcelona)
        or whose place cannot be found, unless its location names only other countries than the profile's
        ("United Arab Emirates"). Any other remote job is kept only when its location names one of the
        profile's cities ("Barcelona or Remote")."""
        remote = normalized.get("remote") or remote_only(normalized.get("location"))
        if remote and wants_remote(profile) and remote_open_to(
                normalized, profile, remote_countries(profile, self.config), self.REMOTE_PLACE_IS_RESIDENCE) is not False:
            return True
        location = normalized.get("location") or ""
        near = within_reach(location, profile)
        if near is not None:
            return near
        cities = [city_name(c) for c in profile.get("locations") or [] if c.strip().lower() != "remote"]
        if remote:
            return names_place(location, cities)
        return bool(profile_cities(profile)) and not outside_country(location, profile)
