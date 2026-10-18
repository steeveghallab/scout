"""Workable — two routes, both public, no key.

1. Search across every company on Workable: `GET https://jobs.workable.com/api/v1/jobs` (the API
   behind jobs.workable.com; not in Workable's published docs). Params: `query`, `workplace=remote`,
   `location` (a city or country name), `pageToken` (from the previous answer's `nextPageToken`),
   20 jobs per page. Per profile keyword: one remote query, plus one query per non-remote profile
   location. The list answer carries the full description, requirements and benefits.
2. Company boards: `POST https://apply.workable.com/api/v3/accounts/{token}/jobs` for each token in
   `DEFAULT_TOKENS` + config `workable.tokens: {token: "Company Name"}`.
"""

import time
from datetime import date
from urllib.parse import urlparse

import requests

from discovery.base import BaseSource
from discovery.places import city_name

SOURCE_NAME = "workable"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_SEARCH_URL = "https://jobs.workable.com/api/v1/jobs"
_API_URL = "https://apply.workable.com/api/v3/accounts/{token}/jobs"
_HEADERS = {"Accept": "application/json"}

DEFAULT_TOKENS: dict[str, str] = {
    "skyscanner": "Skyscanner",
    "factorial": "Factorial",
    "gft": "GFT Technologies",
}


class WorkableSource(BaseSource):

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("workable", {}).get("tokens", {})
        return {**DEFAULT_TOKENS, **extra}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records, complete = self._fetch_search(profile)
        if not self.enough_jobs(records):
            records += self._fetch_company_boards(records)

        if complete:
            self._save_cache(records)
        return records

    def _get(self, params: dict) -> dict:
        """One search page; one retry after a 429, a timeout or a 5xx."""
        for attempt in (1, 2):
            try:
                resp = requests.get(_SEARCH_URL, params=params, headers={"User-Agent": self.identify_as, **_HEADERS},
                                    timeout=self.timeout_api)
            except requests.Timeout:
                if attempt == 2:
                    raise
                time.sleep(self.site_wait_seconds(_SEARCH_URL))
                continue
            if attempt == 1 and (resp.status_code == 429 or resp.status_code >= 500):
                retry_after = resp.headers.get("Retry-After", "")
                time.sleep(int(retry_after) if retry_after.isdigit() else self.retry_wait_seconds())
                continue
            resp.raise_for_status()
            return resp.json()

    def _fetch_search(self, profile: dict) -> tuple[list[dict], bool]:
        keywords = [k for k in (profile.get("keywords") or []) if k.strip()]
        cities = [city_name(loc) for loc in (profile.get("locations") or []) if loc.lower() != "remote"]
        filters = [{"workplace": "remote"}] + [{"location": c} for c in cities]

        records, seen, complete = [], set(), True
        for kw in keywords:
            for flt in filters:
                token = None
                for page in range(1, self.max_pages + 1):
                    params = {"query": kw, **flt}
                    if token:
                        params["pageToken"] = token
                    try:
                        data = self._get(params)
                    except (requests.RequestException, ValueError) as exc:
                        print(f"  WARN [workable search {kw!r} {flt} p{page}]: {exc} — keeping what was "
                              f"fetched, not cached")
                        complete = False
                        break
                    new = [j for j in data.get("jobs", []) if j.get("id") not in seen]
                    for j in new:
                        seen.add(j.get("id"))
                        j["_via"] = "search"
                    records.extend(new)
                    if self.enough_jobs(records):
                        return records, complete
                    token = data.get("nextPageToken")
                    if not new or not token:
                        break
                else:
                    print(f"  WARN [workable search {kw!r} {flt}]: stopped at the page ceiling "
                          f"(limits.max_pages_per_source={self.max_pages}); "
                          f"{data.get('totalSize')} jobs listed")
        return records, complete

    def _fetch_company_boards(self, found: list[dict]) -> list[dict]:
        """`found`: the search's records, counted with the boards' for `max_jobs_per_source`."""
        records = []
        for token, company_name in self._tokens().items():
            try:
                resp = requests.post(
                    _API_URL.format(token=token),
                    json={"query": "", "location": [], "department": [], "worktype": [], "remote": []},
                    headers={"User-Agent": self.identify_as, **_HEADERS, "Content-Type": "application/json"},
                    timeout=self.timeout_api,
                )
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                for job in resp.json().get("results", []):
                    job["_company_name"] = company_name
                    job["_token"] = token
                    records.append(job)
            except Exception as exc:
                print(f"  WARN [workable/{token}]: {exc}")
            if self.enough_jobs(found + records):
                break
        return records

    def normalize(self, raw: dict) -> dict:
        if raw.get("_via") == "search":
            return self._normalize_search(raw)
        return self._normalize_board(raw)

    def _normalize_search(self, raw: dict) -> dict:
        loc = raw.get("location") or {}
        remote = raw.get("workplace") == "remote" or "TELECOMMUTE" in (raw.get("locations") or [])
        location = ", ".join(p for p in (loc.get("city"), loc.get("subregion"), loc.get("countryName")) if p)
        company = raw.get("company") or {}
        website = company.get("website") or ""
        domain = urlparse(website if "://" in website else f"http://{website}").netloc.lower()
        domain = domain[4:] if domain.startswith("www.") else domain
        body = "\n".join(s for s in (raw.get("description"), raw.get("requirementsSection"),
                                     raw.get("benefitsSection")) if s)
        title = raw.get("title", "")
        lang = raw.get("language")
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": title,
            "company_name": company.get("title", ""),
            "company_domain": domain or None,
            "url": raw.get("url", ""),
            "location": location or ("Remote" if remote else ""),
            "remote": remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": lang if lang in ("en", "fr", "es") else self._detect_language(title),
            "date_posted": (raw.get("created") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [t for t in (raw.get("department"), raw.get("employmentType")) if t],
            "description": self._clean_description(body),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }

    def _normalize_board(self, raw: dict) -> dict:
        location = ", ".join(filter(None, [raw.get("city"), raw.get("state"), raw.get("country")]))
        is_remote = bool(raw.get("telecommuting")) or raw.get("workplace") == "remote" or bool(raw.get("remote"))
        url = raw.get("url", "") or raw.get("shortlink", "")
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("shortcode", ""),
            "title": raw.get("title", ""),
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(raw.get("title", "")),
            "date_posted": (raw.get("published_on") or raw.get("created_at") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [t for t in [raw.get("department"), raw.get("employment_type")] if t],
            "description": self._fetch_description(url),
            "apply_url": raw.get("shortlink"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
