"""InfoJobs — Spain's largest job board, read through an Apify actor.

OFF unless `use_apify: true` is set on the profile or in `infojobs:`; the key is the profile's own `apify_api_key`, else
the global `apify.api_key`. Spends Apify credit (free plan: $5/month, no card, runs are blocked when it is used up).
A run searches the keywords run_jobs.py picks (`keywords_to_search`): searched longest ago first, as many as fit in
what is left of the profile's `apify_daily_usd` today. Each keyword is searched in every InfoJobs province holding a town
within the profile's `nearby_km` of one of its cities, and, when the profile's locations include Remote, once in all of
Spain for fully remote jobs (the actor's `teleworking` "remote-only"). Each search returns at most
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
kept like an on-site job (`BaseSource._matches_profile`).
"""

import re
from datetime import date

import requests

from discovery.base import NO_JOB_LIST, BaseSource
from discovery.dates import date_value
from discovery.places import DEFAULT_NEARBY_KM, provinces_within_reach
from discovery.work_mode import LOOSE_REMOTE, wants_remote, work_mode

SOURCE_NAME = "infojobs_api"
SOURCE_TIER = "best_effort"
NEEDS_BROWSER = False

_ACTOR_ID = "memo23~infojobs-scraper"
_RUNS_URL = f"https://api.apify.com/v2/acts/{_ACTOR_ID}/runs"
_RUN_URL = "https://api.apify.com/v2/actor-runs/{id}"
_ITEMS_URL = "https://api.apify.com/v2/datasets/{id}/items"
_LOG_URL = "https://api.apify.com/v2/logs/{id}"
_ACTOR_TIMEOUT = 90
_WAIT_PER_CALL = 60   # waitForFinish maximum (docs.apify.com/api/v2/act-runs-post): one call waits this long at most
_RUN_UNFINISHED = ("READY", "RUNNING", "TIMING-OUT", "ABORTING")
# The actor's closing log line, and a failed request it counts there
_LOG_DONE = re.compile(r"DONE \|.*")
_LOG_FAILED = re.compile(r"failed=[1-9]")
_LOG_NO_RESULTS = "totalResults=0,"   # the actor's search line when InfoJobs found no job
_LOG_PLACE = re.compile(r"detail #(\d+) OK: (.*)")   # a job page read: its place in InfoJobs's list, "title (company) | …"
_APIFY_LIMITS_URL = "https://api.apify.com/v2/users/me/limits"
_APIFY_RUN_PRICE = 0.001    # free plan, per run of up to 1 GB (apify.com/memo23/infojobs-scraper)
_APIFY_JOB_PRICE = 0.0008   # free plan, per job returned, without its paid options
_COST_SETTLE_SECONDS = 10  # a run's cost is stable this long after it ends (docs.apify.com/api/v2/actor-run-get)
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
_APIFY_WARN_SHARE = 0.8   # print a warning once this share of the monthly credit is spent
# What each work-mode setting of a job says: remote, hybrid, or remote also set on other jobs (loose); any other
# setting ("Presencial") says nothing
_SETTINGS = {"Solo teletrabajo": "remote", "Híbrido": "hybrid", "Teletrabajo parcial": "hybrid",
             "Teletrabajo posible": "loose", "Teletrabajo": "loose"}


def _work_mode(setting: str, title: str, description: str) -> tuple[str | None, bool]:
    """('remote', 'hybrid' or None; True when the setting is loose): `work_mode()` on the title and the ad, the
    setting (_SETTINGS) as the site's word; a hybrid setting makes the job hybrid when the ad says nothing clear."""
    said = _SETTINGS.get(setting)
    mode = work_mode(title, description, site_says_remote=said in ("remote", "loose")) or (
        "hybrid" if said == "hybrid" else None)
    return mode, said == "loose"


def apify_searches(profile: dict) -> list[tuple[str | None, str, str | None]]:
    """(province id, its name, workplace) of each search one keyword gets: each InfoJobs province within reach
    of a city of the profile, then fully remote in all of Spain when the profile takes remote jobs."""
    names = {pid: title.split("/") for title, pid in _PROVINCES.items()}
    searches = [(pid, names[pid][0], None) for pid in provinces_within_reach(profile, names, "ES")]
    if wants_remote(profile):
        searches.append((None, "", _FULLY_REMOTE))
    return searches


def apify_setting(profile: dict, config: dict, key: str):
    """A profile's Apify setting: its own value, else `infojobs.<key>` (config/settings.yaml)."""
    return profile.get(key, (config.get("infojobs") or {}).get(key))


def keywords_to_search(profile: dict, config: dict, searched: dict[str, str], spent_today: float) -> list[str]:
    """The profile's keywords a run searches through Apify: never searched first, then searched longest ago
    (`searched`: keyword -> day), ties in the profile's order; as many as fit in what is left of the profile's
    `apify_daily_usd` today (`spent_today`), each keyword costing its searches x (a run + `apify_jobs_per_search`
    jobs) at the actor's prices."""
    keywords = list(dict.fromkeys(k for k in (profile.get("keywords") or []) if k.strip()))
    jobs = int(apify_setting(profile, config, "apify_jobs_per_search"))
    cost = len(apify_searches(profile)) * (_APIFY_RUN_PRICE + jobs * _APIFY_JOB_PRICE)
    if not cost:
        return []
    left = float(apify_setting(profile, config, "apify_daily_usd")) - spent_today
    order = sorted(keywords, key=lambda keyword: (keyword in searched, searched.get(keyword, "")))
    return order[:max(int(round(left / cost, 6)), 0)]


class InfoJobsApiSource(BaseSource):
    # The keywords the Apify route searches in this run (keywords_to_search), set by scripts/run_jobs.py;
    # None: every keyword of the profile.
    keywords_today: list[str] | None = None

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
        # Each profile can carry its own Apify account: profiles.<name>.apify_api_key, use_apify,
        # apify_jobs_per_search and apify_daily_usd. A value set on the profile wins over the global infojobs.* /
        # apify.api_key.
        cfg = self.config.get("infojobs", {}) or {}
        name = profile.get("_name", "?")
        if not profile.get("use_apify", cfg.get("use_apify")):
            print(f"  SKIPPED [infojobs_api]: Apify is off for profile "
                  f"{name} (set use_apify: true on the profile, or infojobs.use_apify: true — it uses an Apify account)")
            return []
        api_key = profile.get("apify_api_key") or self.config.get("apify", {}).get("api_key", "")
        if not api_key:
            print(f"  SKIPPED [infojobs_api]: use_apify is set for profile {name} but there is no apify_api_key "
                  f"(on the profile) or apify.api_key")
            return []
        source = "the profile's own key" if profile.get("apify_api_key") else "the global apify.api_key"
        print(f"  [infojobs_api] profile {name}: Apify via {source} (…{api_key[-4:]})")

        # Apify bills per job returned, so each search is capped at `apify_jobs_per_search`.
        per_search = int(apify_setting(profile, self.config, "apify_jobs_per_search"))
        keywords = self.keywords_today
        if keywords is None:
            keywords = [k for k in (profile.get("keywords") or []) if k.strip()]
        if not keywords:
            print("  SKIPPED [infojobs_api]: no keywords in profile")
            return []
        searches = apify_searches(profile)
        provinces = [pid for pid, _, workplace in searches if not workplace]
        cities = [loc for loc in (profile.get("locations") or []) if loc.lower() != "remote"]
        if cities and not provinces:
            print(f"  WARN [infojobs_api]: no InfoJobs province within {profile.get('nearby_km', DEFAULT_NEARBY_KM)}"
                  f" km of {'; '.join(cities)} — no on-site search")
        if not searches:
            print(f"  SKIPPED [infojobs_api]: profile {name} has no city in Spain and takes no remote job")
            return []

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

        self._record_apify_spend(api_key, runs)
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
        or the DONE line missing. An answer with no job list is named so (empty_answer) and raises. The
        run is started, then waited for (at most _WAIT_PER_CALL seconds per call), then its jobs and its log read;
        (its id, its jobs) is added to `runs`. Each call is sent once more after a lost connection (send_retrying);
        the start only when Apify never got it, so a run is never started twice."""
        # The key goes in the header: an error's message holds the full address, which is printed and saved.
        headers = {"Authorization": f"Bearer {api_key}"}
        try:
            # Started once only: a start whose connection broke once sent may have started a billed run
            resp = self.send_retrying(_RUNS_URL, lambda: requests.post(
                _RUNS_URL, params={"timeout": _ACTOR_TIMEOUT, "waitForFinish": _WAIT_PER_CALL}, json=payload,
                headers=headers, timeout=self.search_timeout(_WAIT_PER_CALL + 10)), resend=False)
            resp.raise_for_status()
            run = resp.json()["data"]
            while run.get("status") in _RUN_UNFINISHED:
                url = _RUN_URL.format(id=run["id"])
                resp = self.send_retrying(url, lambda: requests.get(
                    url, params={"waitForFinish": _WAIT_PER_CALL}, headers=headers,
                    timeout=self.search_timeout(_WAIT_PER_CALL + 10)))
                resp.raise_for_status()
                run = resp.json()["data"]
            url = _ITEMS_URL.format(id=run["defaultDatasetId"])
            resp = self.send_retrying(url, lambda: requests.get(
                url, params={"clean": "true"}, headers=headers, timeout=self.search_timeout(_WAIT_PER_CALL)))
            resp.raise_for_status()
            batch = resp.json()
            if not isinstance(batch, list):
                self.empty_answer(what, batch, data_list=())
                raise ValueError(NO_JOB_LIST)
            runs.append((run["id"], len(batch)))
            url = _LOG_URL.format(id=run["id"])
            resp = self.send_retrying(url, lambda: requests.get(
                url, headers=headers, timeout=self.search_timeout(_WAIT_PER_CALL)))
            resp.raise_for_status()
        except requests.Timeout:
            self.stop_if_search_over()
            raise
        log = resp.text
        if run.get("status") != "SUCCEEDED":
            return batch, log, f"run {run.get('status')}: {run.get('statusMessage') or ''}"
        done = _LOG_DONE.search(log)
        if not done:
            return batch, log, "its log has no DONE line"
        return batch, log, done.group(0) if _LOG_FAILED.search(done.group(0)) else ""

    def _apify_usage(self, api_key: str) -> dict | None:
        """Read-only call, free: the account's spend this cycle. None when it cannot be read."""
        try:
            with self.site_request(_APIFY_LIMITS_URL):
                resp = requests.get(_APIFY_LIMITS_URL, headers={"Authorization": f"Bearer {api_key}"}, timeout=15)
            resp.raise_for_status()
            data = resp.json().get("data", {})
            return {
                "used": float(data["current"]["monthlyUsageUsd"]),
                "limit": float(data["limits"]["maxMonthlyUsageUsd"]),
                "cycle_end": (data.get("monthlyUsageCycle") or {}).get("endAt"),
            }
        except (requests.RequestException, KeyError, TypeError, ValueError):
            return None

    def _run_cost(self, run_id: str, api_key: str) -> float | None:
        """Read-only call, free: what Apify charged for one run (its `usageTotalUsd`). None when it cannot be read."""
        try:
            with self.site_request(_RUN_URL):
                resp = requests.get(_RUN_URL.format(id=run_id), headers={"Authorization": f"Bearer {api_key}"},
                                    timeout=15)
            resp.raise_for_status()
            return float(resp.json()["data"]["usageTotalUsd"])
        except (requests.RequestException, KeyError, TypeError, ValueError):
            return None

    def _record_apify_spend(self, api_key: str, runs: list[tuple[str, int]]) -> None:
        """Queue one spend entry for run_jobs.py to store, and print it. The cost is what Apify charged for each
        run ('measured'), read _COST_SETTLE_SECONDS after the last one ended; a run whose cost cannot be read
        counts itself and its jobs at the actor's prices ('estimate')."""
        if runs:
            self.pause(_COST_SETTLE_SECONDS)
        cost, kind = 0.0, "measured"
        for run_id, jobs in runs:
            charged = self._run_cost(run_id, api_key)
            if charged is None:
                charged, kind = _APIFY_RUN_PRICE + jobs * _APIFY_JOB_PRICE, "estimate"
            cost += charged
        jobs = sum(jobs for _, jobs in runs)
        after = self._apify_usage(api_key)
        event = {"service": "apify", "jobs": jobs, "cost_usd": round(cost, 6), "cost_kind": kind}
        if after:
            event.update(account_month_usd=after["used"], account_limit_usd=after["limit"],
                         cycle_end=after["cycle_end"])
        self.spend_events.append(event)
        line = f"  [infojobs_api] Apify spend this run: ${cost:.4f} ({kind}), {jobs} jobs billed"
        if after:
            line += (f"; account ${after['used']:.2f} of ${after['limit']:.2f} this cycle "
                     f"(resets after {str(after['cycle_end'])[:10]})")
        print(line)
        if after and after["limit"] and after["used"] >= _APIFY_WARN_SHARE * after["limit"]:
            print(f"  WARN [infojobs_api]: {after['used'] / after['limit']:.0%} of the Apify monthly credit is spent")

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
                    + ([LOOSE_REMOTE] if loose else []) + ([salary_tag] if salary_tag else []),
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": raw.get("applyUrl"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
