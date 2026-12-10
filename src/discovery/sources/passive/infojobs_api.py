"""InfoJobs — Spain's largest job board.

Two routes, chosen by the config:

1. **Official InfoJobs API** (free to register at https://developer.infojobs.net) — used when
   `infojobs.client_id` and `infojobs.client_secret` are set in config/secrets.yaml. HTTP basic
   authentication with the app credentials, role "public", scope "none" (no user login):
     - list:   GET https://api.infojobs.net/api/9/offer   (q, page, maxResults <= 50, order, ...)
     - detail: GET https://api.infojobs.net/api/7/offer/{id}   (full `description`; /api/9/ is tried on a 404)
   One search per profile keyword, every page until one brings no new offer. The list has no full
   description, so kept jobs load their detail (and reuse a saved description).
   Field names below come from the operation pages on developer.infojobs.net (2026-09-25); they
   have not been checked against a live response yet — `raw_data` keeps the complete payload.

2. **Apify actor** (fallback, OFF unless `use_apify: true` is set on the profile or in `infojobs:`, and no InfoJobs credentials are set; the key is the profile's own `apify_api_key`, else the global `apify.api_key`): spends Apify credit
   (free plan: $5/month, no card, runs are blocked when it is used up). Needs `apify.api_key`.
   3 keywords per run. Each keyword is searched in every InfoJobs province holding a town within the profile's
   `nearby_km` of one of its cities, and, when the profile's locations include Remote, once in all of Spain for
   fully remote jobs (the actor's `workplace` "2", "Solo teletrabajo"). Each search returns at most
   `infojobs.apify_max_items` / keywords jobs (default 60). The actor fails some searches at random and still
   ends the run SUCCEEDED, with 0 or some jobs; only the run's status message says "could not be completed"
   (the same Madrid search, run three times: failed, worked, failed). So each run is started, waited for and
   its status message read before its jobs; a failed search is run once more, then listed as not fetched.

On both routes a keyword is one search (run_search): a keyword over `limits.stop_search_after_seconds` (a page
not read yet, or the Apify call cut at the time left) or failed is printed and listed as not fetched, the next
keyword runs, and the fetch is neither complete nor cached. Rejected InfoJobs credentials stop the source.

Remote comes from the job's work-mode setting (one per job, checked on the site: "Solo teletrabajo", "Híbrido",
"Presencial") or "remote" in the title. Any other remote value ("Teletrabajo posible", named in the API docs) is tagged
LOOSE_REMOTE. A hybrid setting is tagged "(hybrid)" on the location and "hybrid" in the tags, kept like an on-site job
(`BaseSource._matches_profile`).
"""

import re
import time
import requests
from datetime import date

from discovery.base import BaseSource
from discovery.places import DEFAULT_NEARBY_KM, provinces_within_reach
from discovery.work_mode import LOOSE_REMOTE, wants_remote

SOURCE_NAME = "infojobs_api"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_LIST_URL = "https://api.infojobs.net/api/9/offer"
# The operation page says version 7; a public project calls /api/9/offer/{id}. Try 7, then 9 on a 404.
_DETAIL_URLS = ("https://api.infojobs.net/api/7/offer/{id}", "https://api.infojobs.net/api/9/offer/{id}")
_PAGE_SIZE = 50  # the docs "strongly recommend" 50 or fewer

_ACTOR_ID = "solidcode~infojobs-net-scraper"
_RUNS_URL = f"https://api.apify.com/v2/acts/{_ACTOR_ID}/runs"
_RUN_URL = "https://api.apify.com/v2/actor-runs/{id}"
_ITEMS_URL = "https://api.apify.com/v2/datasets/{id}/items"
_ACTOR_TIMEOUT = 90
_WAIT_PER_CALL = 60   # waitForFinish maximum (docs.apify.com/api/v2/act-runs-post): one call waits this long at most
_RUN_UNFINISHED = ("READY", "RUNNING", "TIMING-OUT", "ABORTING")
# The actor's status message when its search failed: the run still ends SUCCEEDED, with 0 or some jobs
_SEARCH_FAILED = "could not be completed"
_MAX_KEYWORDS = 3  # Apify credit budget
_DEFAULT_MAX_ITEMS = 60  # jobs per Apify run (about $0.07 at $0.00108 per job, no per-run fee)
_APIFY_LIMITS_URL = "https://api.apify.com/v2/users/me/limits"
_APIFY_RUN_PRICE = 0.0     # the actor charges per job only; used when the usage counter is unreadable or lags
_APIFY_JOB_PRICE = 0.00108  # free plan, without the full-details option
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


def _pd(value):
    """A dictionary entity ({"id": .., "value": ..}) or a plain value → its value.
    The docs say `value`; a public project reads `name` for teleworking, so both are accepted."""
    if isinstance(value, dict):
        return value.get("value") if value.get("value") is not None else value.get("name")
    return value


def _to_int(value) -> int | None:
    """'18.000', '18000,50', 18000 → 18000; anything without digits → None."""
    if value is None:
        return None
    digits = re.sub(r"[^\d]", "", str(value).split(",")[0])
    return int(digits) if digits else None


def _work_mode_tags(setting: str, title: str) -> tuple[bool, list[str]]:
    """`remote` and its tag from the work-mode setting and the title: "Solo teletrabajo" or "remote" in the title is
    clear; 'Teletrabajo parcial' / 'Híbrido' are hybrid; 'Presencial' is not remote; any other remote value is remote
    tagged LOOSE_REMOTE."""
    text = (setting or "").lower()
    if "remote" in (title or "").lower() or "solo teletrabajo" in text:
        return True, []
    if any(w in text for w in ("parcial", "híbrido", "hibrido")):
        return False, ["hybrid"]
    if "presencial" in text:
        return False, []
    loose = any(w in text for w in ("teletrabajo", "remoto", "remote"))
    return loose, [LOOSE_REMOTE] if loose else []


def _published(record: dict) -> str:
    """Publication day (YYYY-MM-DD) of an Apify record, '' when it has none."""
    return str(record.get("publishedAt") or record.get("publicationDate") or "")[:10]


class InfoJobsApiSource(BaseSource):

    # ── fetch ─────────────────────────────────────────────────────────────

    def _credentials(self) -> tuple[str, str] | None:
        cfg = self.config.get("infojobs", {}) or {}
        if cfg.get("client_id") and cfg.get("client_secret"):
            return cfg["client_id"], cfg["client_secret"]
        return None

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        creds = self._credentials()
        records = self._fetch_official(profile, creds) if creds else self._fetch_apify(profile)
        if self.fetch_completed:
            self._save_cache(records)
        return records

    def _api_get(self, url: str, params: dict | None, creds: tuple[str, str]):
        """One call to the official API. A 429 is retried once after a wait; None if it persists."""
        for attempt in (1, 2):
            resp = requests.get(url, params=params, auth=creds,
                                headers={"Accept": "application/json"}, timeout=self.search_timeout(self.timeout_api))
            if resp.status_code in (401, 403):
                self._rejected = RuntimeError(
                    f"InfoJobs rejected the credentials (HTTP {resp.status_code}) — check "
                    f"infojobs.client_id / infojobs.client_secret in config/secrets.yaml: {resp.text[:120]}")
                raise self._rejected
            if resp.status_code != 429:
                resp.raise_for_status()
                return resp
            if attempt == 1:
                try:
                    wait = int(resp.headers.get("Retry-After", ""))
                except ValueError:
                    wait = self.retry_wait_seconds()
                print(f"  WARN [infojobs_api] 429 — waiting {wait}s, retrying once")
                time.sleep(wait)
        return None

    def _fetch_official(self, profile: dict, creds: tuple[str, str]) -> list[dict]:
        keywords = [k for k in (profile.get("keywords") or []) if k.strip()]
        records: list[dict] = []
        seen: set[str] = set()
        self._rejected = None
        for kw in keywords:
            read: list[dict] = []
            found = self.run_search(f"'{kw}'", lambda: self._official_search(kw, creds, seen, read),
                                    jobs_of=lambda f: f, read=read)
            if self._rejected:
                raise self._rejected      # every keyword would be refused the same way
            for offer in found or []:
                seen.add(offer.get("id"))
                records.append(offer)
        self.mark_fetch_complete()        # not when a keyword was not fetched (search_not_fetched)
        return records

    def _official_search(self, kw: str, creds: tuple[str, str], seen: set, read: list) -> list[dict]:
        """One keyword, every page until one brings no new offer: its offers not in `seen`, added to `read`
        page by page. A failed request, a 429 that persists, or an answer with no job list raises (run_search
        lists the keyword as not fetched)."""
        for page in range(1, self.max_pages + 1):
            with self.site_request(_LIST_URL):
                resp = self._api_get(_LIST_URL, {"q": kw, "page": page, "maxResults": _PAGE_SIZE,
                                                 "order": "updated-desc"}, creds)
            if resp is None:
                raise RuntimeError(f"still 429 on page {page}")
            data = resp.json()
            items = data.get("items") if isinstance(data, dict) else None
            if not isinstance(items, list):
                raise RuntimeError(f"no job list in the answer to page {page}: {str(data)[:120]}")
            here = seen | {o.get("id") for o in read}
            new = [o for o in items if o.get("id") not in here]
            read.extend(new)
            total_pages = data.get("totalPages")
            # No new offer = last page (or a site repeating a page): stop this keyword
            if not new or (isinstance(total_pages, int) and page >= total_pages):
                break
        return read

    def _fetch_apify(self, profile: dict) -> list[dict]:
        # Each profile can carry its own Apify account: profiles.<name>.apify_api_key, use_apify and
        # apify_max_items. A value set on the profile wins over the global infojobs.* / apify.api_key.
        cfg = self.config.get("infojobs", {}) or {}
        name = profile.get("_name", "?")
        if not profile.get("use_apify", cfg.get("use_apify")):
            print(f"  SKIPPED [infojobs_api]: no InfoJobs credentials, and the Apify route is off for profile "
                  f"{name} (set use_apify: true on the profile, or infojobs.use_apify: true — it uses an Apify account)")
            return []
        api_key = profile.get("apify_api_key") or self.config.get("apify", {}).get("api_key", "")
        if not api_key:
            print(f"  SKIPPED [infojobs_api]: use_apify is set for profile {name} but there is no apify_api_key "
                  f"(on the profile) or apify.api_key")
            return []
        source = "the profile's own key" if profile.get("apify_api_key") else "the global apify.api_key"
        print(f"  [infojobs_api] profile {name}: Apify via {source} (…{api_key[-4:]})")

        # Apify bills per job returned, so each search is capped: `infojobs.apify_max_items` (default 60)
        # divided by the first _MAX_KEYWORDS keywords.
        budget = int(profile.get("apify_max_items", cfg.get("apify_max_items", _DEFAULT_MAX_ITEMS)))
        keywords = [k for k in (profile.get("keywords") or []) if k.strip()][:_MAX_KEYWORDS]
        if not keywords:
            print("  SKIPPED [infojobs_api]: no keywords in profile")
            return []
        per_search = max(1, budget // len(keywords))
        # (province id, its name, workplace) of each search: each province within reach of a city, then remote
        names = {pid: title.split("/") for title, pid in _PROVINCES.items()}
        provinces = provinces_within_reach(profile, names, "ES")
        searches = [(pid, names[pid][0], None) for pid in provinces]
        if wants_remote(profile):
            searches.append((None, "", _FULLY_REMOTE))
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

        usage_before = self._apify_usage(api_key)
        seen_ids: set = set()
        all_records: list = []
        billed: list[int] = []   # jobs Apify sent back for each search answered, the ones it bills
        for kw in keywords:
            for province, place, workplace in searches:
                read: list[dict] = []
                found = self.run_search(
                    f"'{kw}' {f'in {place}' if province else 'fully remote'}",
                    lambda: self._apify_search(kw, per_search, window, province, place, workplace, since, api_key,
                                               seen_ids, billed, read),
                    jobs_of=lambda f: f, read=read)
                all_records += found or []

        self._record_apify_spend(api_key, usage_before, calls=len(keywords) * len(searches), jobs=sum(billed))
        self.mark_fetch_complete()   # every search answered: the last-run day may move forward
        return all_records

    def _apify_search(self, kw: str, per_search: int, window: str, province: str | None, place: str,
                      workplace: str | None, since: str, api_key: str, seen_ids: set, billed: list,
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
            batch, failed = self._run_actor(payload, api_key)
            billed.append(len(batch))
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
        if len(batch) >= per_search and all(_published(r) >= since for r in batch):
            # Newest first: if even the oldest job returned is still inside the period, the cap
            # may have cut off more of them. Never silent — raise apify_max_items to be sure.
            print(f"  WARN [infojobs_api/{kw}]: hit the cap of {per_search} jobs and all of them are "
                  f"since {since}, so more may exist — raise apify_max_items")
        return read

    def _run_actor(self, payload: dict, api_key: str) -> tuple[list[dict], str]:
        """One Apify run of the actor: its jobs, and its status message when its search failed ('' when it did
        not). The run is started, then waited for (at most _WAIT_PER_CALL seconds per call), then its jobs read."""
        # The key goes in the header: an error's message holds the full address, which is printed and saved.
        headers = {"Authorization": f"Bearer {api_key}"}
        try:
            resp = requests.post(_RUNS_URL, params={"timeout": _ACTOR_TIMEOUT, "waitForFinish": _WAIT_PER_CALL},
                                 json=payload, headers=headers, timeout=self.search_timeout(_WAIT_PER_CALL + 10))
            resp.raise_for_status()
            run = resp.json()["data"]
            while run.get("status") in _RUN_UNFINISHED:
                self.stop_if_search_over()
                resp = requests.get(_RUN_URL.format(id=run["id"]), params={"waitForFinish": _WAIT_PER_CALL},
                                    headers=headers, timeout=self.search_timeout(_WAIT_PER_CALL + 10))
                resp.raise_for_status()
                run = resp.json()["data"]
            resp = requests.get(_ITEMS_URL.format(id=run["defaultDatasetId"]), params={"clean": "true"},
                                headers=headers, timeout=self.search_timeout(_WAIT_PER_CALL))
        except requests.Timeout:
            self.stop_if_search_over()
            raise
        resp.raise_for_status()
        batch = resp.json()
        if not isinstance(batch, list):
            raise RuntimeError(f"no job list in Apify's answer: {str(batch)[:120]}")
        message = run.get("statusMessage") or ""
        if run.get("status") != "SUCCEEDED":
            return batch, f"run {run.get('status')}: {message}"
        return batch, message if _SEARCH_FAILED in message else ""

    def _apify_usage(self, api_key: str) -> dict | None:
        """Read-only call, free: the account's spend this cycle. None when it cannot be read."""
        try:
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

    def _record_apify_spend(self, api_key: str, before: dict | None, calls: int, jobs: int) -> None:
        """Queue one spend entry for run_jobs.py to store, and print it. The cost is the difference of
        the account's own usage counter before and after the runs ('measured'); if the counter cannot
        be read, the price list x jobs ('estimate')."""
        after = self._apify_usage(api_key)
        estimate = calls * _APIFY_RUN_PRICE + jobs * _APIFY_JOB_PRICE
        measured = max(after["used"] - before["used"], 0.0) if before and after else None
        if measured:
            cost, kind = measured, "measured"
        else:
            # No reading, or the account's counter has not caught up yet (right after a run it can still
            # show the old total, seen 2026-09-26): use the price list so the spend is never recorded as 0.
            cost, kind = estimate, "estimate"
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
        if "link" in raw and "author" in raw:
            return self._normalize_official(raw)
        return self._normalize_apify(raw)

    def _offer_description(self, offer_id: str, url: str) -> str | None:
        """Full description: reused when saved, else one detail call. Nothing while run() is only
        deciding keep/drop, and None when the detail call fails (it is tried again next run)."""
        if self._defer_details or not offer_id:
            return None
        known = self._known_description(url)
        if known:
            self._count_detail(reused=True)
            return known
        if offer_id in self._description_cache:
            return self._description_cache[offer_id]
        text = None
        creds = self._credentials()
        if creds and not self._details_paused:
            try:
                resp = None
                for template in _DETAIL_URLS:
                    try:
                        resp = self._api_get(template.format(id=offer_id), None, creds)
                        break
                    except requests.HTTPError as exc:
                        if getattr(exc.response, "status_code", None) != 404 or template == _DETAIL_URLS[-1]:
                            raise
                if resp is not None:
                    text = self._clean_description(resp.json().get("description") or "")
                    self._throttled_in_a_row = 0
                else:
                    self._throttled_in_a_row += 1
                    if self._throttled_in_a_row >= self.max_throttled():
                        self._details_paused = True
                        print("  WARN [infojobs_api] 429 on detail calls — no more this run; the jobs are saved "
                              "without a description and get one on a later run")
            except Exception as exc:
                print(f"  WARN [infojobs_api] detail call failed for offer {offer_id}: {exc}")
        self._description_cache[offer_id] = text
        self._count_detail(reused=False)
        return text

    def _normalize_official(self, raw: dict) -> dict:
        offer_id = raw.get("id", "")
        url = raw.get("link", "")
        city = raw.get("city") or ""
        province = _pd(raw.get("province")) or ""
        location = ", ".join(p for p in (city, province) if p)
        teleworking = _pd(raw.get("teleworking")) or ""

        period = (_pd(raw.get("salaryPeriod")) or "").lower()
        sal_min, sal_max = _to_int(_pd(raw.get("salaryMin"))), _to_int(_pd(raw.get("salaryMax")))
        if "mes" in period or "month" in period:
            sal_min = sal_min * 12 if sal_min else sal_min
            sal_max = sal_max * 12 if sal_max else sal_max
        elif period and not any(w in period for w in ("año", "ano", "year", "anual")):
            sal_min = sal_max = None  # per hour / day / unknown period: not an annual figure

        remote, mode_tags = _work_mode_tags(teleworking, raw.get("title"))
        if "hybrid" in mode_tags and location:
            location += " (hybrid)"
        tags = [str(v) for v in (_pd(raw.get("contractType")), _pd(raw.get("workDay")),
                                 _pd(raw.get("experienceMin")), _pd(raw.get("category")), teleworking) if v] + mode_tags

        return {
            "source": SOURCE_NAME,
            "external_id": offer_id,
            "title": raw.get("title", ""),
            "company_name": (raw.get("author") or {}).get("name", ""),
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": sal_min,
            "salary_max": sal_max,
            "salary_currency": "EUR" if (sal_min or sal_max) else None,
            "posting_language": self._detect_language(raw.get("title", "")),
            "date_posted": (raw.get("published") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": self._offer_description(offer_id, url),
            "apply_url": url,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }

    def _normalize_apify(self, raw: dict) -> dict:
        # Records of the current actor (solidcode) and of the earlier one (cached the same day) both work.
        title = raw.get("title", "")
        city = raw.get("city") or ""
        province = raw.get("province") or raw.get("searchProvince") or ""
        if province in ("None", city):
            province = "" if province == "None" else province
        location_str = raw.get("location") or ", ".join(x for x in (city, province) if x and x != "None")
        remote, mode_tags = _work_mode_tags(raw.get("workplaceType") or raw.get("workMode"), title)
        if "hybrid" in mode_tags and location_str:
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
            "remote": remote,
            "salary_min": raw.get("salaryMin"),
            "salary_max": raw.get("salaryMax"),
            "salary_currency": raw.get("salaryCurrency"),
            "posting_language": self._detect_language(title),
            "date_posted": _published(raw) or None,
            "date_found": date.today().isoformat(),
            "tags": (raw.get("requiredSkills") or raw.get("skills") or []) + mode_tags,
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": raw.get("applicationUrl"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
