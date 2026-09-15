"""Reed — UK's largest job board.

Public website scraper via __NEXT_DATA__ — no API key required.
Replaced Official API (key-gated) with __NEXT_DATA__ scraper — 2026-09-14.

Reed is a Next.js site. Search result pages embed full job data in a
<script id="__NEXT_DATA__"> tag at props.pageProps.searchResults.jobs.
25 jobs per page; pageno param (1-indexed) advances through results.
All results are from a remote=true filtered search, so remote=True for all.

Description: the search-results payload only has jobDescriptionSnippet (truncated).
Full HTML body is available with one extra request per kept job, from the job's own
detail page — also a Next.js page, at props.pageProps.consolidatedJobDetails.jobDetails.description
(found 2026-09-15, fixing the previously-documented snippet-only limitation).
"""

import json
import requests
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import BaseSource

SOURCE_NAME = "reed"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_BASE_URL = "https://www.reed.co.uk"
_JOBS_PATH = "/jobs/{slug}"
_PAGE_SIZE = 25

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "en-GB,en;q=0.9",
}


def _keyword_to_slug(keyword: str) -> str:
    """Convert 'product manager' → 'product-manager-jobs'."""
    return keyword.lower().replace(" ", "-") + "-jobs"


class ReedSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = (profile.get("keywords") or ["product manager"])[:3]
        records: list[dict] = []
        seen_ids: set[str] = set()

        for keyword in keywords:
            slug = _keyword_to_slug(keyword)
            for page in range(1, self.max_pages + 1):
                try:
                    resp = requests.get(
                        f"{_BASE_URL}{_JOBS_PATH.format(slug=slug)}",
                        params={"remote": "true", "pageno": str(page)},
                        headers=_HEADERS,
                        timeout=self.timeout_scraper,
                    )
                    resp.raise_for_status()
                    soup = BeautifulSoup(resp.text, "lxml")
                    nd = soup.find("script", id="__NEXT_DATA__")
                    if not nd:
                        print(f"  WARN [reed/{slug} p{page}]: no __NEXT_DATA__ — page structure may have changed")
                        break
                    data = json.loads(nd.string)
                    search = (
                        data.get("props", {})
                        .get("pageProps", {})
                        .get("searchResults", {})
                    )
                    jobs = search.get("jobs", []) + search.get("promotedJobs", [])
                    if not jobs:
                        break
                    new = [
                        j for j in jobs
                        if str(j.get("jobDetail", {}).get("jobId", "")) not in seen_ids
                    ]
                    seen_ids.update(
                        str(j.get("jobDetail", {}).get("jobId", "")) for j in new
                    )
                    records.extend(new)
                    total = search.get("count", 0)
                    if page * _PAGE_SIZE >= total:
                        break
                except (requests.RequestException, json.JSONDecodeError, KeyError) as exc:
                    print(f"  WARN [reed/{slug} p{page}]: {exc}")
                    break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        detail = raw.get("jobDetail") or {}
        title = detail.get("jobTitle", "")
        location_str = detail.get("displayLocationName", "")
        snippet = detail.get("jobDescriptionSnippet", "")

        # All results are from a remote=true filtered search
        is_remote = True

        salary_min = detail.get("salaryFrom")
        salary_max = detail.get("salaryTo")
        try:
            salary_min = float(salary_min) if salary_min is not None else None
            salary_max = float(salary_max) if salary_max is not None else None
        except (ValueError, TypeError):
            salary_min = salary_max = None

        raw_url = raw.get("url", "")
        url = (_BASE_URL + raw_url) if raw_url.startswith("/") else raw_url

        date_posted = (
            (detail.get("dateCreated") or detail.get("displayDate") or "")[:10] or None
        )

        tags = []
        if detail.get("isFullTime"):
            tags.append("Full-time")
        if detail.get("isPartTime"):
            tags.append("Part-time")
        if detail.get("taxonomyLevel2"):
            tags.append(detail["taxonomyLevel2"])

        description = self._fetch_full_description(url) or self._clean_description(snippet)

        return {
            "source": SOURCE_NAME,
            "external_id": str(detail.get("jobId", "")),
            "title": title,
            "company_name": detail.get("ouName", ""),
            "company_domain": None,
            "url": url,
            "location": location_str,
            "remote": is_remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": "GBP" if (salary_min or salary_max) else None,
            "posting_language": self._detect_language(title + " " + snippet),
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

    def _fetch_full_description(self, url: str) -> str | None:
        """Fetch the job's own detail page and pull the full HTML description out of its
        __NEXT_DATA__ blob. Falls back to the search-result snippet (in normalize()) on
        any failure — same soft-fail contract as the generic _fetch_description()."""
        if not url:
            return None
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=self.timeout_scraper)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")
            nd = soup.find("script", id="__NEXT_DATA__")
            if not nd:
                return None
            data = json.loads(nd.string)
            html_body = (
                data.get("props", {})
                .get("pageProps", {})
                .get("consolidatedJobDetails", {})
                .get("jobDetails", {})
                .get("description")
            )
            return self._clean_description(html_body) if html_body else None
        except (requests.RequestException, json.JSONDecodeError, KeyError, AttributeError) as exc:
            print(f"  WARN [reed] full description fetch failed for {url}: {exc}")
            return None
