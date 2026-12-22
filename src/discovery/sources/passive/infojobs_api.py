"""InfoJobs — Spain's largest job board, read through an Apify actor.

The route every source through Apify shares (key, use_apify, keywords of the day, runs, spend): discovery/apify.py.
Spends Apify credit (free plan: $5/month, no card, runs are blocked when it is used up). Each keyword is searched in
every InfoJobs province holding a town within the profile's `nearby_km` of one of its cities, and, when the profile's
locations include Remote, once in all of Spain for fully remote jobs (the actor's `teleworking` "remote-only"). Each search returns at most
`apify_jobs_per_search` jobs (a free Apify account: 100 at most). The spend is each run's own `usageTotalUsd`: the actor
bills $0.001 per run and $0.0008 per job returned. The actor reaches InfoJobs through its own residential proxy. A
request it could not complete still ends the run SUCCEEDED, "Run finished.", with the jobs it read; only the run's log
counts it, on its closing line ("DONE | listings=1 details=9/10 (failed=1, …) orgs=0 (failed=0)"). So each run is
started, waited for, its jobs and its log read; a search whose log has no DONE line or counts a failed request is run
once more, then listed as not fetched with that line.

An answer with no job says which kind it was (empty_answer): a run with no job whose log says InfoJobs found none
("api search page 1/1 -> 0 vacancy links (totalResults=0, …)"), the site's own "no results"; a run with no job and no
such line, an empty data list; an answer with no job list, a page with no job list, its search not fetched. A check or
refusal page is the actor's to get past: a request it could not complete is counted failed in its log (above).

A keyword is one search (run_search): a search over `limits.stop_search_after_seconds` (the Apify call cut at the time
left) or failed is printed and listed as not fetched, the next search runs, and the fetch is neither complete nor cached.

Work mode: `work_mode()` on the title and the ad, the job's work-mode setting (one per job, checked on the site:
"Solo teletrabajo", "Híbrido", "Presencial") as the site's word (_SETTINGS). "Teletrabajo posible" is the site saying
remote, tagged LOOSE_REMOTE. A hybrid job is tagged "(hybrid)" on the location and "hybrid" in the tags,
kept like an on-site job (`BaseSource._matches_profile`). An on-site job is tagged ONSITE.
"""

import re
from datetime import date

from discovery import apify
from discovery.dates import date_value
from discovery.places import DEFAULT_NEARBY_KM, provinces_within_reach
from discovery.work_mode import LOOSE_REMOTE, ONSITE, wants_remote, work_mode

SOURCE_NAME = "infojobs_api"
SOURCE_TIER = "best_effort"
NEEDS_BROWSER = False

# The actor's closing log line, and a failed request it counts there
_LOG_DONE = re.compile(r"DONE \|.*")
_LOG_FAILED = re.compile(r"failed=[1-9]")
_LOG_NO_RESULTS = "totalResults=0,"   # the actor's search line when InfoJobs found no job
_LOG_PLACE = re.compile(r"detail #(\d+) OK: (.*)")   # a job page read: its place in InfoJobs's list, "title (company) | …"
# InfoJobs offers only these "published within" windows (days: the actor's value), else ANY
_WINDOWS = {1: "last-24-hours", 7: "last-7-days", 15: "last-15-days"}
# The actor's own province values
_PROVINCES = {"Madrid": "madrid", "Barcelona": "barcelona", "Valencia/València": "valencia-valencia",
              "Islas Baleares/Illes Balears": "illes-balears", "Málaga": "malaga", "Zaragoza": "zaragoza",
              "Sevilla": "sevilla", "Alicante/Alacant": "alicante-alacant", "A Coruña": "a-coruna",
              "Vizcaya/Bizkaia": "vizcaya-bizkaia", "Girona": "girona", "Las Palmas": "las-palmas", "Murcia": "murcia",
              "Tarragona": "tarragona", "Santa Cruz de Tenerife": "santa-cruz-de-tenerife", "Pontevedra": "pontevedra",
              "Navarra": "navarra", "Guipúzcoa/Gipuzkoa": "guipuzcoa-gipuzkoa", "Asturias": "asturias",
              "Valladolid": "valladolid", "Lleida": "lleida", "Toledo": "toledo", "Cádiz": "cadiz",
              "Castellón/Castelló": "castellon-castello", "Álava/Araba": "alava-araba", "Cantabria": "cantabria",
              "Burgos": "burgos", "Córdoba": "cordoba", "La Rioja": "la-rioja", "León": "leon",
              "Guadalajara": "guadalajara", "Granada": "granada", "Almería": "almeria", "Badajoz": "badajoz",
              "Salamanca": "salamanca", "Huesca": "huesca", "Lugo": "lugo", "Albacete": "albacete", "Huelva": "huelva",
              "Ciudad Real": "ciudad-real", "Jaén": "jaen", "Cáceres": "caceres", "Ourense": "ourense",
              "Palencia": "palencia", "Segovia": "segovia", "Cuenca": "cuenca", "Teruel": "teruel", "Zamora": "zamora",
              "Ávila": "avila", "Soria": "soria", "Melilla": "melilla", "Ceuta": "ceuta"}
_FULLY_REMOTE = "remote-only"   # the actor's `teleworking` value "Remote only"
# What each work-mode setting of a job says: remote, hybrid, on-site, or remote also set on other jobs (loose)
_SETTINGS = {"Solo teletrabajo": "remote", "Híbrido": "hybrid", "Teletrabajo parcial": "hybrid",
             "Presencial": "onsite", "Teletrabajo posible": "loose", "Teletrabajo": "loose"}


def _work_mode(setting: str, title: str, description: str) -> tuple[str | None, bool]:
    """('remote', 'hybrid', 'onsite' or None; True when the setting is loose): `work_mode()` on the title and the ad,
    the setting (_SETTINGS) as the site's word; a hybrid or on-site setting decides when the ad says nothing clear."""
    said = _SETTINGS.get(setting)
    mode = work_mode(title, description, site_says_remote=said in ("remote", "loose")) or (
        said if said in ("hybrid", "onsite") else None)
    return mode, said == "loose"


def apify_searches(profile: dict) -> list[tuple[str | None, str, str | None]]:
    """(province id, its name, workplace) of each search one keyword gets: each InfoJobs province within reach
    of a city of the profile, then fully remote in all of Spain when the profile takes remote jobs."""
    names = {pid: title.split("/") for title, pid in _PROVINCES.items()}
    searches = [(pid, names[pid][0], None) for pid in provinces_within_reach(profile, names, "ES")]
    if wants_remote(profile):
        searches.append((None, "", _FULLY_REMOTE))
    return searches


class InfoJobsApiSource(apify.ApifySource):
    ACTOR_ID = "memo23~infojobs-scraper"
    RUN_PRICE = 0.001    # free plan, per run of up to 1 GB (apify.com/memo23/infojobs-scraper)
    JOB_PRICE = 0.0008   # free plan, per job returned, without its paid options
    SETTINGS = "infojobs"
    ACTOR_TIMEOUT = 90

    @classmethod
    def searches_per_keyword(cls, profile: dict, config: dict) -> int:
        return len(apify_searches(profile))

    # ── fetch ─────────────────────────────────────────────────────────────

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = self._fetch_apify(profile)
        if self.fetch_completed:
            self._save_cache(records)
        return records

    def _fetch_apify(self, profile: dict) -> list[dict]:
        api_key = self.apify_key(profile)
        if not api_key:
            return []
        # Apify bills per job returned, so each search is capped at `apify_jobs_per_search`.
        per_search = int(self.setting(profile, self.config, "apify_jobs_per_search"))
        keywords = self.keywords_of_run(profile)
        if not keywords:
            return self.not_run("keywords missing: the profile has no keywords")
        searches = apify_searches(profile)
        provinces = [pid for pid, _, workplace in searches if not workplace]
        cities = [loc for loc in (profile.get("locations") or []) if loc.lower() != "remote"]
        if cities and not provinces:
            print(f"  WARN [infojobs_api]: no InfoJobs province within {profile.get('nearby_km', DEFAULT_NEARBY_KM)}"
                  f" km of {'; '.join(cities)} — no on-site search")
        if not searches:
            return self.not_run("city missing: the profile has no city in Spain and takes no remote job")

        since = self.fetch_since().isoformat()   # R7: jobs since the last complete run (first run: one month back)
        days = self.pick_window(_WINDOWS)
        window = _WINDOWS.get(days, "")
        window_start = self.window_start(days)
        print(f"  [infojobs_api] window {window or 'ANY'}, provinces {', '.join(provinces) or 'none'}"
              f"{', fully remote in all of Spain' if wants_remote(profile) else ''}")

        runs: list[tuple[str, int]] = []   # (run id, jobs it returned) of each Apify run
        seen_ids: set = set()
        all_records: list = []
        for kw in keywords:
            for province, place, workplace in searches:
                read: list[dict] = []
                what = f"'{kw}' {f'in {place}' if province else 'fully remote'}"
                found = self.run_search(
                    what,
                    lambda: self._apify_search(what, kw, per_search, window, window_start, province, place, workplace,
                                               since, api_key, seen_ids, runs, read),
                    jobs_of=lambda f: f, read=read)
                all_records += found or []

        self.record_apify_spend(api_key, runs)
        self.mark_fetch_complete()   # every search answered: the last-run day may move forward
        return all_records

    def _apify_search(self, what: str, kw: str, per_search: int, window: str, window_start: str | None,
                      province: str | None, place: str, workplace: str | None, since: str, api_key: str,
                      seen_ids: set, runs: list, read: list) -> list[dict]:
        """One search (a keyword in a province, or fully remote): its jobs not in `seen_ids`, each with its search
        (`search`: keyword, province, fully_remote) and its latest publication day (`latestPublished`,
        _mark_republished), added to `read`. A run
        whose search failed (its log says so, the run itself ends SUCCEEDED) is run once more; failing again, it
        raises with the jobs it returned kept in `read`. The calls wait no
        longer than the search's time left; a call cut there stops the search (SearchTimedOut). Any other failure,
        or an answer with no job list, raises: run_search lists the search as not fetched. A run with no job says which kind it was (empty_answer)."""
        # Newest first, published within `window`, at most per_search jobs, with the description, no paid option.
        payload = {"query": kw, "sortBy": "recent", "sinceDate": window, "maxItems": per_search,
                   "includeDescription": True, "enrichOrganisation": False, "enrichEmails": False}
        if province:
            payload["province"] = province
        if workplace:
            payload["teleworking"] = [workplace]
        for attempt in (1, 2):
            batch, log, failed = self._run_actor(what, payload, api_key, runs)
            self._mark_republished(kw, batch, log, window_start)
            for record in batch:
                rid = record.get("offerCode") or record.get("jobUrl", "")
                if rid and rid not in seen_ids:
                    seen_ids.add(rid)
                    record["search"] = {"keyword": kw, "province": place or None, "fully_remote": not province}
                    if province and not record.get("province"):
                        record["searchProvince"] = place   # the record only carries its city
                    read.append(record)
            if not failed:
                break
            if attempt == 2:
                raise RuntimeError(f"Apify's search failed twice: {failed}")
            print(f"  WARN [infojobs_api/{kw}]: Apify's search failed ({failed}) — running it once more")
        if not batch:
            self.empty_answer(what, log, no_results=(_LOG_NO_RESULTS,)) or self.empty_answer(what, batch, data_list=())
        if len(batch) >= per_search and all((r.get("latestPublished") or "") >= since for r in batch):
            # Newest first: if even the oldest job returned is still inside the period, the cap
            # may have cut off more of them. Never silent — raise apify_jobs_per_search to be sure.
            print(f"  WARN [infojobs_api/{kw}]: hit the cap of {per_search} jobs and all of them are "
                  f"since {since}, so more may exist — raise apify_jobs_per_search")
        return read

    @staticmethod
    def _mark_republished(kw: str, batch: list[dict], log: str, window_start: str | None) -> None:
        """Sets each job's latest publication day (`latestPublished`): the actor gives only its first one
        (`publishedAt`). InfoJobs lists a search newest first by latest publication, so a job was published again
        at least as late as any job listed below it, and within the search's window (`window_start`). Its place in
        the list is in the actor's log (_LOG_PLACE): the jobs come in the order their pages finished. A job missing
        from the log is bounded by the window only, and printed."""
        lines = [(int(m.group(1)), m.group(2)) for m in _LOG_PLACE.finditer(log)]
        placed, unplaced = [], []
        for record in batch:
            name = f"{record.get('title', '')} ({record.get('companyName', '')}) |"
            line = next((line for line in lines if line[1].startswith(name)), None)
            if line:
                lines.remove(line)
                placed.append((line[0], record))
            else:
                unplaced.append(record)
        floor = window_start or ""
        for _, record in sorted(placed, key=lambda p: p[0], reverse=True):   # last of the list first
            floor = max(floor, date_value(record.get("publishedAt")) or "")
            record["latestPublished"] = floor or None
        for record in unplaced:
            record["latestPublished"] = max(window_start or "", date_value(record.get("publishedAt")) or "") or None
        if unplaced:
            print(f"  WARN [infojobs_api/{kw}]: {len(unplaced)} of {len(batch)} jobs not in its log, so their place "
                  f"in InfoJobs's list is unknown: a job published again is dated from the window only")

    def _run_actor(self, what: str, payload: dict, api_key: str, runs: list) -> tuple[list[dict], str, str]:
        """One Apify run of the actor for the search `what`: its jobs, its log, and why its search failed ('' when it
        did not): its status when the run did not succeed, else its log's DONE line when it counts a failed request,
        or the DONE line missing (apify_run)."""
        run, batch, log = self.apify_run(what, payload, api_key, runs)
        if run.get("status") != "SUCCEEDED":
            return batch, log, f"run {run.get('status')}: {run.get('statusMessage') or ''}"
        done = _LOG_DONE.search(log)
        if not done:
            return batch, log, "its log has no DONE line"
        return batch, log, done.group(0) if _LOG_FAILED.search(done.group(0)) else ""

    # ── normalize ─────────────────────────────────────────────────────────

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        city = raw.get("city") or ""
        province = (raw.get("province") or {}).get("label") or raw.get("searchProvince") or ""
        location_str = ", ".join(x for x in (city, province) if x)
        mode, loose = _work_mode(raw.get("remoteWork"), title, raw.get("description") or "")
        if mode == "hybrid" and location_str:
            location_str += " (hybrid)"
        pay = raw.get("salary") or {}
        salary_min, salary_max, salary_currency, salary_tag = self._salary_by_period(
            {"min": pay.get("min"), "max": pay.get("max"), "currency": pay.get("currency"), "unit": pay.get("period")})

        url = raw.get("jobUrl", "")

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("offerCode") or url,
            "title": title,
            "company_name": raw.get("companyName", ""),
            "company_domain": None,
            "url": url,
            "location": location_str,
            "remote": mode == "remote",
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(title),
            "date_posted": raw.get("latestPublished") or date_value(raw.get("publishedAt")),
            "date_found": date.today().isoformat(),
            "tags": (raw.get("requiredSkills") or []) + (["hybrid"] if mode == "hybrid" else [])
                    + ([ONSITE] if mode == "onsite" else []) + ([LOOSE_REMOTE] if loose else [])
                    + ([salary_tag] if salary_tag else []),
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": raw.get("applyUrl"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
