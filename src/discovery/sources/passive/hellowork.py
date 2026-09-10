"""HelloWork — Playwright browser plugin.

French job board with 650+ Product Manager postings.
URL format: /fr-fr/emploi/metier_{profession}.html?page={N}
Job cards: data-cy="serpCard" with text fragments (title, company, location, contract, remote).
Cookie consent: custom button[class*=accept] — dismissed once and reused across pages.
"""

import re
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import BrowserNotAvailableError

SOURCE_NAME = "hellowork"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 20
NEEDS_BROWSER = True

_BASE_URL = "https://www.hellowork.com"
_METIERS = [
    "metier_product-manager",
    "metier_chef-de-produit",
    "metier_scrum-master",
    "metier_agile",
]

_SKIP_TEXTS = frozenset({
    "voir l'offre",
    "voir loffre",
    "super recruteur",
    "soyez l'un des premiers à postuler",
    "soyez l'un des premiers à postuler",
})
_SKIP_PREFIX = re.compile(r"^\+\s*\d+$")  # "+ 1", "+ 2" (multi-location badge)
_CONTRACT_TYPES = {"CDI", "CDD", "Alternance", "Stage", "Freelance", "Intérim", "VIE"}
_ID_RE = re.compile(r"/emplois/(\d+)\.html")
_REMOTE_RE = re.compile(r"t[eé]l[eé]travail", re.I)
_LOC_RE = re.compile(r".+\s*[-–]\s*\d{2,3}$")
_SALARY_RE = re.compile(r"[\d\s]+[€$]", re.U)


def _parse_card(card) -> dict | None:
    link = card.find("a", href=True)
    if not link:
        return None
    href = link["href"]
    id_m = _ID_RE.search(href)
    external_id = id_m.group(1) if id_m else href
    url = _BASE_URL + href if href.startswith("/") else href

    texts = [t.strip() for t in card.stripped_strings if t.strip()]
    # Filter known skip texts and multi-location badges
    filtered = []
    for t in texts:
        t_lower = t.lower()
        if t_lower in _SKIP_TEXTS:
            continue
        if _SKIP_PREFIX.match(t):
            continue
        if t_lower.startswith("il y a "):
            continue
        filtered.append(t)

    if not filtered:
        return None

    # Title may be prefixed with "CDI - " or "CDD - " by some promotions
    title = filtered[0]
    for prefix in ("CDI - ", "CDD - ", "Alternance - ", "Stage - "):
        if title.startswith(prefix):
            title = title[len(prefix):]
            break

    company = filtered[1] if len(filtered) > 1 else ""

    location = ""
    contract = ""
    remote = False
    salary_text = ""

    for t in filtered[2:]:
        t_lower = t.lower()
        if _REMOTE_RE.search(t_lower):
            # "complet" or "partiel" = keep; "occasionnel" = not really remote
            if "complet" in t_lower or "partiel" in t_lower:
                remote = True
        elif t in _CONTRACT_TYPES or t.lower() in {c.lower() for c in _CONTRACT_TYPES}:
            contract = t
        elif _LOC_RE.match(t):
            location = t
        elif _SALARY_RE.search(t):
            salary_text = t  # stored in raw_data, not normalized (complex format)

    return {
        "_external_id": external_id,
        "_url": url,
        "_title": title,
        "_company": company,
        "_location": location,
        "_contract": contract,
        "_remote": remote,
        "_salary_text": salary_text,
    }


class HelloworkSource(BaseSource):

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
                consent_dismissed = False

                for metier in _METIERS:
                    for page_num in range(1, self.max_pages + 1):
                        if page_num == 1:
                            url = f"{_BASE_URL}/fr-fr/emploi/{metier}.html"
                        else:
                            url = f"{_BASE_URL}/fr-fr/emploi/{metier}.html?page={page_num}"

                        try:
                            page.goto(url, wait_until="domcontentloaded", timeout=25000)
                            page.wait_for_timeout(2000)
                        except Exception as e:
                            print(f"  WARN [{SOURCE_NAME}]: goto error on {metier} p{page_num} — {e}")
                            break

                        if not consent_dismissed:
                            try:
                                btn = page.locator("button[class*=accept]").first
                                btn.click(force=True, timeout=3000)
                                page.wait_for_timeout(3000)
                                consent_dismissed = True
                            except Exception:
                                consent_dismissed = True  # already dismissed or not present

                        try:
                            page.wait_for_selector("[data-cy=serpCard]", timeout=8000)
                        except PWTimeout:
                            break  # no cards on this page → stop paginating this metier

                        soup = BeautifulSoup(page.content(), "lxml")
                        cards = soup.find_all(attrs={"data-cy": "serpCard"})
                        if not cards:
                            break

                        page_new = 0
                        for card in cards:
                            parsed = _parse_card(card)
                            if not parsed:
                                continue
                            eid = parsed["_external_id"]
                            if eid in seen_ids:
                                continue
                            seen_ids.add(eid)
                            records.append(parsed)
                            page_new += 1

                        if page_new == 0:
                            break  # all cards on this page were duplicates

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
            "company_name": raw.get("_company", ""),
            "company_domain": None,
            "url": raw.get("_url", ""),
            "location": raw.get("_location", ""),
            "remote": raw.get("_remote", False),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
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
