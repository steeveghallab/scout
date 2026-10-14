"""PagePersonnel France — Playwright browser plugin.

Executive recruitment board (Michael Page / PagePersonnel) with 50+ Chef de Produit postings.
URL format: /jobs/{profession}/france?page={N}
Job cards: class="job-tile"; link via class="view-job" > a[href]
Pagination: ?page=N (0-indexed or 1-indexed — probe showed /jobs/...?page=1 for next page)

Confirmed alive and already fetching real data 2026-09-11 (a prior session's URL fix was
applied in code). Two real bugs fixed in that pass: the salary regex was matching "à" (\\xe0) instead
of "€" — likely a mis-typed/mis-encoded character from whenever this was first written — so
salary was never actually parsed despite being right there in the card text; now uses the
shared BaseSource._parse_salary_range() instead of a broken bespoke regex. Also added
`description` from the card's own job-summary + bullet-points text, which was sitting unused
in every tile already (no extra request needed).

`company_name` stays empty by design, not a bug — Michael Page is a recruitment agency and
genuinely does not disclose the hiring company on the listing page for most postings.
"""

import re
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import BrowserNotAvailableError

SOURCE_NAME = "pagepersonnel_fr"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_BASE_URL = "https://www.michaelpage.fr"
_PROFESSIONS = [
    "chef-de-produit",
    "scrum-master",
    "product-manager",
]

_REF_RE = re.compile(r"/ref/(jn-[\w-]+)", re.I)
_REMOTE_RE = re.compile(r"t[eé]l[eé]travail", re.I)


def _parse_tile(tile) -> dict | None:
    # The tile div carries href in its `about` attribute, but also has a.view-job
    a = tile.find("a", class_="view-job")
    href = a.get("href") if a else tile.get("about", "")
    if not href:
        return None
    ref_m = _REF_RE.search(href)
    external_id = ref_m.group(1) if ref_m else href.split("/")[-1]
    url = _BASE_URL + href if href.startswith("/") else href

    title_el = tile.find(class_="job-title")
    title_link = title_el.find("a") if title_el else None
    title = title_link.get_text(strip=True) if title_link else (title_el.get_text(strip=True) if title_el else "")

    location_el = tile.find(class_="job-location")
    location = location_el.get_text(strip=True) if location_el else ""

    salary_el = tile.find(class_="job-salary")
    salary_text = salary_el.get_text(strip=True) if salary_el else ""

    contract_el = tile.find(class_="job-contract-type")
    contract = contract_el.get_text(strip=True) if contract_el else ""

    summary_el = tile.find(class_="job_advert__job-summary-text")
    bullets_el = tile.find(class_="job_advert__job-desc-bullet-points")
    description_parts = [
        summary_el.get_text(" ", strip=True) if summary_el else "",
        bullets_el.get_text(" | ", strip=True) if bullets_el else "",
    ]
    description = "\n\n".join(p for p in description_parts if p)

    full_text = tile.get_text(" ", strip=True)
    remote = bool(_REMOTE_RE.search(full_text))

    return {
        "_external_id": external_id,
        "_url": url,
        "_title": title,
        "_location": location,
        "_contract": contract,
        "_salary_text": salary_text,
        "_remote": remote,
        "_description": description,
    }


class PagepersonnelFrSource(BaseSource):
    DATE_FROM_DETAIL = True   # tiles show no date; the job page has "datePosted" (plain request works)

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
        except ImportError:
            print(f"  SKIP [{SOURCE_NAME}]: Playwright not installed")
            return []

        records = []
        seen_ids: set[str] = set()

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/126.0.0.0 Safari/537.36"
                    ),
                    viewport={"width": 1280, "height": 800},
                )
                page = context.new_page()

                enough = False
                for profession in _PROFESSIONS:
                    if enough:
                        break
                    for page_num in range(self.max_pages):
                        if page_num == 0:
                            url = f"{_BASE_URL}/jobs/{profession}/france"
                        else:
                            url = f"{_BASE_URL}/jobs/{profession}/france?page={page_num}"

                        try:
                            page.goto(url, wait_until="networkidle", timeout=25000)
                            page.wait_for_timeout(2000)
                        except Exception as e:
                            print(f"  WARN [{SOURCE_NAME}]: goto error {profession} p{page_num} — {e}")
                            break

                        html = page.content()
                        soup = BeautifulSoup(html, "lxml")
                        tiles = soup.find_all(class_="job-tile")
                        if not tiles:
                            break

                        page_new = 0
                        for tile in tiles:
                            parsed = _parse_tile(tile)
                            if not parsed:
                                continue
                            eid = parsed["_external_id"]
                            if eid in seen_ids:
                                continue
                            seen_ids.add(eid)
                            records.append(parsed)
                            page_new += 1

                        enough = self.enough_jobs(records)
                        if page_new == 0 or enough:
                            break

                browser.close()

        except BrowserNotAvailableError:
            print(f"  WARN [{SOURCE_NAME}]: Playwright not available")
            return []
        except Exception as e:
            print(f"  WARN [{SOURCE_NAME}]: unexpected error — {e}")
            return []

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        salary_min, salary_max, salary_currency = self._parse_salary_range(raw.get("_salary_text", ""))
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("_external_id"),
            "title": raw.get("_title", ""),
            "company_name": "",
            "company_domain": None,
            "url": raw.get("_url", ""),
            "location": raw.get("_location", ""),
            "remote": raw.get("_remote", False),
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency or ("EUR" if (salary_min or salary_max) else None),
            "posting_language": "fr",
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [raw.get("_contract")] if raw.get("_contract") else [],
            # The job page gives the date (read by the base loader) and the full text; the tile's
            # summary is kept when the page can't be read.
            "description": (self._fetch_description(raw.get("_url", ""), "div.j-detail")
                            or self._clean_description(raw.get("_description", ""))),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
