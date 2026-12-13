"""wellfound — Playwright scraper for Wellfound (formerly AngelList Talent).

Searching by keyword needs an account (the search box sends to `/jobs/signup`). With no login the site
lists jobs by its own roles, per profile keyword (`<keyword as slug>`):
- the role's jobs in the country of each profile city, `/role/l/<role>/<country as slug>?page=N` (~30 jobs
  per page): on-site, hybrid and remote jobs of the whole country, its smaller towns included (the site
  places jobs in big cities, not in the towns around them);
- when the profile's locations include Remote, the role's remote jobs, `/role/r/<role>?remote=true&page=N`
  (~40 jobs per page): remote jobs of every country, those naming none included.
Pages are rendered with `domcontentloaded` + wait for `a[href^="/jobs/"]`. A role or country the site does
not have lands on another list (`__NEXT_DATA__` `query` lacks its `role` or `location`), its page not kept.
Each search (one keyword in one place) runs through `run_search`; a page with no `__NEXT_DATA__` (the site's
404 page, a block) is an error of its search. A first page with no job says why (empty_answer): the site's own
"no results" (that other list: its `page` "/seoLanding/remoteSearch", "/seoLanding/locationSearch" or
"/seoLanding/roleSearch"), a page with no job list (no `__NEXT_DATA__`; its search not fetched), or the role's
page with no job (an empty data list). No check page seen live. Every job is read from the page's
`__NEXT_DATA__` Apollo cache (`props.pageProps.apolloState.data`), not from the HTML:
`JobListingSearchResult:<id>` entries hold title, `remote` (also on jobs whose ad says hybrid: tag LOOSE_REMOTE unless
`remoteConfig.kind` is REMOTE), `locationNames` (the job's office, "Job Location"),
`acceptedRemoteLocationNames` ("Hires remotely in": countries, or a city, "Charleston, South Carolina"; none
listed: the job page says "Everywhere"), `compensation`, `liveStartAt` (unix seconds), `jobType`, `slug`; the company is the
`StartupResult` whose `highlightedJobListings` points to the job. The list holds no ad text: it is read from the
job page's JSON-LD JobPosting (a plain request, checked live), kept whole in raw_data["job_page"]. The countries a
remote hire may live in are that JobPosting's applicantLocationRequirements (countries where the list holds a city or
none, checked live); the list's acceptedRemoteLocationNames when the page names none or was not loaded.
Pages are not sorted newest first (checked live: dates on one page span years, in no order), so
paging never stops at `fetch_since()`'s date; a job older than it is dropped instead, under its own
reason (_older_than_asked).
"""

import json
import re
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import NO_JOB_LIST, BaseSource
from discovery.browser import fetch_rendered
from discovery.dates import date_value
from discovery.places import _cities, country_name
from discovery.work_mode import LOOSE_REMOTE, wants_remote, work_mode

SOURCE_NAME = "wellfound"
SOURCE_TIER = "experimental"
NEEDS_BROWSER = True

_BASE_URL = "https://wellfound.com"
_PLACE_URL = "https://wellfound.com/role/l/{role}/{place}?page={page}"
_REMOTE_URL = "https://wellfound.com/role/r/{role}?remote=true&page={page}"
_WAIT_SEL = "a[href^='/jobs/']"
# the `page` of the list the site shows for a role or place it does not have: all remote jobs, the place's, the role's
_OTHER_LIST = ('"/seoLanding/remoteSearch"', '"/seoLanding/locationSearch"', '"/seoLanding/roleSearch"')
_JOB_LIST = ('"__NEXT_DATA__"',)


def _slug(text: str) -> str:
    """The site's slug for a role or place: "Scrum Master" -> "scrum-master", "United States" -> "united-states"."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _hire_places(raw: dict) -> list[str]:
    """Where a remote hire may live: the names of the job page's applicantLocationRequirements, else the list's
    acceptedRemoteLocationNames; [] when neither names one (everywhere)."""
    page = raw.get("job_page")
    reqs = page.get("applicantLocationRequirements") if isinstance(page, dict) else None
    reqs = reqs if isinstance(reqs, list) else [reqs]
    return ([r["name"] for r in reqs if isinstance(r, dict) and r.get("name")]
            or raw.get("acceptedRemoteLocationNames") or [])


def _jobs_from_page(html: str, role: str, place: str | None) -> list[dict] | None:
    """Job records from the page's Apollo cache; None when the page has no `__NEXT_DATA__`; [] when the page
    is not the jobs of `role` in `place` (None: its remote jobs), the site having no such role or place."""
    script = BeautifulSoup(html, "lxml").find("script", id="__NEXT_DATA__")
    if not script or not script.string:
        return None
    next_data = json.loads(script.string)
    query = next_data.get("query") or {}
    if query.get("role") != role or query.get("location") != place:
        return []
    cache = (next_data.get("props", {}).get("pageProps", {})
             .get("apolloState", {}).get("data", {}))
    company_of: dict[str, dict] = {}
    for key, entry in cache.items():
        if key.startswith("StartupResult:"):
            for ref in entry.get("highlightedJobListings") or []:
                company_of[ref.get("__ref", "")] = {"name": entry.get("name"), "slug": entry.get("slug")}
    jobs = []
    for key, entry in cache.items():
        if not key.startswith("JobListingSearchResult:"):
            continue
        company = company_of.get(key, {})
        jobs.append({**entry, "_company": company.get("name"), "_company_slug": company.get("slug")})
    return jobs


class WellfoundSource(BaseSource):
    DESCRIPTION_FROM_JSONLD = True
    KEEPS_JOB_PAGE = True

    _since = date.min   # set by fetch() to fetch_since()'s date; date.min lets a direct _older_than_asked call
                        # (no fetch()) through

    def fetch(self, profile: dict) -> list[dict]:
        # Set before the cache check: the cache holds every job the site returned, old ones included
        # (the list is not sorted, so nothing is dropped while paging); the keep filter that drops
        # them by date runs after fetch() returns, cached or not, so it needs this set either way.
        self._since = self.fetch_since()

        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = profile.get("keywords") or []
        if not keywords:
            print(f"  WARN [{SOURCE_NAME}]: profile has no keywords — nothing searched")
            return []

        # (name printed, place slug): the country of each profile city once, then remote (place None)
        countries = list(dict.fromkeys(country_name(city) for city in _cities(profile)))
        places = [(country, _slug(country)) for country in countries]
        if wants_remote(profile):
            places.append(("remote", None))

        records = []
        seen_ids = set()

        def search(what: str, keyword: str, place: str | None, read: list) -> list:
            """Every page of `keyword` in `place` (None: its remote jobs), the search `what`, its new jobs added to
            `read` and `records`; a first page with no job says why (empty_answer); a page with no `__NEXT_DATA__`
            (the site's 404 page, a block) is an error of this search."""
            role = _slug(keyword)
            for page_num in range(1, self.max_pages + 1):
                url = (_PLACE_URL.format(role=role, place=place, page=page_num) if place
                       else _REMOTE_URL.format(role=role, page=page_num))
                with self.site_request(url):
                    html = fetch_rendered(url, wait_for=_WAIT_SEL, timeout=self.timeout_browser * 1000,
                                          wait_until="domcontentloaded")
                jobs = _jobs_from_page(html, role, place)
                if page_num == 1 and not jobs:
                    kind = self.empty_answer(what, html, no_results=_OTHER_LIST, job_list=_JOB_LIST)
                    if kind == NO_JOB_LIST:
                        raise RuntimeError(f"{NO_JOB_LIST}: no __NEXT_DATA__ on page 1 ({url})")
                    if kind is None:   # the role's own page, with no job
                        self.empty_answer(what, {"jobs": jobs}, data_list=("jobs",))
                    break
                if jobs is None:
                    raise RuntimeError(f"no __NEXT_DATA__ on page {page_num} ({url})")
                new = [j for j in jobs if j.get("id") and j["id"] not in seen_ids]
                if not new:
                    break
                seen_ids.update(j["id"] for j in new)
                read.extend(new)
                records.extend(new)
                if self.enough_jobs(records):
                    break
            else:   # the page limit came before the site's last page: the search may have more
                if not self.page_limit_reached:
                    self.mark_page_limit_reached()
            return read

        for keyword in keywords:
            for where, place in places:
                read: list = []
                what = f"'{keyword}' in {where}"
                self.run_search(what, lambda w=what, k=keyword, p=place, r=read: search(w, k, p, r),
                                jobs_of=lambda f: f, read=read)
                if self.enough_jobs(records):
                    break
            if self.enough_jobs(records):
                break

        if not self.page_limit_reached:
            self.mark_fetch_complete()
        self._save_cache(records)
        return records

    def _matches_profile(self, normalized: dict, profile: dict) -> bool:
        """A remote job is judged by the countries it hires in (_hire_places), not by its office: the shared keep
        filter is given "Remote: <those countries>", or "Remote" when it hires everywhere."""
        if normalized.get("remote"):
            allowed = _hire_places(normalized["raw_data"])
            location = "Remote" + (": " + ", ".join(allowed) if allowed else "")
            normalized = {**normalized, "location": location}
        return super()._matches_profile(normalized, profile)

    def _older_than_asked(self, normalized: dict) -> bool:
        """R7: the list is not sorted newest first, so a job older than fetch_since()'s date is dropped per job,
        not by stopping paging."""
        posted = normalized.get("date_posted")
        return bool(posted) and date.fromisoformat(posted) < self._since

    def normalize(self, raw: dict) -> dict:
        title = (raw.get("title") or "").strip()
        job_id = str(raw.get("id", ""))
        slug = raw.get("slug") or ""
        url = f"{_BASE_URL}/jobs/{job_id}-{slug}" if slug else f"{_BASE_URL}/jobs/{job_id}"
        description = raw.get("description") or self._fetch_description(url) or ""
        loose_remote = bool(raw.get("remote")) and (raw.get("remoteConfig") or {}).get("kind") != "REMOTE"
        mode = work_mode(title, description, site_says_remote=bool(raw.get("remote")))
        remote = mode == "remote"
        raw_data = self._with_job_page(raw, url)
        places = raw.get("locationNames") or []
        if remote:
            location = "Remote: " + (", ".join(_hire_places(raw_data)) or "Everywhere")
            if places:
                location += " (" + ", ".join(places) + ")"
        else:
            location = "; ".join(places)
            if location and mode == "hybrid":
                location += " (hybrid)"

        salary_min, salary_max, salary_currency = self._parse_salary_range(raw.get("compensation") or "")

        date_posted = date_value(raw.get("liveStartAt"))

        return {
            "source": SOURCE_NAME,
            "external_id": job_id,
            "title": title,
            "company_name": raw.get("_company") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(title + " " + description),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": [t for t in (raw.get("jobType"), raw.get("primaryRoleTitle"),
                                 "hybrid" if mode == "hybrid" else None,
                                 LOOSE_REMOTE if loose_remote else None) if t],
            "description": self._clean_description(description),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw_data,
        }
