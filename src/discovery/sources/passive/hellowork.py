"""HelloWork — major French job board.

One search per profile keyword, sent as the site's search box sends it:
/fr-fr/emploi/recherche.html?k=<keyword>&p=<n>, ~20 results per page; a page past
the last one has no job (checked 2026-10-17). Server-rendered, no Playwright needed.

Each job card's <a data-cy="offerTitle"> has a rich aria-label that packs
title, location, company, contract type, salary, work time and remote status
into one comma-separated French sentence, e.g.:
  "Voir offre de Iot Product Manager H/F à Paris - 75, chez Prospectis RH,
   super recruteur, pour un CDI, avec un salaire de 50 000 - 75 000 € / an,
   en temps plein, Télétravail partiel"
Parsed by splitting on ", " and matching each part's French keyword prefix —
more robust than a single monolithic regex since salary/remote parts are
often simply absent for a given posting.
"""

import re
import time
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource

SOURCE_NAME = "hellowork"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_SEARCH_URL = "https://www.hellowork.com/fr-fr/emploi/recherche.html"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9",
}
_ID_RE = re.compile(r"/emplois/(\d+)\.html")
_SALARY_RE = re.compile(r"([\d\s  ]+)\s*-\s*([\d\s  ]+)\s*€")


class HelloWorkSource(BaseSource):
    DATE_FROM_DETAIL = True   # publication date only on the job page (JSON-LD datePosted)
    # The visible "Détail du poste" is cut ("Voir plus") and the page around it is cluttered;
    # the JSON-LD JobPosting holds the full ad.
    DESCRIPTION_FROM_JSONLD = True

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = profile.get("keywords") or []
        if not keywords:
            print(f"  WARN [{SOURCE_NAME}]: profile has no keywords — nothing searched")
            return []

        scraper_delay = self.config.get("waits", {}).get("pause_between_requests_seconds", 2)
        records, seen = [], set()
        enough = asked = False

        def get_page(keyword: str, page: int):
            """One list page; a timeout or a lost connection is retried once, then stops the search."""
            for attempt in (1, 2):
                try:
                    return requests.get(_SEARCH_URL, params={"k": keyword, "p": page}, headers=_HEADERS,
                                        timeout=self.timeout_scraper)
                except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
                    if attempt == 2:
                        raise
                    print(f"  WARN [hellowork]: '{keyword}' page {page} failed ({type(exc).__name__}) — "
                          f"retrying once in {scraper_delay * 2}s")
                    time.sleep(scraper_delay * 2)

        def search(keyword: str, new: list[dict]) -> list[dict]:
            """One search: its new jobs, added to `new` page by page, every page until the site sends an
            empty one, up to the page limit. An error answer (403, 404, 429, 5xx) stops it."""
            nonlocal enough, asked
            for page in range(1, self.max_pages + 1):
                if asked:
                    time.sleep(scraper_delay)
                asked = True
                resp = get_page(keyword, page)
                resp.raise_for_status()

                soup = BeautifulSoup(resp.text, "lxml")
                anchors = [a for a in soup.find_all("a", href=True) if "/emplois/" in a["href"]]
                if not anchors:   # past the last page: the site sends a page with no job
                    return new

                for a in anchors:
                    m = _ID_RE.search(a["href"])
                    if not m or m.group(1) in seen:   # already found on this search or by an earlier keyword
                        continue
                    seen.add(m.group(1))
                    new.append({
                        "external_id": m.group(1),
                        "url": "https://www.hellowork.com" + a["href"],
                        "aria_label": a.get("aria-label", ""),
                        "title_attr": a.get("title", ""),
                    })

                enough = self.enough_jobs(records + new)
                if enough:
                    return new
            if not self.page_limit_reached:   # the page limit came before the site's last page
                self.mark_page_limit_reached()
            return new

        for keyword in keywords:
            read: list[dict] = []
            found = self.run_search(f"'{keyword}'", lambda: search(keyword, read), jobs_of=lambda f: f, read=read)
            if found is None:   # stopped at its time limit: printed, listed as not fetched, its jobs dropped
                continue
            records += found
            if enough:
                break

        self._save_cache(records)   # not saved when a search was not fetched
        return records

    def normalize(self, raw: dict) -> dict:
        aria = raw.get("aria_label", "")
        # "Voir offre de <title> à <location>, chez <company>[, super recruteur],
        #  pour un <contract>[, avec un salaire de X - Y € / an][, en <worktime>][, <remote>]"
        body = re.sub(r"^Voir offre de\s*", "", aria)
        parts = [p.strip() for p in body.split(", ") if p.strip()]

        title = parts[0] if parts else ""
        location = ""
        if " à " in title:
            title, location = title.rsplit(" à ", 1)
        elif " – " in title:
            title, location = title.rsplit(" – ", 1)

        company = ""
        contract = ""
        salary_min = salary_max = salary_currency = None
        remote = False
        tags = []

        for p in parts[1:]:
            pl = p.lower()
            if pl.startswith("chez "):
                company = p[5:]
            elif pl == "super recruteur":
                continue
            elif pl.startswith("pour un "):
                contract = p[8:]
                tags.append(contract)
            elif pl.startswith("avec un salaire de"):
                sal_m = _SALARY_RE.search(p)
                if sal_m:
                    salary_min, salary_max, salary_currency = self._parse_salary_range(p)
            elif pl.startswith("en temps"):
                tags.append(p[3:])
            elif "télétravail" in pl:
                remote = True
                tags.append(p)

        if not title:
            title = raw.get("title_attr", "")
        if not location:
            location = "France"

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title.strip(),
            "company_name": company.strip(),
            "company_domain": None,
            "url": raw.get("url") or "",
            "location": location.strip(),
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "fr",
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": self._fetch_description(raw.get("url", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
