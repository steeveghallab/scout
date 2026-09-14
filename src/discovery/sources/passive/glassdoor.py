"""glassdoor — NEEDS_BROWSER: Playwright scraper for Glassdoor job listings.

Verified 2026-09-14: li[data-jobid] cards render cleanly with headless Playwright,
no CAPTCHA or bot wall encountered. 30 cards per page.
remoteWorkType=1 filter for remote jobs.
"""

import re
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "glassdoor"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_BASE_URL = "https://www.glassdoor.com"
# remoteWorkType=1 = remote filter; &p=N for pagination
_SEARCH_URL = (
    "https://www.glassdoor.com/Job/product-manager-jobs-SRCH_KO0,15.htm"
    "?remoteWorkType=1&p={page}"
)
_WAIT_SEL = "li[data-jobid]"
_RESULTS_PER_PAGE = 30

_REMOTE_RE = re.compile(r"remote|teletrabajo|t[ée]l[ée]travail|distancia", re.I)
_JL_RE = re.compile(r"[?&]jl=(\d+)")


class GlassdoorSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen_ids = set()

        try:
            for page_num in range(1, self.max_pages + 1):
                url = _SEARCH_URL.format(page=page_num)
                html = fetch_rendered(url, wait_for=_WAIT_SEL, timeout=25000)
                soup = BeautifulSoup(html, "lxml")

                cards = soup.find_all("li", attrs={"data-jobid": True})
                if not cards:
                    break

                page_count = 0
                for card in cards:
                    rec = _parse_card(card)
                    jl_id = rec.get("job_id", "")
                    if not jl_id or jl_id in seen_ids:
                        continue
                    seen_ids.add(jl_id)
                    records.append(rec)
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
        title = raw.get("title", "")
        location = raw.get("location", "")
        remote = raw.get("remote", False) or bool(_REMOTE_RE.search(location)) or bool(_REMOTE_RE.search(title))

        salary_min, salary_max, salary_currency = self._parse_salary_range(
            raw.get("_salary_text", "") or ""
        )

        url = raw.get("url", "")
        lang = _detect_lang(title, raw.get("_desc_snippet", ""))

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("job_id", ""),
            "title": title,
            "company_name": raw.get("company", "") or "",
            "company_domain": None,
            "url": url,
            "location": location or "Remote",
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": lang,
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }


def _parse_card(card) -> dict:
    # Title + URL
    title_el = card.find("a", attrs={"data-test": "job-title"})
    title = title_el.get_text(strip=True) if title_el else ""
    href = title_el.get("href", "") if title_el else ""
    url = href if href.startswith("http") else (_BASE_URL + href)

    # Unique job listing ID from jl= URL parameter (more reliable than data-jobid)
    jl_m = _JL_RE.search(href)
    job_id = jl_m.group(1) if jl_m else card.get("data-jobid", "")

    # Company — span with class containing "compactEmployerName"
    company = ""
    company_el = card.find("span", class_=lambda c: c and "compactEmployerName" in c)
    if company_el:
        company = company_el.get_text(strip=True)

    # Location
    loc_el = card.find(attrs={"data-test": "emp-location"})
    location = loc_el.get_text(strip=True) if loc_el else ""

    # Salary
    salary_el = card.find(attrs={"data-test": "detailSalary"})
    salary_text = salary_el.get_text(strip=True) if salary_el else ""

    # Description snippet
    desc_el = card.find(attrs={"data-test": "descSnippet"})
    desc_snippet = desc_el.get_text(strip=True) if desc_el else ""

    return {
        "job_id": job_id,
        "title": title,
        "company": company,
        "location": location,
        "remote": bool(_REMOTE_RE.search(location)) or bool(_REMOTE_RE.search(title)),
        "_salary_text": salary_text,
        "_desc_snippet": desc_snippet,
        "url": url,
    }


def _detect_lang(title: str, snippet: str) -> str:
    text = (title + " " + snippet).lower()
    fr_markers = ["emploi", "poste", "offre", "entreprise", "expérience", "responsable"]
    es_markers = ["empleo", "puesto", "empresa", "experiencia", "gestor", "responsable"]
    fr = sum(1 for w in fr_markers if w in text)
    es = sum(1 for w in es_markers if w in text)
    if fr > es and fr > 0:
        return "fr"
    if es > fr and es > 0:
        return "es"
    return "en"
