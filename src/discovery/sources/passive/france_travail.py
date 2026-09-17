"""France Travail — France's largest job board.

Public website scraper — no credentials required.
Replaced OAuth2 with public website scraper — 2026-09-14.

The search page (candidat.francetravail.fr/offres/recherche) is server-rendered HTML.
Pagination is JS-gated: only the first 20 results per keyword query are accessible
without a browser. We run multiple keywords from the profile to maximise coverage.
Full job descriptions are fetched from individual detail pages (one request per job).
"""

import re
import time
import requests
from datetime import date, timedelta

from bs4 import BeautifulSoup

from discovery.base import BaseSource

SOURCE_NAME = "france_travail"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_SEARCH_URL = "https://candidat.francetravail.fr/offres/recherche"
_DETAIL_BASE = "https://candidat.francetravail.fr/offres/recherche/detail"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "fr-FR,fr;q=0.9",
}


def _parse_relative_date(date_text: str) -> str | None:
    """Convert 'Publié il y a N jours' → ISO date string."""
    m = re.search(r"il y a\s+(\d+)\s+jour", (date_text or "").lower())
    if m:
        return (date.today() - timedelta(days=int(m.group(1)))).isoformat()
    if "aujourd" in (date_text or "").lower():
        return date.today().isoformat()
    return None


class FranceTravailSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = (profile.get("keywords") or [])[:5]
        records: list[dict] = []
        seen_ids: set[str] = set()

        for keyword in keywords:
            try:
                resp = requests.get(
                    _SEARCH_URL,
                    params={"motsCles": keyword},
                    headers=_HEADERS,
                    timeout=self.timeout_scraper,
                )
                resp.raise_for_status()
            except requests.RequestException as exc:
                print(f"  WARN [france_travail/{keyword}]: {exc}")
                continue

            soup = BeautifulSoup(resp.text, "lxml")
            cards = soup.select("li.result")
            if not cards:
                h1 = (soup.select_one("h1") or "")
                h1_text = h1.get_text(strip=True).lower() if h1 else ""
                if "aucune offre" in h1_text:
                    continue  # genuinely no results for this keyword — not a bug
                print(f"  WARN [france_travail/{keyword}]: no li.result cards found — page structure may have changed")
                continue

            for card in cards:
                job_id = card.get("data-id-offre", "")
                if not job_id or job_id in seen_ids:
                    continue
                seen_ids.add(job_id)

                title_el = card.select_one("h2 .media-heading-title")
                subtext = card.select_one("p.subtext")
                date_el = card.select_one("p.date")
                contract_el = card.select_one("p.contrat")

                # Extract company (text node) and location (span) from subtext
                company = ""
                location = ""
                if subtext:
                    loc_span = subtext.select_one("span")
                    location = loc_span.get_text(strip=True) if loc_span else ""
                    # Company is direct text in <p>, before the separator
                    for child in subtext.children:
                        child_str = getattr(child, "string", None) or ""
                        text = child_str.strip().strip("-").strip()
                        if text:
                            company = text
                            break

                job_url = f"{_DETAIL_BASE}/{job_id}"
                description = self._fetch_description(job_url)

                records.append({
                    "id": job_id,
                    "url": job_url,
                    "title": title_el.get_text(strip=True) if title_el else "",
                    "company": company,
                    "location": location,
                    "description": description,
                    "date_text": date_el.get_text(strip=True) if date_el else "",
                    "contract_type": contract_el.get_text(strip=True) if contract_el else "",
                })

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        description = raw.get("description") or ""
        location_str = raw.get("location", "")
        contract_type = raw.get("contract_type", "")

        is_remote = (
            "télétravail" in description.lower()
            or "teletravail" in description.lower()
            or "remote" in description.lower()
            or "full remote" in description.lower()
        )

        date_posted = _parse_relative_date(raw.get("date_text", ""))

        tags = [contract_type] if contract_type else []

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": title,
            "company_name": raw.get("company", ""),
            "company_domain": None,
            "url": raw.get("url", ""),
            "location": location_str,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,  # not exposed on the listing page
            "posting_language": "fr",  # France Travail is always French
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": self._clean_description(description),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
