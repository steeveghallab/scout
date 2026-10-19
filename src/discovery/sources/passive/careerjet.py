"""Careerjet — global job board, 70+ countries.

API v4 — requires a free API key from https://www.careerjet.com/partners/api
(instant registration, no approval, 1,000 requests/hour free tier).
Set careerjet.api_key in config/secrets.yaml.

Replaces the legacy public.api.careerjet.net endpoint (dead as of 2026).
v4 uses Basic auth: base64(api_key + ":") in Authorization header.
"""

import base64
import hashlib
import re
import requests
from datetime import date

from discovery.base import BaseSource
from discovery.dates import date_value
from discovery.places import DEFAULT_NEARBY_KM, city_countries, reach_countries
from discovery.work_mode import wants_remote, work_mode

SOURCE_NAME = "careerjet"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "https://search.api.careerjet.net/v4/query"
_IP_LOOKUP_URL = "https://api.ipify.org"
_FALLBACK_IP = "1.0.0.1"
_MAX_OFFSET = 999  # the site's limit, careerjet.com/partners/api: offset "from 1 to 999"; past it, every offset returns the same jobs


def _ad_id(raw: dict) -> str:
    """A stable id for an ad. The API has no job id, and its `url` is a tracking link that changes on
    every request (the same ad came back under a new link the next day); its `date` and description
    snippet change too. Title + company + location stay the same."""
    parts = [re.sub(r"\s+", " ", str(raw.get(k) or "")).strip().lower() for k in ("title", "company", "locations")]
    return "cj-" + hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:16]


class CareerjetSource(BaseSource):

    def _user_ip(self, cfg: dict) -> str:
        """The API asks for "the IP address of the user whose action(s) triggered the API call":
        `careerjet.user_ip` from the config, else this machine's public IP (looked up once)."""
        if cfg.get("user_ip"):
            return cfg["user_ip"]
        try:
            resp = requests.get(_IP_LOOKUP_URL, timeout=self.timeout_api)
            resp.raise_for_status()
            return resp.text.strip()
        except requests.RequestException as exc:
            print(f"  WARN [careerjet]: public IP not found ({exc}) — sending {_FALLBACK_IP}; "
                  f"set careerjet.user_ip in config/secrets.yaml")
            return _FALLBACK_IP

    def _searches(self, profile: dict, cfg: dict) -> list[dict]:
        """The searches to run, as request parameters. Per keyword: each city of the profile within
        `nearby_km` of it, on its country's edition; when the profile takes remote jobs, "<keyword> <remote
        word>" over each country of its reach, with no place. A country with no Careerjet edition listed is
        printed and listed as not fetched."""
        locales = cfg.get("locales") or {}
        radius = profile.get("nearby_km") or DEFAULT_NEARBY_KM
        cities = city_countries(profile)
        reach = reach_countries(profile, self.config) if wants_remote(profile) else []
        for cc in sorted(({cc for _, cc in cities} | set(reach)) - set(locales)):
            print(f"  WARN [careerjet]: no Careerjet edition listed for {cc} (careerjet.locales in config/settings.yaml)"
                  f" — its searches are not run")
            self.search_not_fetched(f"country {cc}", "no Careerjet edition listed (careerjet.locales)")
        searches = []
        for kw in [k for k in (profile.get("keywords") or []) if k.strip()]:
            for city, cc in cities:
                searches += [{"locale_code": loc, "keywords": kw, "location": city, "radius": radius}
                             for loc in locales.get(cc, [])]
            for cc in reach:
                for loc in locales.get(cc, []):
                    searches += [{"locale_code": loc, "keywords": f"{kw} {word}"}
                                 for word in cfg.get("remote_words") or []]
        return searches

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        cfg = self.config.get("careerjet", {}) or {}
        api_key = cfg.get("api_key", "")
        if not api_key:
            print("  SKIPPED [careerjet]: no api_key — register free at careerjet.com/partners/api")
            return []

        credentials = base64.b64encode(f"{api_key}:".encode()).decode()
        headers = {
            "Authorization": f"Basic {credentials}",
            "User-Agent": self.identify_as,
            "Referer": "https://scout.local/",  # required by v4 API alongside IP whitelist
        }
        common = {
            "page_size": 100,  # the site's limit, careerjet.com/partners/api: "from 1 to 100"; the API answers 20 per call whatever it asks
            "sort": "date",
            "user_ip": self._user_ip(cfg),
            "user_agent": self.identify_as,
        }
        since = self.fetch_since()
        records, seen = [], set()
        self._enough, self._cut_short, self._blocked = False, False, None

        # A search that fails is printed and listed as not fetched (run_search), the jobs of its pages read
        # kept: the other searches still run, and the fetch is neither reported complete nor cached.
        for search in self._searches(profile, cfg):
            params = {**common, **search}
            what = f"{search['keywords']!r} in {search.get('location', 'the whole country')} ({search['locale_code']})"
            read = []
            found = self.run_search(what, lambda: self._search(params, what, headers, since, seen, records, read),
                                    jobs_of=lambda f: f, read=read)
            if self._blocked:
                raise self._blocked      # every search would be refused the same way
            for raw in found or []:
                seen.add(_ad_id(raw))
                records.append(raw)
            if self._enough:
                break

        if not self._cut_short:
            self.mark_fetch_complete()   # every search ran to the end (not when one failed: search_not_fetched)
        self._save_cache(records)        # not saved when a search was not fetched
        return records

    def _search(self, params: dict, what: str, headers: dict, since: date, seen: set, records: list,
                new: list) -> list[dict]:
        """One search walked page by page, newest first: its ads not in `seen`, added to `new` page by page.
        Stops at the first ad older than `since`. A failed request raises (run_search lists the search as not
        fetched)."""
        # `page` stops at 10 (200 jobs), so the list is walked with `offset`, which reaches
        # further (checked 2026-09-26: 299 hits, offset 280 returned the last 19).
        offset, hits, here = 0, None, set()
        for page in range(1, self.max_pages + 1):
            with self.site_request(_API_URL):
                resp = requests.get(_API_URL, params={**params, **({"offset": offset} if offset else {})},
                                    headers=headers, timeout=self.timeout_api)
            if resp.status_code == 403:
                self._blocked = RuntimeError(
                    "Careerjet answered 403: your outgoing IP must be added in the Careerjet "
                    f"publisher dashboard (whitelist) — {resp.text[:160].strip()}")
                raise self._blocked
            resp.raise_for_status()
            data = resp.json()
            jobs = data.get("jobs", [])
            hits = data.get("hits", hits)
            offset += len(jobs)
            # An ad an earlier search found comes back under another link: kept once. A page with no ad this
            # search has not met yet is the last page (or a repeated one). An ad twice on one page is kept once.
            unmet = []
            for j in jobs:
                if _ad_id(j) not in here:
                    here.add(_ad_id(j))
                    unmet.append(j)
            older = False
            for j in unmet:
                posted = date_value(j.get("date"))   # RFC 2822, GMT ("Fri, 25 Sep 2026 01:51:39 GMT")
                if posted and posted < since.isoformat():
                    older = True    # sorted by date: every ad after this one is older too
                    break
                if _ad_id(j) not in seen:
                    new.append(j)
            if older or not unmet or (hits is not None and offset >= hits):
                break
            if hits is None and page >= data.get("pages", 1):   # an answer without `hits`
                break
            if self.enough_jobs(records + new):
                self._enough = self._cut_short = True
                break
            if offset > _MAX_OFFSET:
                left = f"{hits - offset} of {hits} jobs" if hits is not None else "the next jobs"
                print(f"  WARN [careerjet {what}]: the API's offset limit ({_MAX_OFFSET}) is reached, {left} not fetched")
                self._cut_short = True
                break
        else:
            self.mark_page_limit_reached()
            self._cut_short = True
        return new

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location_str = raw.get("locations", "")
        url = raw.get("url", "")
        # The API sends a snippet of at most ~200 characters. The job link opens a generic page
        # (same page for different jobs), so no detail page is loaded.
        description = self._clean_description(re.sub(r"</?b>", "", raw.get("description") or "")) or None
        # The API has no remote flag: the title, the place and the snippet decide
        mode = work_mode(title, f"{location_str}\n{description or ''}")
        return {
            "source": SOURCE_NAME,
            "external_id": _ad_id(raw),
            "title": title,
            "company_name": raw.get("company", ""),
            "company_domain": None,
            "url": url,
            "location": f"{location_str} (hybrid)" if location_str and mode == "hybrid" else location_str,
            "remote": mode == "remote",
            "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"),
            "salary_currency": raw.get("salary_currency_code"),
            "posting_language": self._detect_language(title),
            # The API's `date` is the day Careerjet last refreshed the ad (it moves forward over time)
            "date_posted": date_value(raw.get("date")),
            "date_found": date.today().isoformat(),
            "tags": ["hybrid"] if mode == "hybrid" else [],
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
