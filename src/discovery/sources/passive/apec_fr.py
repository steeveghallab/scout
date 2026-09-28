"""apec_fr — Playwright browser plugin.

APEC (Association Pour l'Emploi des Cadres) — French senior/exec job board.
After render: <a href="/candidat/.../detail-offre/[ID]W..."> with text fragments:
  [company, title, description, salary?, contract_type, location, date]
Jobs are in-person French roles (Paris etc.) — remote=True only when explicitly stated.
"""

import re
from datetime import date, datetime

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "apec_fr"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_BASE_URL = "https://www.apec.fr"
_SEARCH_URL = (
    "https://www.apec.fr/candidat/recherche-emploi.html/emploi"
    "?motsCles={keyword}&typeContrat=102888&page={page}"
)
_WAIT_SEL = "a[href*='/detail-offre/']"

# APEC is a French exec CDI board — profile keywords like "Product Operations" hit industrial jobs.
# These terms are universally understood by French tech companies and match APEC's index.
_APEC_KEYWORDS = ["Scrum Master", "Agile Coach", "Product Manager", "Release Train Engineer"]
_CONTRACT_TYPES = {"CDI", "CDD", "Alternance", "Intérim", "Freelance", "Stage", "VIE"}
_SALARY_RE = re.compile(r"(\d[\d\s]*)\s*[–\-]\s*(\d[\d\s]*)\s*k[€e]", re.I)
_DATE_RE = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
_REMOTE_RE = re.compile(r"\bT[ée]l[ée]travail|t?[ée]l[ée]work|remote|full.?remote\b", re.I)
_ID_RE = re.compile(r"/detail-offre/(\d+W)")


class ApecFrSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen_ids = set()

        try:
            for keyword in _APEC_KEYWORDS[:2]:  # 2 keywords × 2 pages = 4 Playwright calls (~100s)
                for page in range(min(self.max_pages, 2)):
                    url = _SEARCH_URL.format(
                        keyword=keyword.replace(" ", "+"), page=page
                    )
                    html = fetch_rendered(
                        url, wait_for=_WAIT_SEL, timeout=25000, wait_until="domcontentloaded"
                    )
                    soup = BeautifulSoup(html, "lxml")

                    links = soup.find_all("a", href=lambda h: h and "/detail-offre/" in h)
                    if not links:
                        break

                    page_count = 0
                    for a in links:
                        href = a.get("href", "")
                        id_m = _ID_RE.search(href)
                        if not id_m:
                            continue
                        offer_id = id_m.group(1)
                        if offer_id in seen_ids:
                            continue
                        seen_ids.add(offer_id)

                        texts = [t.strip() for t in a.stripped_strings if t.strip()]
                        records.append({
                            "_href": href,
                            "_offer_id": offer_id,
                            "_texts": texts,
                        })
                        page_count += 1

                    if page_count == 0:
                        break

        except BrowserNotAvailableError:
            print(f"  WARN [{SOURCE_NAME}]: Playwright not installed — skipping")
            return []
        except Exception as e:
            print(f"  WARN [{SOURCE_NAME}]: render error — {e}")
            return []

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        texts = raw.get("_texts", [])
        href = raw.get("_href", "")
        offer_id = raw.get("_offer_id", "")

        company = texts[0] if len(texts) > 0 else ""
        title = texts[1] if len(texts) > 1 else ""

        # Parse optional fields from remaining texts (salary, contract, location, date)
        salary_min = salary_max = salary_currency = None
        contract_type = location = date_posted = None
        remote = False
        # texts[2] is a free-text description snippet per the observed card layout
        description_snippet = texts[2] if len(texts) > 2 else ""

        for t in texts[2:]:
            # Salary: "50 - 60 k€ brut annuel"
            sal_m = _SALARY_RE.search(t)
            if sal_m and salary_min is None:
                try:
                    salary_min = int(sal_m.group(1).replace(" ", "")) * 1000
                    salary_max = int(sal_m.group(2).replace(" ", "")) * 1000
                    salary_currency = "EUR"
                except ValueError:
                    pass
                continue

            # Date: "14/08/2026"
            date_m = _DATE_RE.search(t)
            if date_m and date_posted is None:
                try:
                    date_posted = datetime(
                        int(date_m.group(3)), int(date_m.group(2)), int(date_m.group(1))
                    ).date().isoformat()
                except ValueError:
                    pass
                continue

            # Contract type
            if t in _CONTRACT_TYPES and contract_type is None:
                contract_type = t
                continue

        # Location: second-to-last text before date usually, matching "City - NN" pattern
        loc_re = re.compile(r".+\s*[-–]\s*\d{2,3}")
        for t in texts[2:]:
            if loc_re.match(t) and "/" not in t:
                location = t.strip()
                if _REMOTE_RE.search(t):
                    remote = True

        if not location:
            location = "France"

        # Remote: check title and description snippet too
        full_text = " ".join(texts)
        if _REMOTE_RE.search(full_text):
            remote = True

        url = _BASE_URL + href if href.startswith("/") else href
        # Clean URL — keep only the offer ID part, drop query noise
        clean_url = f"{_BASE_URL}/candidat/recherche-emploi.html/emploi/detail-offre/{offer_id}"

        return {
            "source": SOURCE_NAME,
            "external_id": offer_id,
            "title": title,
            "company_name": company,
            "company_domain": None,
            "url": clean_url,
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "fr",
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": [contract_type] if contract_type else [],
            "description": self._clean_description(description_snippet) or self._fetch_description(clean_url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
