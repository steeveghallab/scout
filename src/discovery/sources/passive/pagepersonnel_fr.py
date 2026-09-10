"""PagePersonnel France — Playwright browser plugin.

Executive recruitment board (Michael Page / PagePersonnel) with 50+ Chef de Produit postings.
URL format: /jobs/{profession}/france?page={N}
Job cards: class="job-tile"; link via class="view-job" > a[href]
Pagination: ?page=N (0-indexed or 1-indexed — probe showed /jobs/...?page=1 for next page)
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
_SALARY_RE = re.compile(r"([\d\s]+)\s*\xe0?\s*[-–]\s*([\d\s]+)\s*\xe0?\s*(?:par\s+an)?", re.I)
_REMOTE_RE = re.compile(r"t[eé]l[eé]travail", re.I)


def _parse_salary(text: str):
    text = text.replace(" ", " ").replace("\xa0", " ")
    m = _SALARY_RE.search(text)
    if not m:
        return None, None
    try:
        lo = int(m.group(1).replace(" ", ""))
        hi = int(m.group(2).replace(" ", ""))
        return lo, hi
    except ValueError:
        return None, None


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
    salary_min, salary_max = _parse_salary(salary_text) if salary_text else (None, None)

    contract_el = tile.find(class_="job-contract-type")
    contract = contract_el.get_text(strip=True) if contract_el else ""

    full_text = tile.get_text(" ", strip=True)
    remote = bool(_REMOTE_RE.search(full_text))

    return {
        "_external_id": external_id,
        "_url": url,
        "_title": title,
        "_location": location,
        "_contract": contract,
        "_salary_min": salary_min,
        "_salary_max": salary_max,
        "_remote": remote,
    }


class PagepersonnelFrSource(BaseSource):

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

                for profession in _PROFESSIONS:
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

                        if page_new == 0:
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
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("_external_id"),
            "title": raw.get("_title", ""),
            "company_name": "",
            "company_domain": None,
            "url": raw.get("_url", ""),
            "location": raw.get("_location", ""),
            "remote": raw.get("_remote", False),
            "salary_min": raw.get("_salary_min"),
            "salary_max": raw.get("_salary_max"),
            "salary_currency": "EUR",
            "posting_language": "fr",
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [raw.get("_contract")] if raw.get("_contract") else [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
