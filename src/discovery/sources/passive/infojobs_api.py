"""InfoJobs — Spain's largest job board, read through an Apify actor.

OFF unless `use_apify: true` is set on the profile or in `infojobs:`; the key is the profile's own `apify_api_key`, else
the global `apify.api_key`. Spends Apify credit (free plan: $5/month, no card, runs are blocked when it is used up).
A run searches the keywords run_jobs.py picks (`keywords_to_search`): searched longest ago first, as many as fit in
what is left of the profile's `apify_daily_usd` today. Each keyword is searched in every InfoJobs province holding a town
within the profile's `nearby_km` of one of its cities, and, when the profile's locations include Remote, once in all of
Spain for fully remote jobs (the actor's `workplace` "2", "Solo teletrabajo"). Each search returns at most
`apify_jobs_per_search` jobs. The spend is each run's own `usageTotalUsd`: the actor bills $0.00108 per job returned and
nothing else. The actor fails some searches at random and still ends the run SUCCEEDED, with 0 or some jobs; only the
run's status message says "could not be completed" (the same Madrid search, run three times: failed, worked, failed).
So each run is started, waited for and its status message read before its jobs; a failed search is run once more, then
listed as not fetched.

A keyword is one search (run_search): a search over `limits.stop_search_after_seconds` (the Apify call cut at the time
left) or failed is printed and listed as not fetched, the next search runs, and the fetch is neither complete nor cached.

Work mode: `work_mode()` on the title and the ad, the job's work-mode setting (one per job, checked on the site:
"Solo teletrabajo", "Híbrido", "Presencial") as the site's word (_SETTINGS). "Teletrabajo posible" is the site saying
remote, tagged LOOSE_REMOTE. A hybrid job is tagged "(hybrid)" on the location and "hybrid" in the tags,
kept like an on-site job (`BaseSource._matches_profile`).
"""

import requests
from datetime import date

from discovery.base import BaseSource
from discovery.dates import date_value
from discovery.places import DEFAULT_NEARBY_KM, provinces_within_reach
from discovery.work_mode import LOOSE_REMOTE, wants_remote, work_mode

SOURCE_NAME = "infojobs_api"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_ACTOR_ID = "solidcode~infojobs-net-scraper"
_RUNS_URL = f"https://api.apify.com/v2/acts/{_ACTOR_ID}/runs"
_RUN_URL = "https://api.apify.com/v2/actor-runs/{id}"
_ITEMS_URL = "https://api.apify.com/v2/datasets/{id}/items"
_ACTOR_TIMEOUT = 90
_WAIT_PER_CALL = 60   # waitForFinish maximum (docs.apify.com/api/v2/act-runs-post): one call waits this long at most
_RUN_UNFINISHED = ("READY", "RUNNING", "TIMING-OUT", "ABORTING")
# The actor's status message when its search failed: the run still ends SUCCEEDED, with 0 or some jobs
_SEARCH_FAILED = "could not be completed"
_APIFY_LIMITS_URL = "https://api.apify.com/v2/users/me/limits"
_APIFY_JOB_PRICE = 0.00108  # free plan, without the full-details option (apify.com/solidcode/infojobs-net-scraper)
_COST_SETTLE_SECONDS = 10  # a run's cost is stable this long after it ends (docs.apify.com/api/v2/actor-run-get)
# InfoJobs offers only these "published within" windows (days: the actor's value), else ANY
_WINDOWS = {1: "_24_HOURS", 7: "_7_DAYS", 15: "_15_DAYS"}
# The actor's own province ids
_PROVINCES = {"Madrid": "33", "Barcelona": "9", "Valencia/València": "49", "Islas Baleares/Illes Balears": "26",
              "Málaga": "34", "Zaragoza": "53", "Sevilla": "43", "Alicante/Alacant": "4", "A Coruña": "28",
              "Vizcaya/Bizkaia": "51", "Girona": "19", "Las Palmas": "20", "Murcia": "36", "Tarragona": "45",
              "Santa Cruz de Tenerife": "46", "Pontevedra": "40", "Navarra": "37", "Guipúzcoa/Gipuzkoa": "23",
              "Asturias": "6", "Valladolid": "50", "Lleida": "31", "Toledo": "48", "Cádiz": "12",
              "Castellón/Castelló": "14", "Álava/Araba": "2", "Cantabria": "13", "Burgos": "10", "Córdoba": "17",
              "La Rioja": "29", "León": "30", "Guadalajara": "22", "Granada": "21", "Almería": "5", "Badajoz": "8",
              "Salamanca": "41", "Huesca": "25", "Lugo": "32", "Albacete": "3", "Huelva": "24", "Ciudad Real": "16",
              "Jaén": "27", "Cáceres": "11", "Ourense": "38", "Palencia": "39", "Segovia": "42", "Cuenca": "18",
              "Teruel": "47", "Zamora": "52", "Ávila": "7", "Soria": "44", "Melilla": "35", "Ceuta": "15"}
_FULLY_REMOTE = "2"        # the actor's `workplace` value "Fully remote (Solo teletrabajo)"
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
    `apify_daily_usd` today (`spent_today`), each keyword costing its searches x `apify_jobs_per_search` jobs at
    the actor's price."""
    keywords = list(dict.fromkeys(k for k in (profile.get("keywords") or []) if k.strip()))
    cost = len(apify_searches(profile)) * int(apify_setting(profile, config, "apify_jobs_per_search")) * _APIFY_JOB_PRICE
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
        window = _WINDOWS.get(self.pick_window(_WINDOWS), "ANY")
        print(f"  [infojobs_api] window {window}, provinces {', '.join(provinces) or 'none'}"
              f"{', fully remote in all of Spain' if wants_remote(profile) else ''}")

        runs: list[tuple[str, int]] = []   # (run id, jobs it returned) of each Apify run
        seen_ids: set = set()
        all_records: list = []
        for kw in keywords:
            for province, place, workplace in searches:
                read: list[dict] = []
                found = self.run_search(
                    f"'{kw}' {f'in {place}' if province else 'fully remote'}",
                    lambda: self._apify_search(kw, per_search, window, province, place, workplace, since, api_key,
                                               seen_ids, runs, read),
                    jobs_of=lambda f: f, read=read)
                all_records += found or []

        self._record_apify_spend(api_key, runs)
        self.mark_fetch_complete()   # every search answered: the last-run day may move forward
        return all_records

    def _apify_search(self, kw: str, per_search: int, window: str, province: str | None, place: str,
                      workplace: str | None, since: str, api_key: str, seen_ids: set, runs: list,
                      read: list) -> list[dict]:
        """One search (a keyword in a province, or fully remote): its jobs not in `seen_ids`, added to `read`. A run
        whose search failed (its status message says so, the run itself ends SUCCEEDED) is run once more, as the
        actor's message asks; failing again, it raises with the jobs it returned kept in `read`. The calls wait no
        longer than the search's time left; a call cut there stops the search (SearchTimedOut). Any other failure,
        or an answer with no job list, raises: run_search lists the search as not fetched."""
        # Newest first, published within `window`, at most per_search jobs, no "full details" surcharge.
        payload = {"keyword": kw, "sort_by": "PUBLICATION_DATE", "since_date": window,
                   "maxItems": per_search, "enrichDetails": False}
        if province:
            payload["province"] = province
        if workplace:
            payload["workplace"] = workplace
        for attempt in (1, 2):
            batch, failed = self._run_actor(payload, api_key, runs)
            for record in batch:
                rid = record.get("offerCode") or record.get("offerId") or record.get("url") or record.get("sourceUrl", "")
                if rid and rid not in seen_ids:
                    seen_ids.add(rid)
                    if province and not record.get("province"):
                        record["searchProvince"] = place   # the record only carries its city
                    read.append(record)
            if not failed:
                break
            if attempt == 2:
                raise RuntimeError(f"Apify's search failed twice: {failed}")
            print(f"  WARN [infojobs_api/{kw}]: Apify's search failed ({failed}) — running it once more")
        if len(batch) >= per_search and all((date_value(r.get("publishedAt") or r.get("publicationDate")) or "") >= since
                                             for r in batch):
            # Newest first: if even the oldest job returned is still inside the period, the cap
            # may have cut off more of them. Never silent — raise apify_jobs_per_search to be sure.
            print(f"  WARN [infojobs_api/{kw}]: hit the cap of {per_search} jobs and all of them are "
                  f"since {since}, so more may exist — raise apify_jobs_per_search")
        return read

    def _run_actor(self, payload: dict, api_key: str, runs: list) -> tuple[list[dict], str]:
        """One Apify run of the actor: its jobs, and its status message when its search failed ('' when it did
        not). The run is started, then waited for (at most _WAIT_PER_CALL seconds per call), then its jobs read;
        (its id, its jobs) is added to `runs`."""
        # The key goes in the header: an error's message holds the full address, which is printed and saved.
        headers = {"Authorization": f"Bearer {api_key}"}
        try:
            with self.site_request(_RUNS_URL):
                resp = requests.post(_RUNS_URL, params={"timeout": _ACTOR_TIMEOUT, "waitForFinish": _WAIT_PER_CALL},
                                     json=payload, headers=headers, timeout=self.search_timeout(_WAIT_PER_CALL + 10))
            resp.raise_for_status()
            run = resp.json()["data"]
            while run.get("status") in _RUN_UNFINISHED:
                url = _RUN_URL.format(id=run["id"])
                with self.site_request(url):
                    resp = requests.get(url, params={"waitForFinish": _WAIT_PER_CALL},
                                        headers=headers, timeout=self.search_timeout(_WAIT_PER_CALL + 10))
                resp.raise_for_status()
                run = resp.json()["data"]
            url = _ITEMS_URL.format(id=run["defaultDatasetId"])
            with self.site_request(url):
                resp = requests.get(url, params={"clean": "true"}, headers=headers,
                                    timeout=self.search_timeout(_WAIT_PER_CALL))
        except requests.Timeout:
            self.stop_if_search_over()
            raise
        resp.raise_for_status()
        batch = resp.json()
        if not isinstance(batch, list):
            raise RuntimeError(f"no job list in Apify's answer: {str(batch)[:120]}")
        runs.append((run["id"], len(batch)))
        message = run.get("statusMessage") or ""
        if run.get("status") != "SUCCEEDED":
            return batch, f"run {run.get('status')}: {message}"
        return batch, message if _SEARCH_FAILED in message else ""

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
        counts its jobs at the actor's price ('estimate')."""
        if runs:
            self.pause(_COST_SETTLE_SECONDS)
        cost, kind = 0.0, "measured"
        for run_id, jobs in runs:
            charged = self._run_cost(run_id, api_key)
            if charged is None:
                charged, kind = jobs * _APIFY_JOB_PRICE, "estimate"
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
        # Records of the current actor (solidcode) and of the earlier one (cached the same day) both work.
        title = raw.get("title", "")
        city = raw.get("city") or ""
        province = raw.get("province") or raw.get("searchProvince") or ""
        if province in ("None", city):
            province = "" if province == "None" else province
        location_str = raw.get("location") or ", ".join(x for x in (city, province) if x and x != "None")
        mode, loose = _work_mode(raw.get("workplaceType") or raw.get("workMode"), title, raw.get("description") or "")
        if mode == "hybrid" and location_str:
            location_str += " (hybrid)"

        url = raw.get("url") or raw.get("sourceUrl", "")

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("offerCode") or raw.get("offerId") or url,
            "title": title,
            "company_name": raw.get("companyName") or raw.get("employer", ""),
            "company_domain": None,
            "url": url,
            "location": location_str,
            "remote": mode == "remote",
            "salary_min": raw.get("salaryMin"),
            "salary_max": raw.get("salaryMax"),
            "salary_currency": raw.get("salaryCurrency"),
            "posting_language": self._detect_language(title),
            "date_posted": date_value(raw.get("publishedAt") or raw.get("publicationDate")),
            "date_found": date.today().isoformat(),
            "tags": (raw.get("requiredSkills") or raw.get("skills") or []) + (["hybrid"] if mode == "hybrid" else [])
                    + ([LOOSE_REMOTE] if loose else []),
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": raw.get("applicationUrl"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
