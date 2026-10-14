"""Reed — UK's largest job board.

Public website scraper via __NEXT_DATA__ — no API key required.

Reed is a Next.js site. Search result pages embed full job data in a
<script id="__NEXT_DATA__"> tag at props.pageProps.searchResults.jobs.
25 jobs per page; pageno param (1-indexed) advances through results.
Search: `/jobs/<keyword>-jobs?keywords=<keyword>&workingOption=remote` (Reed ignores `remote=true`).
Each job's `workingOption` is `remote`, `hybrid` or `onSite`; `remote` is set from it.
`eligibleUkOnly` (remote but UK-based only) is added to `tags`.

Description: the search-results payload only has jobDescriptionSnippet (truncated). The full
HTML body is on the job's own page, also a Next.js page, at
props.pageProps.consolidatedJobDetails.jobDetails.description. It is loaded through
`BaseSource._fetch_description` (this plugin overrides `_fetch_description_uncached`), so a job
page is not loaded during the keep/drop pass, never twice in a run, and not at all when the job's
full description was saved on an earlier run. When a job page fails, the snippet is stored and
the job is marked `raw_data["detail"]["snippet_only"]`; such a job's page is tried again next run.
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
_SALARY_PERIOD = {5: "per year", 2: "per day", 1: "per hour"}  # checked against the job pages
_HIDDEN_SALARY = {16: "Salary negotiable", 64: "Competitive salary"}  # amounts not shown on the site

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

        enough = False
        for keyword in keywords:
            if enough:
                break
            slug = _keyword_to_slug(keyword)
            for page in range(1, self.max_pages + 1):
                try:
                    resp = requests.get(
                        f"{_BASE_URL}{_JOBS_PATH.format(slug=slug)}",
                        params={"keywords": keyword.lower(), "workingOption": "remote",
                                "pageno": str(page)},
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
                    # A promoted job can also appear in the normal results of the same page
                    for j in jobs:
                        job_id = str(j.get("jobDetail", {}).get("jobId", ""))
                        if job_id and job_id not in seen_ids:
                            seen_ids.add(job_id)
                            records.append(j)
                    total = search.get("count", 0)
                    enough = self.enough_jobs(records)
                    if page * _PAGE_SIZE >= total or enough:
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

        working_option = detail.get("workingOption")
        is_remote = working_option == "remote"

        # Scout's salary fields are yearly. Reed's salaryType: 5 per year, 2 per day, 1 per hour.
        # Some salaryDescription codes mean the site hides the amounts (_HIDDEN_SALARY).
        salary_min = salary_max = None
        salary_tag = None
        low, high = detail.get("salaryFrom"), detail.get("salaryTo")
        if detail.get("salaryDescription") in _HIDDEN_SALARY:
            salary_tag = _HIDDEN_SALARY[detail["salaryDescription"]]
        elif low or high:
            period = _SALARY_PERIOD.get(detail.get("salaryType"))
            if period == "per year":
                salary_min, salary_max = low, high
            else:
                amount = "–".join(f"{v:g}" for v in dict.fromkeys(v for v in (low, high) if v))
                salary_tag = f"GBP {amount} {period or 'salary type ' + str(detail.get('salaryType'))}"

        raw_url = raw.get("url", "")
        url = (_BASE_URL + raw_url) if raw_url.startswith("/") else raw_url

        date_posted = (
            (detail.get("dateCreated") or detail.get("displayDate") or "")[:10] or None
        )

        tags = [working_option] if working_option else []
        if detail.get("eligibleUkOnly"):
            tags.append("UK only")
        if salary_tag:
            tags.append(salary_tag)
        if detail.get("isFullTime"):
            tags.append("Full-time")
        if detail.get("isPartTime"):
            tags.append("Part-time")
        if detail.get("taxonomyLevel2"):
            tags.append(detail["taxonomyLevel2"])

        description = self._fetch_description(url)
        snippet_only = not description
        if snippet_only:
            description = self._clean_description(snippet)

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
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": {**raw, "detail": {"snippet_only": True}} if snippet_only else raw,
        }

    def _known_description(self, url: str) -> str | None:
        """A job saved with only the search snippet (its page failed) is not reused, so the job
        page is tried again."""
        if ((self._known_job(url) or {}).get("detail") or {}).get("snippet_only"):
            return None
        return super()._known_description(url)

    def _fetch_description_uncached(self, url: str, selector: str | None = None) -> str | None:
        """Load the job's own page and pull the full HTML description out of its __NEXT_DATA__
        blob. normalize() falls back to the search-result snippet on any failure."""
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
