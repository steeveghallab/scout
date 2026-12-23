"""indeed_es — JobSpy-based fetcher for Indeed Spain. No browser required.

One search per profile keyword, written in quotes so Indeed matches the words in the ad's text (a
job found by several keywords is kept once). Ads written only in Catalan are not matched by the
Spanish keywords. Per keyword: one search per profile city (Indeed answers with the city's whole
area, nearby towns included; the radius makes no difference) and, when the profile's `locations`
holds "Remote", one search with no place: all of Indeed Spain, where the remote jobs are, then the same
search on the Indeed site of each of the profile's `remote_countries` (places.py). A job only the searches with
no place found is kept only when remote: those searches also return on-site jobs anywhere in the country; each
job's raw data names the city of each search that found it (`scout_found_in`, null for no place). The city searches'
Indeed country site is the one country of `countries` in config/sources.yaml. A country with no Indeed
site in JobSpy is printed and listed as not fetched.
Jobs since the profile's last complete run, that day included (`days_since`, sent in hours), remote or
not, asked newest first, in pieces of at most `whole_list_hours` (config/sources.yaml): Indeed leaves
jobs out of a list of a longer window. It also leaves jobs out of a list of `whole_list_results` results
or more, so such a piece is asked again in two halves, until each half is smaller. Each of JobSpy's
requests to Indeed waits for it as `site_wait_seconds` says (site_request). One keyword in one place is
one search (run_search): a search over `limits.stop_search_after_seconds` stops at its next request,
its jobs dropped; a JobSpy error stops it, the jobs of its pieces read kept; either is printed, and the
next search runs. The fetch is complete when every search ran to its end: not after a stopped search,
at the page limit, or when one hour alone is still too large. Work mode from the ad's own words (`discovery/work_mode.py`) — full remote →
`remote: True`; hybrid work or a split of office and home days → tag "hybrid", "(hybrid)" after the location, `remote: False`, kept
like an on-site job; else Indeed's own remote flag (JobSpy's `is_remote`: the attribute "Teletrabajo", also on
part-time and optional telework, tag LOOSE_REMOTE).
A search with no job says its kind (empty_answer): Indeed's answer to a search with no match is an empty
job list ({"data":{"jobSearch":{"results":[]}}}), with no "no results" text; an answer that is no data,
or data with no job list, is a page with no job list, its search not fetched.
"""

import math
from datetime import date
from urllib.parse import urlsplit

from discovery.base import BaseSource
from discovery.broken_text import repair_texts
from discovery.dates import date_value
from discovery.places import city_name, remote_country_codes, remote_only
from discovery.work_mode import LOOSE_REMOTE, wants_remote, work_mode

SOURCE_NAME = "indeed_es"
SOURCE_TIER = "experimental"
NEEDS_BROWSER = False

# Where Indeed's answer holds its job list
_JOB_LIST = ("data", "jobSearch", "results")

# Key of a job's raw data: the city of each search that found it, None for a search with no place
_FOUND_IN = "scout_found_in"

# JobSpy's pay interval → the period of _salary_by_period
_PAY_PERIOD = {"yearly": "year", "monthly": "month", "weekly": "week", "daily": "day", "hourly": "hour"}


class IndeedEsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        from jobspy import scrape_jobs
        from jobspy.indeed import jobs_per_page

        keywords = profile.get("keywords") or []
        if not keywords:
            return self.not_run("keywords missing: the profile has no keywords")

        codes = self.config["sources"][SOURCE_NAME]["countries"]["value"]
        country = _indeed_country(codes[0]) if len(codes) == 1 else None
        if country is None:
            return self.not_run(f"country missing: config/sources.yaml countries needs one Indeed country, got {codes}")

        # One search per profile city (Indeed returns the city's whole area, nearby towns included)
        # and, when the profile takes remote jobs, one with no place: all of the country, then all of
        # each country of the profile's remote_countries.
        locations = profile.get("locations") or []
        searches = [(city_name(loc), country) for loc in locations if loc.lower() != "remote"]
        if wants_remote(profile):
            searches.append((None, country))
            for code in remote_country_codes(profile, self.config):
                other = _indeed_country(code)
                if other is None:
                    print(f"  WARN [{SOURCE_NAME}]: no Indeed site for {code} in JobSpy — its remote jobs are not searched")
                    self.search_not_fetched(f"remote jobs in {code}", "no Indeed site in JobSpy")
                elif other != country:
                    searches.append((None, other))

        import jobspy

        hours_old = self.days_since() * 24   # Indeed takes any number of hours
        facts = self.config["sources"][SOURCE_NAME]
        whole, whole_hours = facts["whole_list_results"]["value"], facts["whole_list_hours"]["value"]
        raw_list = []
        seen = {}   # id → record of the earlier searches
        plain = jobspy.Indeed
        jobspy.Indeed = scraper = _newest_first(plain, self)   # this fetch only: scrape_jobs builds it from jobspy.Indeed

        def search(keyword: str, place: str | None, site: str, where: str, read: list) -> list[dict]:
            """One keyword in one place: its jobs not in `seen`, added to `read` piece by piece; `place` added to
            the found in of a job in `seen`. A JobSpy error raises (run_search lists the search as not fetched,
            the jobs of the pieces read kept)."""
            here = set()
            what, results = f"'{keyword}' in {where}", 0
            # Pieces of the search's window, in hours back from now (end 0 = up to now), of at most
            # `whole_hours`. Indeed leaves jobs out of a list of `whole` results or more, so such a
            # piece is asked again in two halves; its jobs are kept too.
            pieces = [(min(end + whole_hours, hours_old), end) for end in range(0, hours_old, whole_hours)]
            while pieces:
                start, end = pieces.pop()
                scraper.end, scraper.results, scraper.failure, scraper.answer = end, 0, None, None
                df = scrape_jobs(
                    site_name=["indeed"],
                    # In quotes Indeed matches the words in the ad's text; without quotes it
                    # returns only its own job category for those words (far fewer jobs).
                    search_term=f'"{keyword}"',
                    location=place,
                    country_indeed=site,
                    # Every page up to the page limit, at JobSpy's Indeed page size; no total cap
                    results_wanted=self.max_pages * jobs_per_page,
                    hours_old=start,
                )
                if scraper.failure:   # JobSpy only logs it and returns the pages read
                    if scraper.answer is not None:
                        self.empty_answer(what, scraper.answer, job_list=("jobSearch",), data_list=_JOB_LIST)
                    raise RuntimeError(scraper.failure)
                results += scraper.results
                if scraper.results >= whole:
                    if start - end > 1:
                        mid = (start + end) // 2
                        pieces += [(start, mid), (mid, end)]
                    else:
                        self.search_not_fetched(what,
                                                f"Indeed sent {scraper.results} results for one hour, more than it sends whole")
                if len(df) >= self.max_pages * jobs_per_page and not self.page_limit_reached:
                    self.mark_page_limit_reached()   # JobSpy stopped at results_wanted: more jobs may exist
                for r in df.to_dict("records"):
                    rec = _sanitize(r)
                    key = rec.get("id") or rec.get("job_url")
                    if key in seen and place not in seen[key][_FOUND_IN]:
                        seen[key][_FOUND_IN].append(place)
                    if key in seen or key in here:
                        continue
                    here.add(key)
                    rec[_FOUND_IN] = [place]
                    read.append(rec)
            if not results and scraper.answer is not None:   # each answer held an empty job list
                self.empty_answer(what, scraper.answer, data_list=_JOB_LIST)
            return read

        try:
            for keyword in keywords:
                for place, site in searches:
                    where = place or f"all of {site}"
                    # One keyword in one place is one search (run_search): one over its time limit or failed is
                    # printed and listed as not fetched, the next one runs; the fetch is neither complete nor cached.
                    read = []
                    found = self.run_search(f"'{keyword}' in {where}",
                                            lambda: search(keyword, place, site, where, read), jobs_of=lambda f: f, read=read)
                    for rec in found or []:
                        seen[rec.get("id") or rec.get("job_url")] = rec
                        raw_list.append(rec)
        finally:
            jobspy.Indeed = plain

        if not self.page_limit_reached:
            self.mark_fetch_complete()   # not when a search was not fetched (search_not_fetched)
        self._save_cache(raw_list)
        return raw_list

    def _matches_profile(self, normalized: dict, profile: dict) -> bool:
        """BaseSource's keep filter; a job only the searches with no place found (all of a country, for its remote
        jobs) is kept only when remote."""
        found_in = (normalized.get("raw_data") or {}).get(_FOUND_IN)
        remote = normalized.get("remote") or remote_only(normalized.get("location"))
        if found_in and not any(found_in) and not remote:
            return False
        return super()._matches_profile(normalized, profile)

    def normalize(self, raw: dict) -> dict:
        from jobspy.model import Location

        # Indeed sends some jobs with broken accents
        title, company, desc_raw = repair_texts(*(raw.get(k) or "" for k in ("title", "company", "description")))
        url = raw.get("job_url") or ""
        site = _indeed_site_of(url)
        # A job Indeed gives no place: the country of the Indeed site it was found on, as JobSpy writes it.
        location = raw.get("location") or (Location(country=site).display_location() if site else "")
        # Spanish only for a job of the Indeed site of config/sources.yaml countries; another Indeed
        # site's job has the language run() detects, or none.
        home = site is not None and site.indeed_domain_value[1] == str(self.config["sources"][SOURCE_NAME]["countries"]["value"][0]).upper()

        salary_min, salary_max, salary_currency, salary_tag = self._salary_by_period(
            {"min": raw.get("min_amount"), "max": raw.get("max_amount"), "currency": raw.get("currency"),
             "unit": _PAY_PERIOD.get(raw.get("interval"))})

        date_posted = date_value(raw.get("date_posted"))

        description = self._clean_description(desc_raw) if desc_raw else self._fetch_description(url)

        contact_email = _first_email(raw.get("emails"))

        mode = work_mode(title, desc_raw, bool(raw.get("is_remote")))
        remote = mode == "remote"
        if mode == "hybrid":
            location += " (hybrid)"

        return {
            "source": SOURCE_NAME,
            "external_id": url,
            "title": title,
            "company_name": company,
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "es" if home else None,
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": [t for t in (mode, salary_tag, LOOSE_REMOTE if raw.get("is_remote") else None) if t],
            "description": description,
            "apply_url": url,
            "contact_email": contact_email,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }


def _newest_first(indeed, source: BaseSource):
    """JobSpy's Indeed scraper (`indeed`) changed to ask Indeed newest first for the jobs from
    `hours_old` to `end` hours back (end 0 = up to now): JobSpy asks by relevance, from a start only.
    Each request waits for Indeed as `source`'s wait_for_site says, so a search over its time limit stops
    there (run_search), and its end is the source's request_ended.
    Sets `results` to the number of results Indeed sent, `answer` to Indeed's last answer (its data, or
    its text when it is no data), and `failure` to the answer JobSpy only logged (not 200, no jobSearch).
    Raises when JobSpy's request no longer holds the text it changes."""
    class NewestFirst(indeed):
        end = 0
        results = 0
        failure = None
        answer = None

        def _build_query(self, filters, cursor):
            query = super()._build_query(filters, cursor)
            if "sort: RELEVANCE" not in query:
                # Raised inside JobSpy's page loop, which only logs it: kept as the failure too
                NewestFirst.failure = "JobSpy's Indeed request has no 'sort: RELEVANCE' to change"
                raise RuntimeError(NewestFirst.failure)
            return query.replace("sort: RELEVANCE", "sort: DATE")

        def _build_filters(self):
            filters = super()._build_filters()
            start = f'start: "{self.scraper_input.hours_old}h"'
            if start not in filters:
                raise RuntimeError(f"JobSpy's Indeed request has no '{start}' to change")
            return filters.replace(start, f'{start}, end: "{NewestFirst.end}h"') if NewestFirst.end else filters

        def scrape(self, scraper_input):
            post = self.session.post

            def counted(url, *args, **kwargs):
                with source.site_request(url):
                    answer = post(url, *args, **kwargs)
                try:
                    NewestFirst.answer = answer.json()
                except ValueError:
                    NewestFirst.answer = answer.text
                data = NewestFirst.answer if isinstance(NewestFirst.answer, dict) else {}
                search = (data.get("data") or {}).get("jobSearch") if answer.status_code == 200 else None
                if search:
                    NewestFirst.results += len(search["results"])
                else:
                    NewestFirst.failure = f"Indeed answered {answer.status_code} with no job list"
                return answer

            self.session.post = counted
            return super().scrape(scraper_input)

    return NewestFirst


def _indeed_country(code: str) -> str | None:
    """JobSpy's name of the Indeed site of a country code, matched to Indeed's own country code
    (ES → "spain", GB → "uk"); None when JobSpy has none."""
    from jobspy.model import Country

    names = {c.indeed_domain_value[1]: c.value[0].split(",")[0] for c in Country}
    return names.get(str(code).upper())


def _indeed_site_of(url: str):
    """JobSpy's Indeed site (a `Country`) of a job link, read from its host (be.indeed.com → BELGIUM,
    www.indeed.com → USA); None for an address that is no Indeed site of JobSpy."""
    from jobspy.model import Country

    host = urlsplit(url).hostname or ""
    if not host.endswith(".indeed.com"):
        return None
    sub = host.removesuffix(".indeed.com")
    return next((c for c in Country if c.indeed_domain_value[0] == sub and c.indeed_domain_value[1] != "WWW"), None)


def _sanitize(record: dict) -> dict:
    """Replace pandas NaN with None in a DataFrame record dict."""
    return {k: None if isinstance(v, float) and math.isnan(v) else v for k, v in record.items()}


def _first_email(emails) -> str | None:
    if not emails:
        return None
    try:
        lst = list(emails)
        return lst[0] if lst else None
    except TypeError:
        return None
