"""A profile's Apify budget, and the route every source through Apify shares (ApifySource).

The budget: one account per profile, its day shared by every source that goes through Apify. The day is the profile's
`apify_daily_usd`, else `apify.daily_usd` (config/settings.yaml); each source may spend its share of it
(`apify.shares`), and never more than what is left of the whole day.

The route: a source through Apify runs only when `use_apify` is true on the profile or in its own config section; the
key is the profile's own `apify_api_key`, else the global `apify.api_key`. A run searches the keywords run_jobs.py
picks (`keywords_to_search`): searched longest ago first, as many as fit in what the source may still spend today.
Each search is one run of the source's actor: started, waited for, its jobs and its log read. The spend is each run's
own `usageTotalUsd`, read once the run's cost is stable; a run whose cost cannot be read counts at the actor's prices."""

import requests

from discovery.base import NO_JOB_LIST, BaseSource

_RUNS_URL = "https://api.apify.com/v2/acts/{actor}/runs"
_RUN_URL = "https://api.apify.com/v2/actor-runs/{id}"
_ITEMS_URL = "https://api.apify.com/v2/datasets/{id}/items"
_LOG_URL = "https://api.apify.com/v2/logs/{id}"
_LIMITS_URL = "https://api.apify.com/v2/users/me/limits"
_WAIT_PER_CALL = 60   # waitForFinish maximum (docs.apify.com/api/v2/act-runs-post): one call waits this long at most
_RUN_UNFINISHED = ("READY", "RUNNING", "TIMING-OUT", "ABORTING")
_COST_SETTLE_SECONDS = 10  # a run's cost is stable this long after it ends (docs.apify.com/api/v2/actor-run-get)
_WARN_SHARE = 0.8   # print a warning once this share of the monthly credit is spent


def daily_usd(profile: dict, config: dict) -> float:
    """Dollars a day the profile's Apify account may spend, every source together."""
    return float(profile["apify_daily_usd"] if "apify_daily_usd" in profile else config["apify"]["daily_usd"])


def share(config: dict, source: str) -> float:
    """The part of a profile's Apify day `source` may spend (0 to 1); 0 for a source with no share."""
    return float(((config.get("apify") or {}).get("shares") or {}).get(source, 0))


def budget_left(profile: dict, config: dict, source: str, spent_today: float, spent_by_source: float) -> float:
    """Dollars `source` may still spend today for the profile: what is left of its share (`spent_by_source` spent
    by it today), at most what is left of the profile's whole Apify day (`spent_today` spent by every source)."""
    day = daily_usd(profile, config)
    return max(min(share(config, source) * day - spent_by_source, day - spent_today), 0.0)


def keywords_to_search(profile: dict, searched: dict[str, str], left: float, cost: float) -> list[str]:
    """The profile's keywords a run searches through Apify: never searched first, then searched longest ago
    (`searched`: keyword -> day), ties in the profile's order; as many as fit in the dollars the source may still
    spend today (`left`, budget_left), each keyword costing `cost` (ApifySource.keyword_cost)."""
    keywords = list(dict.fromkeys(k for k in (profile.get("keywords") or []) if k.strip()))
    if not cost:
        return []
    order = sorted(keywords, key=lambda keyword: (keyword in searched, searched.get(keyword, "")))
    return order[:max(int(round(left / cost, 6)), 0)]


class ApifySource(BaseSource):
    """A source read through an Apify actor. A subclass sets the actor, its prices on the free plan, its config
    section, and `searches_per_keyword`."""

    ACTOR_ID: str
    RUN_PRICE: float   # per run started
    JOB_PRICE: float   # per job returned
    SETTINGS: str      # its config section: `use_apify` and `apify_jobs_per_search` when the profile has none

    # The keywords this run searches (keywords_to_search), set by scripts/run_jobs.py; None: every keyword of the
    # profile.
    keywords_today: list[str] | None = None

    @classmethod
    def setting(cls, profile: dict, config: dict, key: str):
        """A profile's Apify setting: its own value, else `<SETTINGS>.<key>` (config/settings.yaml)."""
        return profile.get(key, (config.get(cls.SETTINGS) or {}).get(key))

    @classmethod
    def searches_per_keyword(cls, profile: dict, config: dict) -> int:
        """How many searches (actor runs) one keyword gets for the profile."""
        raise NotImplementedError

    @classmethod
    def keyword_cost(cls, profile: dict, config: dict) -> float:
        """Dollars one keyword costs at most: its searches x (a run + `apify_jobs_per_search` jobs)."""
        jobs = int(cls.setting(profile, config, "apify_jobs_per_search"))
        return cls.searches_per_keyword(profile, config) * (cls.RUN_PRICE + jobs * cls.JOB_PRICE)

    def apify_key(self, profile: dict) -> str | None:
        """The profile's Apify key, printed by its last 4 characters; None (the source not run) when Apify is off
        for the profile or no key is set."""
        name = profile.get("_name", "?")
        if not self.setting(profile, self.config, "use_apify"):
            self.not_run(f"Apify is off for profile {name}: use_apify is not true on the profile "
                         f"or in {self.SETTINGS}.use_apify")
            return None
        api_key = profile.get("apify_api_key") or self.config.get("apify", {}).get("api_key", "")
        if not api_key:
            self.not_run("key missing: apify_api_key on the profile, or apify.api_key, in config/secrets.yaml")
            return None
        source = "the profile's own key" if profile.get("apify_api_key") else "the global apify.api_key"
        print(f"  [{self._src_name()}] profile {name}: Apify via {source} (…{api_key[-4:]})")
        return api_key

    def keywords_of_run(self, profile: dict) -> list[str]:
        """The keywords this run searches: keywords_today, else every keyword of the profile."""
        if self.keywords_today is not None:
            return self.keywords_today
        return [k for k in (profile.get("keywords") or []) if k.strip()]

    def apify_run(self, what: str, payload: dict, api_key: str, runs: list) -> tuple[dict, list[dict], str]:
        """One run of the actor for the search `what`: (the run, its jobs, its log). An answer with no job list is
        named so (empty_answer) and raises. The run is started, then waited for (at most _WAIT_PER_CALL seconds per
        call), then its jobs and its log read; (its id, its jobs) is added to `runs`. Each call is sent once more
        after a lost connection (send_retrying); the start only when Apify never got it, so a run is never started
        twice."""
        # The key goes in the header: an error's message holds the full address, which is printed and saved.
        headers = {"Authorization": f"Bearer {api_key}"}
        runs_url = _RUNS_URL.format(actor=self.ACTOR_ID)
        try:
            # Started once only: a start whose connection broke once sent may have started a billed run
            resp = self.send_retrying(runs_url, lambda: requests.post(
                runs_url, params={"timeout": self.config["waits"]["apify_run_seconds"], "waitForFinish": _WAIT_PER_CALL},
                json=payload, headers=headers, timeout=self.search_timeout(_WAIT_PER_CALL + 10)), resend=False)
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
        return run, batch, resp.text

    def _apify_usage(self, api_key: str) -> dict | None:
        """Read-only call, free: the account's spend this cycle. None when it cannot be read."""
        try:
            with self.site_request(_LIMITS_URL):
                resp = requests.get(_LIMITS_URL, headers={"Authorization": f"Bearer {api_key}"},
                                    timeout=self.timeout_api)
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
                                    timeout=self.timeout_api)
            resp.raise_for_status()
            return float(resp.json()["data"]["usageTotalUsd"])
        except (requests.RequestException, KeyError, TypeError, ValueError):
            return None

    def record_apify_spend(self, api_key: str, runs: list[tuple[str, int]]) -> None:
        """Queue one spend entry for run_jobs.py to store, and print it. The cost is what Apify charged for each
        run ('measured'), read _COST_SETTLE_SECONDS after the last one ended; a run whose cost cannot be read
        counts itself and its jobs at the actor's prices ('estimate')."""
        if runs:
            self.pause(_COST_SETTLE_SECONDS)
        cost, kind = 0.0, "measured"
        for run_id, jobs in runs:
            charged = self._run_cost(run_id, api_key)
            if charged is None:
                charged, kind = self.RUN_PRICE + jobs * self.JOB_PRICE, "estimate"
            cost += charged
        jobs = sum(jobs for _, jobs in runs)
        after = self._apify_usage(api_key)
        event = {"service": "apify", "jobs": jobs, "cost_usd": round(cost, 6), "cost_kind": kind}
        if after:
            event.update(account_month_usd=after["used"], account_limit_usd=after["limit"],
                         cycle_end=after["cycle_end"])
        self.spend_events.append(event)
        line = f"  [{self._src_name()}] Apify spend this run: ${cost:.4f} ({kind}), {jobs} jobs billed"
        if after:
            line += (f"; account ${after['used']:.2f} of ${after['limit']:.2f} this cycle "
                     f"(resets after {str(after['cycle_end'])[:10]})")
        print(line)
        if after and after["limit"] and after["used"] >= _WARN_SHARE * after["limit"]:
            print(f"  WARN [{self._src_name()}]: {after['used'] / after['limit']:.0%} of the Apify monthly credit "
                  f"is spent")
