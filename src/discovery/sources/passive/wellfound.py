"""wellfound — Playwright scraper for Wellfound (formerly AngelList Talent).

Role search `/role/r/product-manager?remote=true&page=N` (~40 jobs per page, no login), rendered
with `domcontentloaded` + wait for `a[href^="/jobs/"]`. Every job is read from the page's
`__NEXT_DATA__` Apollo cache (`props.pageProps.apolloState.data`), not from the HTML:
`JobListingSearchResult:<id>` entries hold title, `remote`, `locationNames`,
`acceptedRemoteLocationNames` (countries a remote hire may live in), `compensation`, full
`description` (Markdown), `liveStartAt` (unix seconds), `jobType`, `slug`; the company is the
`StartupResult` whose `highlightedJobListings` points to the job. Job pages answer 403 to plain
requests, so none are loaded.
"""

import json
from datetime import date, datetime, timezone

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "wellfound"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_BASE_URL = "https://wellfound.com"
_SEARCH_URL = "https://wellfound.com/role/r/product-manager?remote=true&page={page}"
_WAIT_SEL = "a[href^='/jobs/']"


def _jobs_from_page(html: str) -> list[dict] | None:
    """Job records from the page's Apollo cache; None when the page has no `__NEXT_DATA__`."""
    script = BeautifulSoup(html, "lxml").find("script", id="__NEXT_DATA__")
    if not script or not script.string:
        return None
    cache = (json.loads(script.string).get("props", {}).get("pageProps", {})
             .get("apolloState", {}).get("data", {}))
    company_of: dict[str, dict] = {}
    for key, entry in cache.items():
        if key.startswith("StartupResult:"):
            for ref in entry.get("highlightedJobListings") or []:
                company_of[ref.get("__ref", "")] = {"name": entry.get("name"), "slug": entry.get("slug")}
    jobs = []
    for key, entry in cache.items():
        if not key.startswith("JobListingSearchResult:"):
            continue
        company = company_of.get(key, {})
        jobs.append({**{k: v for k, v in entry.items() if k != "__typename"},
                     "_company": company.get("name"), "_company_slug": company.get("slug")})
    return jobs


class WellfoundSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen_ids = set()

        try:
            for page_num in range(1, self.max_pages + 1):
                html = fetch_rendered(_SEARCH_URL.format(page=page_num), wait_for=_WAIT_SEL,
                                      timeout=25000, wait_until="domcontentloaded")
                jobs = _jobs_from_page(html)
                if jobs is None:
                    print(f"  WARN [{SOURCE_NAME}] page {page_num}: no __NEXT_DATA__ on the page — stopped")
                    break
                new = [j for j in jobs if j.get("id") and j["id"] not in seen_ids]
                if not new:
                    break
                seen_ids.update(j["id"] for j in new)
                records.extend(new)
                if self.enough_jobs(records):
                    break
            else:
                print(f"  WARN [{SOURCE_NAME}]: stopped at the page ceiling "
                      f"(limits.max_pages_per_source={self.max_pages}); more pages may exist")

        except BrowserNotAvailableError:
            print(f"  WARN [{SOURCE_NAME}]: Playwright not installed — skipping")
            return []
        except Exception as e:
            print(f"  WARN [{SOURCE_NAME}]: render error — {e}")
            return []

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = (raw.get("title") or "").strip()
        remote = bool(raw.get("remote"))
        places = raw.get("locationNames") or []
        allowed = raw.get("acceptedRemoteLocationNames") or []
        if remote:
            location = "Remote" + (": " + ", ".join(allowed) if allowed else "")
            if places:
                location += " (" + ", ".join(places) + ")"
        else:
            location = ", ".join(places)

        salary_min, salary_max, salary_currency = self._parse_salary_range(raw.get("compensation") or "")

        started = raw.get("liveStartAt")
        date_posted = (datetime.fromtimestamp(started, tz=timezone.utc).date().isoformat()
                       if isinstance(started, (int, float)) else None)

        job_id = str(raw.get("id", ""))
        slug = raw.get("slug") or ""
        url = f"{_BASE_URL}/jobs/{job_id}-{slug}" if slug else f"{_BASE_URL}/jobs/{job_id}"

        return {
            "source": SOURCE_NAME,
            "external_id": job_id,
            "title": title,
            "company_name": raw.get("_company") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(title + " " + (raw.get("description") or "")),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": [t for t in (raw.get("jobType"), raw.get("primaryRoleTitle")) if t],
            "description": self._clean_description(raw.get("description") or ""),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
