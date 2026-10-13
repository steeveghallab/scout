"""HelloWork — major French job board.

Confirmed alive 2026-09-11 (previous plugin used a wrong URL and returned 0 job
links). Correct URL: /fr-fr/emploi/metier_<slug>.html — server-rendered, no
Playwright needed. Pagination via ?p=N, ~20 results per page.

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

_SEARCH_URL = "https://www.hellowork.com/fr-fr/emploi/metier_product-manager.html"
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

        scraper_delay = self.config.get("waits", {}).get("pause_between_requests_seconds", 2)
        records = []
        seen_ids: set[str] = set()

        complete = True

        for page in range(1, self.max_pages + 1):
            resp = None
            for attempt in (1, 2):
                try:
                    resp = requests.get(
                        _SEARCH_URL,
                        params={"p": page},
                        headers=_HEADERS,
                        timeout=self.timeout_scraper,
                    )
                    break
                except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
                    if attempt == 1:
                        print(f"  WARN [hellowork]: page {page} failed ({type(exc).__name__}) — "
                              f"retrying once in {scraper_delay * 2}s")
                        time.sleep(scraper_delay * 2)
                    else:
                        print(f"  WARN [hellowork]: page {page} failed again ({exc}) — keeping the "
                              f"{len(records)} jobs from pages 1-{page - 1}, not cached")
            if resp is None:
                complete = False
                break

            if resp.status_code in (403, 404):
                break
            resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "lxml")
            anchors = [a for a in soup.find_all("a", href=True) if "/emplois/" in a["href"]]
            if not anchors:
                break

            new_this_page = 0
            for a in anchors:
                m = _ID_RE.search(a["href"])
                if not m:
                    continue
                external_id = m.group(1)
                if external_id in seen_ids:
                    continue
                seen_ids.add(external_id)
                new_this_page += 1

                records.append({
                    "external_id": external_id,
                    "url": "https://www.hellowork.com" + a["href"],
                    "aria_label": a.get("aria-label", ""),
                    "title_attr": a.get("title", ""),
                })

            if new_this_page == 0 or self.enough_jobs(records):
                break
            if page < self.max_pages:
                time.sleep(scraper_delay)

        if complete:
            self._save_cache(records)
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
