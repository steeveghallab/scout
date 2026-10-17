"""Paradigma Digital — Single-company job board for Paradigma Digital (Spanish consultancy).

Job URLs are the union of the sitemap (`/sitemap.xml`, `/empleo/ofertas/<slug>/` entries) and the
listing page (`div.grid.pd-accordion` `<a>` links): checked live, the two sources return disjoint
sets of real, live postings (the sitemap's 11 did not include any of the listing page's 7), so
neither is a superset of the other — both must be read. Each URL is only kept as a job if its
detail page has a real `JobPosting` JSON-LD (filters out the bare `/empleo/`, `/empleo/ofertas/`
index pages and unrelated blog posts that also match the URL substring). Job titles come from the
`<title>` tag (with the trailing "- Paradigma" stripped): the JSON-LD's own `title` field and the
page's `<h1>` are both a short, generic label (e.g. "Systems Cloud" for a "Systems Cloud Engineer"
posting), not the real title. No per-job metadata on the listing page (no location/date).
Company: always "Paradigma Digital". posting_language = "es".

The detail page has a `JobPosting` JSON-LD script with a real address — but it is the same
Pozuelo de Alarcón (Madrid) HQ address on every listing, and `jobLocationType` (schema.org's own
remote flag) is always `None`: this site has no per-job location or remote signal. The "Flexibilidad
y trabajo en remoto" text on every page is identical, generic "what we offer" copy, not a per-job
fact — never used to set `remote`. The JSON-LD carries unescaped raw newlines inside `description`
on most pages, invalid per strict JSON — `json.loads(..., strict=False)` handles it. That
`description` field is itself a truncated intro ending in "…"; the real full-text body is
client-side JS, not in the server-rendered HTML, so the snippet is kept as-is, same as
Adzuna/Careerjet.
"""

import html
import json
import re
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource

SOURCE_NAME = "paradigma_digital"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 3
NEEDS_BROWSER = False

_BASE_URL = "https://www.paradigmadigital.com"
_JOBS_URL = "https://www.paradigmadigital.com/empleo/ofertas/"
_SITEMAP_URL = "https://www.paradigmadigital.com/sitemap.xml"
_JOB_URL_RE = re.compile(r"https://www\.paradigmadigital\.com/empleo/ofertas/[^/<\"]+/?")
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}


class ParadigmaDigitalSource(BaseSource):

    def __init__(self, config: dict):
        super().__init__(config)
        self._detail_cache: dict[str, dict] = {}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        # A page that cannot be read is printed and listed as not fetched (run_search): its jobs are left
        # out, the other pages still run, and the fetch is neither reported complete nor cached.
        sitemap_urls = self.run_search("sitemap", self._job_urls_from_sitemap) or []
        listing_urls = self.run_search("listing page", self._job_urls_from_listing) or []
        urls = {u.rstrip("/") + "/" for u in (*sitemap_urls, *listing_urls)}
        records = []
        cut_short = False

        for url in urls:
            # Every job's detail page is loaded here, in fetch(), not deferred to normalize():
            # the keep filter needs the real location/remote before it decides, and this is a
            # single-company board (a handful of jobs per run), so loading every detail page is
            # cheap. A sitemap URL is only kept as a job if its detail page has a real JobPosting
            # (filters out index pages and unrelated URLs that also match the /empleo/ofertas/
            # prefix).
            detail = self._detail(url)
            if not detail.get("title"):
                continue

            slug = url.rstrip("/").split("/")[-1]
            records.append({
                "external_id": slug,
                "title": detail["title"],
                "company_name": "Paradigma Digital",
                "company_domain": "paradigmadigital.com",
                "url": url,
                "location": detail.get("location"),
                "remote": detail.get("remote", False),
                "description": detail.get("description"),
                "date_posted": detail.get("date_posted"),
            })
            if self.enough_jobs(records):
                cut_short = True   # max_jobs_per_source: the other job pages were not read
                break

        if not cut_short:
            self.mark_fetch_complete()   # every page was read (not when a page failed: search_not_fetched)
        self._save_cache(records)
        return records

    def _job_urls_from_sitemap(self) -> list[str]:
        self.wait_for_site(_SITEMAP_URL)
        resp = requests.get(_SITEMAP_URL, headers=_HEADERS, timeout=self.timeout_scraper)
        resp.raise_for_status()
        urls = set(_JOB_URL_RE.findall(resp.text))
        return [u for u in urls if u.rstrip("/") != _JOBS_URL.rstrip("/")]

    def _job_urls_from_listing(self) -> list[str]:
        self.wait_for_site(_JOBS_URL)
        resp = requests.get(_JOBS_URL, headers=_HEADERS, timeout=self.timeout_scraper)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.content, "lxml")
        urls = []
        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            if "/empleo/ofertas/" not in href or href.rstrip("/") in (
                _JOBS_URL.rstrip("/"), _BASE_URL + "/empleo/ofertas",
            ):
                continue
            urls.append(href if href.startswith("http") else _BASE_URL + href)
        return urls

    def _detail(self, url: str) -> dict:
        """JobPosting JSON-LD from the detail page: location, remote signal, description, date.
        Reused from an earlier run's raw_data when the same url was kept before, else loaded once
        per run."""
        known = (self._known_job(url) or {}).get("detail")
        if known is not None:
            self._count_detail(reused=True)
            return known
        if url in self._detail_cache:
            return self._detail_cache[url]

        def load() -> dict:
            detail: dict = {}
            self.wait_for_site(url)
            resp = requests.get(url, headers=_HEADERS, timeout=self.timeout_scraper)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "lxml")
            for script in soup.find_all("script"):
                txt = script.string or script.get_text() or ""
                if '"JobPosting"' not in txt:
                    continue
                try:
                    data = json.loads(txt, strict=False)
                except (json.JSONDecodeError, TypeError):
                    continue
                if data.get("@type") != "JobPosting":
                    continue
                # The JSON-LD `title` and the page's <h1> are both a short generic label
                # (e.g. "Systems Cloud" for "Systems Cloud Engineer") — the <title> tag has
                # the real full title, suffixed with "- Paradigma".
                page_title = None
                if soup.title and soup.title.string:
                    page_title = re.sub(r"\s*-\s*Paradigma\s*$", "", soup.title.string, flags=re.I)
                    page_title = html.unescape(re.sub(r"\s+", " ", page_title).strip()) or None
                detail["title"] = page_title or data.get("title")
                addr = (data.get("jobLocation") or {}).get("address") or {}
                city = addr.get("addressLocality")
                region = addr.get("addressRegion")
                detail["location"] = ", ".join(p for p in (city, region) if p) or None
                # schema.org's own remote flag — not the generic "what we offer" perks text,
                # which is identical across every job on this site (see module docstring)
                detail["remote"] = data.get("jobLocationType") == "TELECOMMUTE"
                detail["description"] = data.get("description")
                detail["date_posted"] = data.get("datePosted")
                break
            return detail

        # A page that cannot be read is printed and listed as not fetched (run_search), not cached.
        detail = self.run_search(f"job page {url}", load)
        if detail is None:
            return {}
        self._detail_cache[url] = detail
        self._count_detail(reused=False)
        return detail

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""
        date_posted = None
        if raw.get("date_posted"):
            date_posted = raw["date_posted"][:10]  # ISO datetime -> date
        detail = {
            "title": title,
            "location": raw.get("location"),
            "remote": raw.get("remote", False),
            "description": raw.get("description"),
            "date_posted": raw.get("date_posted"),
        }
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name", "Paradigma Digital"),
            "company_domain": raw.get("company_domain"),
            "url": url,
            "location": raw.get("location") or "Spain",
            "remote": bool(raw.get("remote")),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "es",
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._clean_description(raw.get("description")) or self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": {**raw, "detail": detail},
        }
