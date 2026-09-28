"""jobup_ch — jobup.ch (Switzerland) via the site's own search service.

Search: `GET https://job-search-api.jobup.ch/search?query=<keyword>&page=N` (the service behind the
site's search page; 20 jobs per page, `numPages`), one search per profile keyword, deduped by job id.
The site has no working remote filter (`onlyremote=true` changes nothing).
Each job's page `https://www.jobup.ch/en/jobs/detail/<id>/` carries a schema.org `JobPosting`
JSON-LD: full description, `jobBenefits`, `baseSalary`, `employmentType`, `datePosted`,
`jobLocationType`. Work mode from the ad's own words: **remote** (full remote — `jobLocationType`
TELECOMMUTE, "Remote" in the title, or phrases such as "fully remote", "100% remote", "remote
position") → `remote: True`; **hybrid** (partial home office — "home office", "remote work",
"up to 50% remote", "hybrid", "télétravail") → `remote: False`, tag "hybrid", location
"<city>, Switzerland (hybrid)", and still kept (this plugin's `_matches_profile`); anything else is
an on-site Swiss job, dropped by the keep filter. The keep filter needs the job page, so job pages
are loaded in `fetch()`; a kept job's page data is saved in `raw_data["detail"]` and reused.
jobup.ch redirects a search written with `+` for spaces to `%20`, which loops without cookies:
all requests go through one `requests.Session` and encode spaces as `%20`.
jobs_ch.py reuses this class with the jobs.ch addresses (same platform, same data).
"""

import json
import re
from datetime import date
from urllib.parse import quote, urlencode

import requests
from bs4 import BeautifulSoup

from discovery.base import BaseSource

SOURCE_NAME = "jobup_ch"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}
# Work mode from the ad's own words. The bare word "remote" also means remote support, remote
# sensing, etc., so only phrases about how the job is done count.
# Full remote: the job can be done from anywhere / entirely remotely.
_FULL_REMOTE_RE = re.compile(
    r"\b(fully[\s-]remote|full[\s-]remote|100\s?%\s?remote|remote[\s-](?:first|only)"
    r"|remote (?:position|role|job)|work(?:ing)?(?: remotely)? from anywhere|location\s*:\s*remote"
    r"|t[ée]l[ée]travail (?:à )?100\s?%)", re.I)
_REMOTE_TITLE_RE = re.compile(r"\bremote\b", re.I)
# Partial: some home office / remote days, living in Switzerland (hybrid).
_PARTIAL_RE = re.compile(
    r"\b(remote[\s-]?(?:work(?:ing)?|options?|possible|friendly|basis|days?)|work(?:ing)? remotely"
    r"|\d+\s?%\s?remote|home[\s-]?office|homeoffice|work(?:ing)? from home|hybrid|hybride"
    r"|t[ée]l[ée]travail|mobiles? arbeiten)\b", re.I)


def _work_mode(title: str, text: str, location_type) -> str | None:
    """'remote' (full remote), 'hybrid' (partial home office) or None (nothing said)."""
    if location_type == "TELECOMMUTE" or _REMOTE_TITLE_RE.search(title) or _FULL_REMOTE_RE.search(text):
        return "remote"
    if _PARTIAL_RE.search(text):
        return "hybrid"
    return None


def _parse_job_page(html: str) -> dict:
    """Fields from the job page's JobPosting JSON-LD (empty dict when there is none)."""
    for script in BeautifulSoup(html, "lxml").find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "", strict=False)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(data, dict) or data.get("@type") != "JobPosting":
            continue
        benefits = data.get("jobBenefits")
        salary = data.get("baseSalary") or {}
        value = salary.get("value") if isinstance(salary, dict) else {}
        return {
            "description": data.get("description"),
            "benefits": benefits if isinstance(benefits, str) else ", ".join(benefits or []),
            "employment_type": data.get("employmentType"),
            "location_type": data.get("jobLocationType"),
            "date_posted": data.get("datePosted"),
            "salary": {"currency": salary.get("currency"), "min": (value or {}).get("minValue"),
                       "max": (value or {}).get("maxValue"), "unit": (value or {}).get("unitText")}
                      if isinstance(salary, dict) else {},
        }
    return {}


class JobupChSource(BaseSource):
    SOURCE_NAME = SOURCE_NAME
    SITE = "https://www.jobup.ch"
    API_URL = "https://job-search-api.jobup.ch/search"
    JOB_URL = "https://www.jobup.ch/en/jobs/detail/{id}/"

    def __init__(self, config: dict):
        super().__init__(config)
        self._session = requests.Session()
        self._detail_cache: dict[str, dict] = {}
        self._api_headers = {**_HEADERS, "Accept": "application/json",
                             "Origin": self.SITE, "Referer": self.SITE + "/"}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = [k for k in (profile.get("keywords") or []) if k.strip()]
        records, seen, complete = [], set(), True
        for kw in keywords:
            for page in range(1, self.max_pages + 1):
                url = self.API_URL + "?" + urlencode({"query": kw, "page": page}, quote_via=quote)
                try:
                    resp = self._session.get(url, headers=self._api_headers, timeout=self.timeout_api)
                    resp.raise_for_status()
                    data = resp.json()
                except (requests.RequestException, ValueError) as exc:
                    print(f"  WARN [{self.SOURCE_NAME} {kw!r} p{page}]: {exc} — keeping what was fetched, not cached")
                    complete = False
                    break
                new = [d for d in data.get("documents", []) if d.get("id") and d["id"] not in seen]
                for d in new:
                    seen.add(d["id"])
                    d["_url"] = self.JOB_URL.format(id=d["id"])
                    d["_detail"] = self._detail(d["_url"])
                    records.append(d)
                if not new or page >= data.get("numPages", 0):
                    break
            else:
                print(f"  WARN [{self.SOURCE_NAME} {kw!r}]: stopped at the page ceiling "
                      f"(network.max_pages_per_source={self.max_pages})")

        if complete:
            self._save_cache(records)
        return records

    def _matches_profile(self, normalized: dict, profile: dict) -> bool:
        """Also keep hybrid jobs (partial home office in Switzerland): not remote, kept on purpose."""
        return super()._matches_profile(normalized, profile) or "hybrid" in (normalized.get("tags") or [])

    def _detail(self, url: str) -> dict:
        """The job page's JobPosting data: reused when saved on an earlier run, else loaded once."""
        known = (self._known_job(url) or {}).get("detail")
        if known:
            self._count_detail(reused=True)
            return known
        if url in self._detail_cache:
            return self._detail_cache[url]
        try:
            resp = self._session.get(url, headers=_HEADERS, timeout=self.timeout_scraper)
            resp.raise_for_status()
            detail = _parse_job_page(resp.text)
        except requests.RequestException as exc:
            print(f"  WARN [{self.SOURCE_NAME}] job page failed for {url}: {exc}")
            detail = {}
        self._detail_cache[url] = detail
        self._count_detail(reused=False)
        return detail

    def normalize(self, raw: dict) -> dict:
        detail = raw.get("_detail") or {}
        title = raw.get("title", "")
        description = self._clean_description(detail.get("description") or "") or ""
        mode = _work_mode(title, description + " " + (detail.get("benefits") or ""), detail.get("location_type"))
        remote = mode == "remote"

        city = raw.get("place") or next((l.get("city") for l in raw.get("locations") or [] if l.get("city")), "")
        location = ", ".join(p for p in (city, "Switzerland") if p)
        if mode == "hybrid":
            location += " (hybrid)"

        salary_min = salary_max = salary_currency = None
        sal = detail.get("salary") or {}
        if (sal.get("min") or sal.get("max")) and (sal.get("unit") or "").upper() == "YEAR":
            salary_min, salary_max, salary_currency = sal.get("min"), sal.get("max"), sal.get("currency")

        tags = [mode] if mode else []
        if isinstance(detail.get("employment_type"), str):
            tags.append(detail["employment_type"])
        grades = raw.get("employmentGrades") or []
        if grades:
            tags.append(f"{grades[-1]}%")
        date_posted = (detail.get("date_posted") or raw.get("initialPublicationDate") or "")[:10] or None

        return {
            "source": self.SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": title,
            "company_name": (raw.get("company") or {}).get("name", ""),
            "company_domain": None,
            "url": raw.get("_url", ""),
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(title + " " + description),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": description or None,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": {**{k: v for k, v in raw.items() if k != "_detail"}, "detail": detail},
        }
