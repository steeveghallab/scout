"""Workable — two routes, both public, no key.

1. Search across every company on Workable: `GET https://jobs.workable.com/api/v1/jobs` (the API
   behind jobs.workable.com; not in Workable's published docs). Params: `query`, `workplace=remote`,
   `location` (a city or country name), `day_range` (days back; any integer, checked live
   2026-10-27: day_range=1 → 4 remote "Scrum Master" jobs, day_range=0 and no param both → 77, the
   site's full list — so 0 is sent as no filter and is never sent), `pageToken` (from the previous
   answer's `nextPageToken`), 20 jobs per page. Per profile keyword: one remote query, plus one query
   per non-remote profile location. `day_range` goes back to the day the search was last
   read in full, else to the profile's last complete run (`days_since()`, first run one month back). The list answer carries the full description, requirements and benefits.
2. Company boards: `POST https://apply.workable.com/api/v3/accounts/{token}/jobs` for each token in
   config `workable.tokens: {token: "Company Name"}`; none written in the code. No date filter in its body.

One keyword+place search, and one company board, is one search (run_search): a failed request — a
429, a timeout, a 403/404/other error — is printed and the search listed as not fetched, the jobs of
the pages already read kept; the next search still runs, and the fetch is neither complete nor
cached (_save_cache guards on search_stopped). The fetch is marked complete only when every search
and every board ran, with none stopped early by max_jobs_per_source (R7: the last-run date advances
only then). Every request waits for the site as site_wait_seconds says.

The search answers 10 requests, then 429 (`Retry-After: 0`) whatever the pace, and about one more per 10 minutes
(P668, no published limit): a run sends at most `requests_per_run` (config/sources.yaml), none after a 429. The
searches tried longest ago go first (scripts/run_jobs.py `_turns_plan`); the others wait for a later run.

Remote / hybrid and the location come from the ad's own words (work_mode on title + description),
not only from the site's workplace dropdown or the board's own city/state/country: a job the site
flags remote whose ad names hybrid work or a split of office and home days, or a board job restricted to a country the
board itself never names, is read from the ad (R9).

An answer with no job says which kind it was (empty_answer): a search's first page with an empty `jobs` (the site's
answer to no match: jobs [], totalSize 0), or a board with empty `results`, an empty data list; an answer with no such
list, a page with no job list, its search not fetched. The site has no "no results" text and no check page; an
unknown board token answers 404.
"""

import time
from datetime import date
from urllib.parse import urlparse

import requests

from discovery.base import NO_JOB_LIST, BaseSource
from discovery.places import city_name
from discovery.work_mode import work_mode

SOURCE_NAME = "workable"
NEEDS_BROWSER = False

_SEARCH_URL = "https://jobs.workable.com/api/v1/jobs"
_API_URL = "https://apply.workable.com/api/v3/accounts/{token}/jobs"
_HEADERS = {"Accept": "application/json"}


class WorkableSource(BaseSource):

    # The searches this run asks (search_names), in order, each with the day it was last read in full (None: never),
    # set by scripts/run_jobs.py. None: every search of the profile.
    keywords_today: dict[str, str | None] | None = None
    _requests_sent = 0   # search requests this run sent
    _refused = False     # the site answered the last one with a 429

    def _tokens(self) -> dict[str, str]:
        return self.config.get("workable", {}).get("tokens", {})

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records, cut_short = self._fetch_search(profile)
        if not self.enough_jobs(records):
            boards, boards_cut_short = self._fetch_company_boards(records)
            records += boards
            cut_short = cut_short or boards_cut_short

        if not cut_short:
            self.mark_fetch_complete()   # every search and board ran (not when one failed or the cap stopped a part early)
        self._save_cache(records)
        return records

    def _get(self, params: dict) -> dict:
        """One search page; one retry after a timeout or a 5xx. A 429 raises and ends the run's searches. Raises
        when the run's requests_per_run are used."""
        for attempt in (1, 2):
            if not self._requests_left():
                raise RuntimeError(f"the run's {self.requests_per_run()} requests (requests_per_run) are used; "
                                   f"its pages not read yet are not fetched")
            self._requests_sent += 1
            try:
                with self.site_request(_SEARCH_URL):
                    resp = requests.get(_SEARCH_URL, params=params, headers={"User-Agent": self.identify_as, **_HEADERS},
                                        timeout=self.timeout_api)
            except requests.Timeout:
                if attempt == 2:
                    raise
                continue
            self._refused = resp.status_code == 429
            if attempt == 1 and resp.status_code >= 500:
                retry_after = resp.headers.get("Retry-After", "")
                time.sleep(int(retry_after) if retry_after.isdigit() else self.retry_wait_seconds())
                continue
            resp.raise_for_status()
            return resp.json()

    def _requests_left(self) -> bool:
        limit = self.requests_per_run()
        return limit is None or self._requests_sent < limit

    @staticmethod
    def search_names(profile: dict) -> dict[str, tuple[str, dict]]:
        """Every search of the profile, each keyword as remote and in each city: its name, its keyword and filter."""
        keywords = [k for k in (profile.get("keywords") or []) if k.strip()]
        cities = [city_name(loc) for loc in (profile.get("locations") or []) if loc.lower() != "remote"]
        filters = [{"workplace": "remote"}] + [{"location": c} for c in cities]
        return {f"{kw!r} {flt}": (kw, flt) for kw in keywords for flt in filters}

    def _fetch_search(self, profile: dict) -> tuple[list[dict], bool]:
        """The searches of keywords_today, in its order (else every search of the profile), each since the day it was
        last read in full, until the run's requests are used or the site refuses one. Returns the records and
        whether a search was left out or stopped early (max_jobs_per_source): then the fetch is not complete."""
        searches = self.search_names(profile)
        turns = self.keywords_today if self.keywords_today is not None else dict.fromkeys(searches)
        records, seen = [], set()
        for n, (name, day) in enumerate(turns.items()):
            if self._refused or not self._requests_left():
                waiting = list(turns)[n:]
                why = "the site refused a request" if self._refused else f"{self._requests_sent} requests sent"
                print(f"  [workable] {why}: {len(waiting)} searches wait for a later run: {', '.join(waiting)}")
                return records, True
            kw, flt = searches[name]
            # R7: jobs since the search was last read in full, else since the source's last complete run (none: one month back)
            day_range = self.days_since(name, date.fromisoformat(day)) if day else self.days_since()
            read: list[dict] = []
            failed = len(self.searches_not_fetched)
            records += self.run_search(
                name, lambda: self._search(kw, flt, day_range, seen, records, read),
                jobs_of=lambda f: f, read=read) or []
            if read or not self._refused:
                self.searches_tried.append(name)
            if self.enough_jobs(records):
                return records, True
            if len(self.searches_not_fetched) == failed:
                self.searches_done.append(name)
        return records, False

    def _search(self, kw: str, flt: dict, day_range: int, seen: set, records: list[dict],
                found: list[dict]) -> list[dict]:
        """The new jobs of one keyword+place search, read page by page into `found`, until the site has
        no more, an empty page, or enough jobs with those of `records`; still going at the page limit:
        reported. A failed request raises (run_search lists the search as not fetched, the jobs of the
        pages already read kept)."""
        token = None
        for page in range(1, self.max_pages + 1):
            params = {"query": kw, **flt}
            if day_range:
                params["day_range"] = day_range
            if token:
                params["pageToken"] = token
            data = self._get(params)
            # A first page with no job: its answer's kind is said; an answer with no job list is not fetched.
            kind = (self.empty_answer(f"{kw!r} {flt}", data, data_list=("jobs",)) if page == 1
                    else None if isinstance(data.get("jobs"), list) else NO_JOB_LIST)
            if kind == NO_JOB_LIST:
                raise ValueError(NO_JOB_LIST)
            new = [j for j in data["jobs"] if j.get("id") not in seen]
            for j in new:
                seen.add(j.get("id"))
                j["_via"] = "search"
            found.extend(new)
            if self.enough_jobs(records + found):
                break
            token = data.get("nextPageToken")
            if not new or not token:
                break
        else:
            print(f"  WARN [workable search {kw!r} {flt}]: stopped at the page ceiling "
                  f"(limits.max_pages_per_source={self.max_pages}); {data.get('totalSize')} jobs listed")
        return found

    def _fetch_company_boards(self, found: list[dict]) -> tuple[list[dict], bool]:
        """`found`: the search's records, counted with the boards' for `max_jobs_per_source`. Each board
        is one search (run_search): a failed request — 403, 404, 429 or any other error — is printed and
        the search listed as not fetched; the next board still runs. Returns the records and whether a
        board was left unread because the cap was already reached."""
        records = []
        for token, company_name in self._tokens().items():
            records += self.run_search(
                f"company board {token!r}",
                lambda token=token, company_name=company_name: self._board(token, company_name)) or []
            if self.enough_jobs(found + records):
                return records, True
        return records, False

    def _board(self, token: str, company_name: str) -> list[dict]:
        """One company's whole board (one request); a 404 (no such board) raises like any other error."""
        url = _API_URL.format(token=token)
        with self.site_request(url):
            resp = requests.post(
                url,
                json={"query": "", "location": [], "department": [], "worktype": [], "remote": []},
                headers={"User-Agent": self.identify_as, **_HEADERS, "Content-Type": "application/json"},
                timeout=self.timeout_api,
            )
        resp.raise_for_status()
        answer = resp.json()
        # A board with no job: its answer's kind is said; one with no job list is not fetched.
        if self.empty_answer(f"company board {token!r}", answer, data_list=("results",)) == NO_JOB_LIST:
            raise ValueError(NO_JOB_LIST)
        jobs = answer["results"]
        for job in jobs:
            job["_company_name"] = company_name
            job["_token"] = token
        return jobs

    def normalize(self, raw: dict) -> dict:
        if raw.get("_via") == "search":
            return self._normalize_search(raw)
        return self._normalize_board(raw)

    def _normalize_search(self, raw: dict) -> dict:
        loc = raw.get("location") or {}
        site_remote = raw.get("workplace") == "remote" or "TELECOMMUTE" in (raw.get("locations") or [])
        location = ", ".join(p for p in (loc.get("city"), loc.get("subregion"), loc.get("countryName")) if p)
        company = raw.get("company") or {}
        website = company.get("website") or ""
        domain = urlparse(website if "://" in website else f"http://{website}").netloc.lower()
        domain = domain[4:] if domain.startswith("www.") else domain
        body = "\n".join(s for s in (raw.get("description"), raw.get("requirementsSection"),
                                     raw.get("benefitsSection")) if s)
        title = raw.get("title", "")
        description = self._clean_description(body)
        # The ad's own words win over the site's workplace dropdown (work_mode.py: "Hybrid model" in the
        # ad of a job the site flags remote).
        mode = work_mode(title, description or "", site_remote)
        remote = mode == "remote"
        if mode == "hybrid" and location:
            location += " (hybrid)"
        lang = raw.get("language")
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": title,
            "company_name": company.get("title", ""),
            "company_domain": domain or None,
            "url": raw.get("url", ""),
            "location": location or ("Remote" if remote else ""),
            "remote": remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": lang if lang in ("en", "fr", "es") else self._detect_language(title),
            "date_posted": (raw.get("created") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [t for t in (raw.get("department"), raw.get("employmentType")) if t],
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }

    def _normalize_board(self, raw: dict) -> dict:
        location = ", ".join(filter(None, [raw.get("city"), raw.get("state"), raw.get("country")]))
        site_remote = bool(raw.get("telecommuting")) or raw.get("workplace") == "remote" or bool(raw.get("remote"))
        url = raw.get("url", "") or raw.get("shortlink", "")
        title = raw.get("title", "")
        description = self._fetch_description(url)
        # The ad's own words win over the board's remote flags (work_mode.py: "Hybrid model" in the ad of
        # a job the board flags remote); no description yet (keep filter's first pass): the board's
        # own flags decide, same as before.
        mode = work_mode(title, description or "", site_remote)
        remote = mode == "remote"
        if mode == "hybrid" and location:
            location += " (hybrid)"
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("shortcode", ""),
            "title": title,
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": (raw.get("published_on") or raw.get("created_at") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [t for t in [raw.get("department"), raw.get("employment_type")] if t],
            "description": description,
            "apply_url": raw.get("shortlink"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
