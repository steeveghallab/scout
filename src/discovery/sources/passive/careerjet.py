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
import time
import requests
from datetime import date, timezone
from email.utils import parsedate_to_datetime

from discovery.base import BaseSource
from discovery.places import city_name

SOURCE_NAME = "careerjet"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "https://search.api.careerjet.net/v4/query"
_IP_LOOKUP_URL = "https://api.ipify.org"
_FALLBACK_IP = "1.0.0.1"
_MAX_OFFSET = 999  # documented upper limit of the `offset` parameter


def _ad_id(raw: dict) -> str:
    """A stable id for an ad. The API has no job id, and its `url` is a tracking link that changes on
    every request (the same ad came back under a new link the next day); its `date` and description
    snippet change too. Title + company + location stay the same."""
    parts = [re.sub(r"\s+", " ", str(raw.get(k) or "")).strip().lower() for k in ("title", "company", "locations")]
    return "cj-" + hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:16]


def _posted_day(value) -> str | None:
    """The API's date is an RFC 2822 string ("Fri, 25 Sep 2026 01:51:39 GMT"); the day, YYYY-MM-DD."""
    try:
        return parsedate_to_datetime(value).astimezone(timezone.utc).date().isoformat()
    except (TypeError, ValueError):
        return None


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
            "User-Agent": "scout-job-tool/1.0",
            "Referer": "https://scout.local/",  # required by v4 API alongside IP whitelist
        }
        # Without locale_code Careerjet answers with UK jobs. es_ES = Spain; careerjet.search_country sets another one.
        locale = cfg.get("search_country", "es_ES")
        location = city_name(next((loc for loc in (profile.get("locations") or []) if loc.lower() != "remote"), ""))
        delay = self.config.get("waits", {}).get("pause_between_requests_seconds", 2)
        user_ip = self._user_ip(cfg)
        user_agent = cfg.get("identify_as", "scout-job-tool/1.0")

        keywords = [k for k in (profile.get("keywords") or []) if k.strip()]
        records, seen, complete = [], set(), True

        for kw in keywords:
            # `page` stops at 10 (200 jobs), so the list is walked with `offset`, which reaches
            # further (checked 2026-09-26: 299 hits, offset 280 returned the last 19).
            offset, hits = 0, None
            for page in range(1, self.max_pages + 1):
                params = {
                    "locale_code": locale,
                    "keywords": kw,
                    "page_size": 100,  # documented maximum; the API has answered 20 per call regardless
                    "sort": "date",
                    "user_ip": user_ip,
                    "user_agent": user_agent,
                }
                if offset:
                    params["offset"] = offset
                if location:
                    params["location"] = location
                try:
                    resp = requests.get(_API_URL, params=params, headers=headers, timeout=self.timeout_api)
                    if resp.status_code == 403:
                        raise RuntimeError(
                            "Careerjet answered 403: your outgoing IP must be added in the Careerjet "
                            f"publisher dashboard (whitelist) — {resp.text[:160].strip()}")
                    resp.raise_for_status()
                    data = resp.json()
                except requests.RequestException as exc:
                    print(f"  WARN [careerjet {kw!r} p{page}]: {exc} — keeping what was fetched, not cached")
                    complete = False
                    break

                jobs = data.get("jobs", [])
                hits = data.get("hits", hits)
                # The same ad found by an earlier keyword comes back under another link: kept once
                new = []
                for j in jobs:
                    if _ad_id(j) not in seen:
                        seen.add(_ad_id(j))
                        new.append(j)
                records.extend(new)
                offset += len(jobs)
                # No new job = last page (or a repeated page); offset past the last hit = done
                if not new or (hits is not None and offset >= hits):
                    break
                if hits is None and page >= data.get("pages", 1):   # an answer without `hits`
                    break
                if offset > _MAX_OFFSET:
                    print(f"  WARN [careerjet {kw!r}]: the API's offset limit ({_MAX_OFFSET}) is reached, "
                          f"{hits - offset} of {hits} jobs not fetched")
                    break
                time.sleep(delay)
            else:
                print(f"  WARN [careerjet {kw!r}]: stopped at the page ceiling "
                      f"(limits.max_pages_per_source={self.max_pages}); {offset} of {hits} jobs fetched")

        if complete:
            self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location_str = raw.get("locations", "")
        url = raw.get("url", "")
        return {
            "source": SOURCE_NAME,
            "external_id": _ad_id(raw),
            "title": title,
            "company_name": raw.get("company", ""),
            "company_domain": None,
            "url": url,
            "location": location_str,
            "remote": "remote" in (title + " " + location_str).lower(),
            "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"),
            "salary_currency": raw.get("salary_currency_code"),
            "posting_language": self._detect_language(title),
            # The API's `date` is the day Careerjet last refreshed the ad (it moves forward over time)
            "date_posted": _posted_day(raw.get("date")),
            "date_found": date.today().isoformat(),
            "tags": [],
            # The API sends a snippet of at most ~200 characters. The job link opens a generic page
            # (same page for different jobs), so no detail page is loaded.
            "description": self._clean_description(re.sub(r"</?b>", "", raw.get("description") or "")) or None,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
