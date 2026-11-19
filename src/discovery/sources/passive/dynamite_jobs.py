"""Dynamite Jobs — the site's own Algolia search index.

The listing page (`/remote-jobs`) is a React app that loads its jobs from Algolia (index
`prod_jobs`). One browser page load captures the application id and the public search key from
that request (they are not in the static JS files); then the index is queried directly with plain
`requests`. Each hit carries everything: title, full description (`descriptionHTML`), company,
`publishedAt`, `salary` (`type` hourly / monthly / yearly), `locationSlugs` (regions and country
codes applicants may live in), `status` ("published" or "finished") and `flags`.

Filter: `flags.isVisible:true` and `flags.isBlocked:false` (what the site shows), then
`status == "published"` in code — `status` is not filterable in the index, and the listing page
also mixes in finished jobs whose pages the site no longer serves. Hits with less than
`_MIN_DESCRIPTION` characters of description are skipped: they are the site's internal test
entries ("Pentest Probe Job", "ZZ Integration Test Job Host …").
A search returns at most 1,000 hits, so two searches cover the index: jobs open to the US
(`locationSlugs:US`) and all others (`locationSlugs:-US`). All listings are remote.

The index accepts `numericFilters` on `publishedAt` (checked live 2026-11-17: 200 with it, 1,167 of
the ~37k hits with no filter had `publishedAt` within the last 30 days): each search asks only for
jobs since `fetch_since()` (first run: one month back), so the fetch is complete once both splits
are read. The query also needs a `Referer: https://dynamitejobs.com/` header — without it the site
answers every request 403 Forbidden (checked live 2026-11-17; the credentials themselves were fine).
"""

import re
from datetime import date, datetime, timezone

import requests

from discovery.base import BaseSource
from discovery.browser import BrowserNotAvailableError
from discovery.dates import date_value

SOURCE_NAME = "dynamite_jobs"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = True

_BASE_URL = "https://dynamitejobs.com"
_LISTING_URL = f"{_BASE_URL}/remote-jobs"
_INDEX = "prod_jobs"
_MAX_HITS = 1000  # the site's limit, algolia.com/doc/api-reference/api-parameters/hitsPerPage: max 1000
_VISIBLE = ["flags.isVisible:true", "flags.isBlocked:false"]
_SPLITS = [["locationSlugs:US"], ["locationSlugs:-US"]]
_MIN_DESCRIPTION = 20  # the site's own test entries, dynamitejobs.com/remote-jobs: under 20 characters of description
_SALARY_PERIOD = {"yearly": "year", "monthly": "month", "weekly": "week", "daily": "day", "hourly": "hour"}  # salary.type
_REGIONS = {
    "europe": "Europe", "latinamerica": "Latin America", "southamerica": "South America",
    "northamerica": "North America", "asia": "Asia", "africa": "Africa", "oceania": "Oceania",
    "australia": "Australia", "middleeast": "Middle East", "worldwide": "Worldwide",
    "anywhere": "Anywhere",
}
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def _search_credentials(timeout_ms: int) -> tuple[str, str]:
    """Load the listing page once and read the Algolia application id + search key from the
    site's own search request."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise BrowserNotAvailableError("Playwright is not installed")
    seen: dict = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_context(user_agent=_UA).new_page()
            page.on("request", lambda r: seen.setdefault("url", r.url)
                    if "algolia.net" in r.url and "/queries" in r.url else None)
            page.goto(_LISTING_URL, wait_until="domcontentloaded", timeout=timeout_ms)
            page.wait_for_selector("li.result-item", timeout=timeout_ms)
        finally:
            browser.close()
    params = dict(re.findall(r"x-algolia-(api-key|application-id)=([^&]+)", seen.get("url", "")))
    if "application-id" not in params or "api-key" not in params:
        raise RuntimeError("the listing page made no Algolia search request")
    return params["application-id"], params["api-key"]


class DynamiteJobsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            app_id, api_key = _search_credentials(self.timeout_browser * 1000)
        except BrowserNotAvailableError:
            print(f"  WARN [{SOURCE_NAME}]: Playwright not installed — skipping")
            return []
        except Exception as e:
            print(f"  WARN [{SOURCE_NAME}]: could not read the search key — {e}")
            return []

        url = f"https://{app_id.lower()}-dsn.algolia.net/1/indexes/*/queries"
        headers = {"X-Algolia-Application-Id": app_id, "X-Algolia-API-Key": api_key,
                   "Content-Type": "application/json", "Referer": f"{_BASE_URL}/"}
        since_ms = int(datetime.combine(self.fetch_since(), datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000)
        records, seen = [], set()

        def search(split: list, read: list) -> list:
            """Every page of `split` ("locationSlugs:US" or "locationSlugs:-US"), its new kept jobs
            added to `read` and `records`; a request that fails or answers with no usable result is
            an error of this search."""
            for page in range(self.max_pages):
                body = {"requests": [{"indexName": _INDEX, "query": "", "hitsPerPage": _MAX_HITS,
                                      "page": page, "facetFilters": _VISIBLE + split,
                                      "numericFilters": [f"publishedAt>={since_ms}"]}]}
                with self.site_request(url):
                    resp = requests.post(url, headers=headers, json=body, timeout=self.timeout_api)
                resp.raise_for_status()
                result = resp.json()["results"][0]
                if page == 0 and result.get("nbHits", 0) > _MAX_HITS:
                    print(f"  WARN [{SOURCE_NAME} {split[0]}]: {result['nbHits']} jobs, only the first "
                          f"{_MAX_HITS} can be read — split this search further")
                hits = [h for h in result.get("hits", []) if h.get("objectID") not in seen]
                for h in hits:
                    seen.add(h.get("objectID"))
                    text = h.get("description") or h.get("descriptionHTML") or ""
                    if h.get("status") == "published" and len(text.strip()) >= _MIN_DESCRIPTION:
                        read.append(h)
                        records.append(h)
                if self.enough_jobs(records) or not hits or page + 1 >= result.get("nbPages", 0):
                    break
            return read

        for split in _SPLITS:
            if self.enough_jobs(records):
                break
            read: list = []
            self.run_search(split[0], lambda s=split, r=read: search(s, r), jobs_of=lambda f: f, read=read)

        self.mark_fetch_complete()
        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        company = raw.get("company") or {}
        slug = raw.get("slug") or raw.get("objectID", "")
        username = company.get("username") or ""
        url = f"{_BASE_URL}/company/{username}/remote-job/{slug}" if username else f"{_BASE_URL}/{raw.get('path', '')}"

        places = [_REGIONS.get(s, s) for s in (raw.get("locationSlugs") or [])]
        location = ("Remote: " + ", ".join(places)) if places else "Remote"

        tags = []
        job_type = ((raw.get("type") or {}).get("name") or {}).get("display")
        if job_type:
            tags.append(job_type)
        sal = raw.get("salary") or {}
        salary_min, salary_max, salary_currency, salary_tag = self._salary_by_period(
            {"min": sal.get("from"), "max": sal.get("to"), "currency": sal.get("currency"),
             "unit": _SALARY_PERIOD.get(sal.get("type"), sal.get("type"))} if sal.get("public") else {})
        if salary_tag:
            tags.append(salary_tag)
        tags += [s.get("name") for s in (raw.get("skills") or []) if isinstance(s, dict) and s.get("name")]

        date_posted = date_value(raw.get("publishedAt"))
        title = raw.get("title", "")
        description = self._clean_description(raw.get("descriptionHTML") or raw.get("description") or "")

        return {
            "source": SOURCE_NAME,
            "external_id": slug,
            "title": title,
            "company_name": company.get("name", ""),
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": True,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(title + " " + (description or "")),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
