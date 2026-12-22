"""linkedin — LinkedIn's job search, read through an Apify actor (no login, no cookies).

The route every source through Apify shares (key, use_apify, keywords of the day, runs, spend): discovery/apify.py.
One search per keyword and per profile city; when the profile's locations include `Remote`, one more search per
keyword: "<keyword> remote" in the profile's country (the last part of its first city), then in each of its
`remote_countries` (places.py). The actor's own remote setting is ignored by LinkedIn (a "remote" search in Spain
returned on-site jobs, checked live), so remote comes from `work_mode()` on the ad, which the actor returns whole.
The actor offers no radius: LinkedIn's default one applies, and the keep filter drops a job beyond `nearby_km`.
Each search asks for jobs published since the start of the last complete run's day (fetch_since), through LinkedIn's
own filter `f_TPR` (seconds back from now; the actor's `datePosted` offers only 1, 7 or 30 days) passed as a `urlParam`:
with no filter LinkedIn returns jobs of any age (one of 5 months on a first run, checked live). LinkedIn still sends
older jobs (one of 3 weeks on a 7-day search, checked live): a job dated before fetch_since() is dropped
(_older_than_asked). It returns at most `apify_jobs_per_search` jobs, in LinkedIn's order, not
by date (checked live): a search returning that many marks the limit reached. The actor bills $0.001 per run and $0.0004
per job returned (free plan). A search whose run does not succeed is listed not fetched with its status.
"""

from datetime import date

from discovery import apify
from discovery.dates import date_value
from discovery.places import country_name, remote_countries
from discovery.work_mode import wants_remote, work_mode

SOURCE_NAME = "linkedin"
SOURCE_TIER = "experimental"
NEEDS_BROWSER = False

# The actor's pay period at the end of a salary ("$250,000.00/yr - $800,000.00/yr")
_PERIODS = {"yr": "year", "mo": "month", "wk": "week", "hr": "hour"}


def _searches(profile: dict, config: dict, keyword: str) -> list[tuple[str, str]]:
    """(search term, place) of each search one keyword gets: each city of the profile, then "<keyword> remote" in
    its country and each of its remote_countries when it takes remote jobs."""
    cities = [loc for loc in profile.get("locations") or [] if loc.strip().lower() != "remote"]
    searches = [(keyword, city) for city in cities]
    if wants_remote(profile):
        country = [country_name(cities[0])] if cities else []
        searches += [(f"{keyword} remote", place) for place in [*country, *remote_countries(profile, config)]]
    return searches


class LinkedInSource(apify.ApifySource):
    ACTOR_ID = "valig~linkedin-jobs-scraper"
    RUN_PRICE = 0.001    # free plan, per run (apify.com/valig/linkedin-jobs-scraper)
    JOB_PRICE = 0.0004   # free plan, per job returned
    SETTINGS = "linkedin"
    ACTOR_TIMEOUT = 90

    _since = date.min   # set by fetch() to fetch_since()'s date; date.min lets a direct _older_than_asked call
                        # (no fetch()) through

    @classmethod
    def searches_per_keyword(cls, profile: dict, config: dict) -> int:
        return len(_searches(profile, config, ""))

    def fetch(self, profile: dict) -> list[dict]:
        # Set before the cache check: _older_than_asked drops a job dated before it, cached or not.
        self._since = self.fetch_since()
        cached = self._load_cache()
        if cached is not None:
            return cached
        api_key = self.apify_key(profile)
        if not api_key:
            return []
        keywords = self.keywords_of_run(profile)
        if not keywords:
            return self.not_run("keywords missing: the profile has no keywords")
        if not _searches(profile, self.config, ""):
            return self.not_run("city missing: the profile has no city and takes no remote job")

        per_search = int(self.setting(profile, self.config, "apify_jobs_per_search"))
        window = f"r{self.seconds_since()}"   # R7: since the start of the last complete run's day
        runs: list[tuple[str, int]] = []   # (run id, jobs it returned) of each Apify run
        seen: set = set()
        records: list[dict] = []
        for keyword in keywords:
            for term, place in _searches(profile, self.config, keyword):
                read: list[dict] = []
                what = f"'{term}' in {place}"
                found = self.run_search(
                    what, lambda: self._search(what, keyword, term, place, window, per_search, api_key, seen, runs,
                                               read),
                    jobs_of=lambda f: f, read=read)
                records += found or []

        self.record_apify_spend(api_key, runs)
        self.mark_fetch_complete()   # every search answered: the last-run day may move forward
        if self.fetch_completed:
            self._save_cache(records)
        return records

    def _search(self, what: str, keyword: str, term: str, place: str, window: str, per_search: int, api_key: str,
                seen: set, runs: list, read: list) -> list[dict]:
        """One search: its jobs not in `seen`, each with its search (`search`: keyword, term, place), added to
        `read`. A run that did not succeed raises with its jobs kept in `read`."""
        payload = {"keywords": term, "location": place, "urlParam": [{"key": "f_TPR", "value": window}],
                   "limit": per_search}
        run, batch, _ = self.apify_run(what, payload, api_key, runs)
        for record in batch:
            if record.get("id") and record["id"] not in seen:
                seen.add(record["id"])
                record["search"] = {"keyword": keyword, "term": term, "place": place}
                read.append(record)
        if run.get("status") != "SUCCEEDED":
            raise RuntimeError(f"run {run.get('status')}: {run.get('statusMessage') or ''}")
        if not batch:
            self.empty_answer(what, batch, data_list=())
        elif len(batch) >= per_search:   # not by date: the cap may have cut off jobs of the period
            self.mark_page_limit_reached(what, setting="apify_jobs_per_search", pages=per_search)
        return read

    def _older_than_asked(self, normalized: dict) -> bool:
        """R7: LinkedIn sends jobs older than f_TPR asks (checked live), so a job dated before fetch_since()'s date is
        dropped."""
        posted = normalized.get("date_posted")
        return bool(posted) and date.fromisoformat(posted) < self._since

    def normalize(self, raw: dict) -> dict:
        job_id = str(raw.get("id") or "")
        title = raw.get("title") or ""
        location = raw.get("location") or ""
        description = self._clean_description(raw.get("descriptionHtml") or raw.get("description") or "")
        mode = work_mode(title, description or "")
        if mode == "hybrid" and location:
            location += " (hybrid)"
        # The actor's salary text: yearly pay in the salary fields, any other period as a tag
        pay = raw.get("salary") or ""
        low, high, currency = self._parse_salary_range(pay)
        period = pay.rsplit("/", 1)[-1].strip().lower() if "/" in pay else ""
        salary_min, salary_max, salary_currency, salary_tag = self._salary_by_period(
            {"min": low, "max": high, "currency": currency, "unit": _PERIODS.get(period, period)})

        return {
            "source": SOURCE_NAME,
            "external_id": job_id,
            "title": title,
            "company_name": raw.get("companyName") or "",
            "company_domain": None,
            "url": f"https://www.linkedin.com/jobs/view/{job_id}/" if job_id else raw.get("url") or "",
            "location": location,
            "remote": mode == "remote",
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(title),
            "date_posted": date_value(raw.get("postedDate")),
            "date_found": date.today().isoformat(),
            "tags": ([mode] if mode else []) + ([salary_tag] if salary_tag else []),
            "description": description,
            "apply_url": raw.get("applyUrl") or None,
            "contact_email": None,
            "contact_name": raw.get("recruiterName") or None,
            "contact_phone": None,
            "raw_data": raw,
        }
