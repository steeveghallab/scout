"""Adzuna — free API key required.

Register at https://developer.adzuna.com to get app_id + app_key.
Set adzuna.app_id and adzuna.app_key in config/secrets.yaml.

Each keyword is searched in each of the profile's cities, on its country's Adzuna edition, within
`nearby_km`; when the profile takes remote jobs, "<keyword> <remote word>" for each remote word of its
languages, over each country of its reach that has an edition and is in `adzuna.remote_countries`, with no
place. Each search reads its pages up to `page_limit` (settings.yaml `adzuna.max_pages`); each page costs one
call. Adzuna's default limits (developer.adzuna.com/docs/terms_of_service): 25/minute, 250/day, 1,000/week,
2,500/month. A run searches the keywords that fit in the day's calls (`keywords_to_search`), chosen by
scripts/run_jobs.py, which records an estimate of each run's calls; scripts/quota_status.py shows usage against
those limits.

Each keyword asks only for jobs published since the day it was last searched in full, that day included
(`max_days_old`, a number of days: developer.adzuna.com/swagger/spec/test2.json); a keyword never searched,
`first_run.days_back` days back. Keywords are searched on different days, so the source's own last-run day
is not used.

Remote / hybrid / on-site comes from the ad's own words (title + description, `work_mode`): a job has
no remote field and the search no remote filter (developer.adzuna.com/swagger/spec/test2.json, `Job`).
A hybrid job is tagged "(hybrid)" on its location and "hybrid" in its tags, kept like an on-site job
(`BaseSource._matches_profile`). The location's display_name has no country ("Ny State Campus, Albany County"): its
country, the first of `area` ("US", "España"), is written after it (`with_country`). A remote job's town is one of
its edition's country, whatever the job's own limit: only its country and its description decide (`_matches_profile`).

An answer with no job says which kind it was (empty_answer): a search's first page with an empty `results` (the
API's answer to no match: {"count": 0, "results": []}), an empty data list; an answer with no `results` list, a page
with no job list, its search not fetched. The API has no "no results" text and no check page; a refused call (a
wrong key, a limit) answers an HTTP error.
"""

import re
import requests
from datetime import date

from discovery.base import NO_JOB_LIST, BaseSource
from discovery.dates import date_value
from discovery.language import profile_languages
from discovery.places import (DEFAULT_NEARBY_KM, city_countries, description_open_to, reach_countries,
                              remote_countries, with_country)
from discovery.work_mode import wants_remote, work_mode

SOURCE_NAME = "adzuna"
SOURCE_TIER = "core"
NEEDS_BROWSER = False

_BASE = "https://api.adzuna.com/v1/api/jobs"
_KEYS_RE = re.compile(r"(app_id|app_key)=[^&\s]+")


def _profile_countries(profile: dict, config: dict) -> list[str]:
    """Codes of the countries the profile's searches cover: its cities' countries, then its reach when it
    takes remote jobs; each once."""
    cities = [cc for _, cc in city_countries(profile)]
    return list(dict.fromkeys(cities + (reach_countries(profile, config) if wants_remote(profile) else [])))


def page_limit(config: dict) -> tuple[int, str]:
    """Pages read per search, and the setting that sets them: settings.yaml `adzuna.max_pages`, or
    `limits.max_pages_per_source` when lower."""
    own, ceiling = config["adzuna"]["max_pages"], config["limits"]["max_pages_per_source"]
    return (own, "adzuna.max_pages") if own <= ceiling else (ceiling, "limits.max_pages_per_source")


def missing_editions(profile: dict, config: dict) -> list[str]:
    """Codes of the profile's countries with no Adzuna edition (config/sources.yaml `adzuna.countries`)."""
    editions = config["sources"][SOURCE_NAME]["countries"]["value"]
    return [cc for cc in _profile_countries(profile, config) if cc not in editions]


def searches(profile: dict, config: dict, keywords: list[str]) -> list[tuple[str, dict]]:
    """(country edition, request parameters) of each search, per keyword of `keywords`: each city of the
    profile within `nearby_km` of it, on its country's edition; when the profile takes remote jobs,
    "<keyword> <remote word>" (settings.yaml `adzuna.remote_words` of the profile's languages) over each country
    of its reach that has an edition and is in `adzuna.remote_countries`."""
    editions = config["sources"][SOURCE_NAME]["countries"]["value"]
    words_of = config["adzuna"]["remote_words"]
    remote_countries = config["adzuna"]["remote_countries"]
    radius = profile.get("nearby_km") or DEFAULT_NEARBY_KM
    cities = [(city, cc) for city, cc in city_countries(profile) if cc in editions]
    reach = [cc for cc in reach_countries(profile, config) if cc in editions and cc in remote_countries] \
        if wants_remote(profile) else []
    words = [word for language in profile_languages(profile) for word in words_of.get(language, [])] if reach else []
    found = []
    for keyword in keywords:
        found += [(cc.lower(), {"what": keyword, "where": city, "distance": radius}) for city, cc in cities]
        found += [(cc.lower(), {"what": f"{keyword} {word}"}) for cc in reach for word in words]
    return found


def keyword_calls(profile: dict, config: dict) -> int:
    """Calls one keyword costs: its searches, `page_limit` pages each."""
    return len(searches(profile, config, ["keyword"])) * page_limit(config)[0]


def keywords_to_search(profile: dict, config: dict, searched: dict[str, str], calls_today: int, today: str) -> list[str]:
    """The profile's keywords a run searches on `today`: never searched first, then searched longest ago
    (`searched`: keyword -> day), ties in the profile's order; as many as fit in the profile's share of the
    day (its `adzuna_daily_calls`, less the calls of its keywords searched today) and in what every profile
    has left of `adzuna.daily_calls` (`calls_today`: every profile's calls today)."""
    cost = keyword_calls(profile, config)
    keywords = list(dict.fromkeys(profile.get("keywords") or []))
    if not cost:
        return []
    used = cost * sum(1 for keyword in keywords if searched.get(keyword) == today)
    left = min(profile.get("adzuna_daily_calls", 0) - used, config["adzuna"]["daily_calls"] - calls_today)
    order = sorted(keywords, key=lambda keyword: (keyword in searched, searched.get(keyword, "")))
    return order[:max(left, 0) // cost]


class AdzunaSource(BaseSource):
    # The keywords this run searches (keywords_to_search), each with the day it was last searched in full
    # (None: never), set by scripts/run_jobs.py.
    keywords_today: dict[str, str | None] = {}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        adzuna = self.config["adzuna"]
        app_id = adzuna.get("app_id", "")
        app_key = adzuna.get("app_key", "")
        if not app_id or not app_key:
            return self.not_run("key missing: adzuna.app_id and adzuna.app_key in config/secrets.yaml "
                                "(free at developer.adzuna.com)")

        for cc in missing_editions(profile, self.config):
            print(f"  WARN [adzuna]: no Adzuna edition for {cc} — its searches are not run")

        pages = page_limit(self.config)

        records: list[dict] = []
        seen_ids: set[str] = set()

        # A search that fails is printed and listed as not fetched (run_search), the jobs of its pages read
        # kept: the other searches still run, and the fetch is not cached.
        for keyword, last_searched in self.keywords_today.items():
            max_days_old = self.days_since(keyword, date.fromisoformat(last_searched) if last_searched else None)
            for country, search in searches(profile, self.config, [keyword]):
                search = {**search, "max_days_old": max_days_old}
                what = f"{search['what']!r} in {search.get('where', 'the whole country')} ({country})"
                read: list[dict] = []
                self.run_search(what, lambda: self._search(what, country, search, app_id, app_key, pages, seen_ids, read),
                                jobs_of=lambda found: found, read=read)
                records.extend(read)

        self._save_cache(records)
        return records

    def _search(self, what: str, country: str, search: dict, app_id: str, app_key: str, pages: tuple[int, str],
                seen_ids: set, read: list) -> list[dict]:
        """The pages of one search up to `pages` (page_limit), their new jobs added to `read`; a last page read
        full marks the page limit reached. Each call waits through site_request (sources.yaml `wait_seconds`,
        Adzuna's 25/minute) and ends within the search's time left (search_timeout). An error is raised with
        the app_id and app_key taken out of its text (the request's URL holds them)."""
        for page in range(1, pages[0] + 1):
            url = f"{_BASE}/{country}/search/{page}"
            try:
                with self.site_request(url):
                    resp = requests.get(
                        url,
                        params={
                            "app_id": app_id,
                            "app_key": app_key,
                            "results_per_page": 50,
                            **search,
                            "sort_by": "date",
                        },
                        headers={"Accept": "application/json"},
                        timeout=self.search_timeout(self.timeout_api),
                    )
                resp.raise_for_status()
            except requests.RequestException as exc:
                raise requests.RequestException(_KEYS_RE.sub(r"\1=<hidden>", str(exc))) from None
            answer = resp.json()
            # A first page with no job: its answer's kind is said; an answer with no job list is not fetched.
            kind = (self.empty_answer(what, answer, data_list=("results",)) if page == 1
                    else None if isinstance(answer.get("results"), list) else NO_JOB_LIST)
            if kind == NO_JOB_LIST:
                raise ValueError(NO_JOB_LIST)
            batch = answer["results"]
            new = [r for r in batch if str(r.get("id", "")) not in seen_ids]
            seen_ids.update(str(r.get("id", "")) for r in new)
            for r in new:
                r["_country"] = country
            read.extend(new)
            if len(batch) < 50:
                return read
        self.mark_page_limit_reached(what, *reversed(pages))
        return read

    def _matches_profile(self, normalized: dict, profile: dict) -> bool:
        """A remote job's town is one of its edition's country, whatever the job's own limit ("Marketing Operations
        Project Manager (Remote, La Paz)", open to Latin America or South Africa: "Asturias"): only its country
        (location.area[0]) is read, then its description's limits ("must live in the US")."""
        if not normalized.get("remote"):
            return super()._matches_profile(normalized, profile)
        area = ((normalized.get("raw_data") or {}).get("location") or {}).get("area")
        job = {**normalized, "location": area[0] if area else normalized.get("location")}
        return super()._matches_profile(job, profile) and description_open_to(
            normalized.get("description"), profile, remote_countries(profile, self.config)) is not False

    def normalize(self, raw: dict) -> dict:
        company = raw.get("company") or {}
        location = raw.get("location") or {}
        category = raw.get("category") or {}

        salary_min = raw.get("salary_min")
        salary_max = raw.get("salary_max")
        # Adzuna predicts salary when not stated — keep the values but they may be estimates
        try:
            salary_min = float(salary_min) if salary_min is not None else None
            salary_max = float(salary_max) if salary_max is not None else None
        except (ValueError, TypeError):
            salary_min = salary_max = None

        location_str = with_country(location.get("display_name", ""), (location.get("area") or [None])[0]) or ""
        mode = work_mode(raw.get("title", ""), raw.get("description") or "")
        if mode == "hybrid" and location_str:
            location_str += " (hybrid)"

        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("title", ""),
            "company_name": company.get("display_name", ""),
            "company_domain": None,
            "url": raw.get("redirect_url", ""),
            "location": location_str,
            "remote": mode == "remote",
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": None,  # Adzuna doesn't expose currency in search results
            "posting_language": self._detect_language(raw.get("title", "") + " " + (raw.get("description") or "")),
            "date_posted": date_value(raw.get("created")),
            "date_found": date.today().isoformat(),
            "tags": [t for t in (category.get("label"), "hybrid" if mode == "hybrid" else None) if t],
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
