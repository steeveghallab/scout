"""collective_work — Playwright browser plugin.

French freelance/CDI platform (Chakra UI / Next.js SPA).
After render: div.job-line cards; redirects to /jobs/fr for French listings.
Card structure:
  - company logo alt or p.chakra-text → company name
  - h2.chakra-heading → job title
  - <a href="/jobs/fr/[slug-4charID]"> → job URL
Card text after "Voir l'offre": pay (when given), contract, start (sometimes), place (when given),
work mode ("Sur site", "Hybride", "Télétravail", or several joined by ", "), then the skills.
"Télétravail" alone = remote; any "Hybride" = hybrid (tag "hybrid", "(hybrid)" after the place).
Listings are a mix of freelance missions and CDI; no keyword filter on page.
"""

import re
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "collective_work"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = True

_JOBS_URL = "https://www.collective.work/jobs/fr"
_BASE_URL = "https://www.collective.work"
_CARD_SEL = "div.job-line"
_MODE_RE = re.compile(r"(?:Sur site|Hybride|T[ée]l[ée]travail)(?:, (?:Sur site|Hybride|T[ée]l[ée]travail))*")
_PLACE_RE = re.compile(r"(?:\d{4,5}\s+)?([^,\d€]+,\s*[^,\d€]+)")


def _card_fields(card_text: str) -> tuple[str | None, str | None, str | None]:
    """(pay, place, work mode) from the card text; None when the card does not show it."""
    parts = card_text.split(" | ")
    if "Voir l'offre" in parts:
        parts = parts[parts.index("Voir l'offre") + 1:]
    if "Expertises" in parts:
        parts = parts[:parts.index("Expertises")]
    mode_at = next((i for i, p in enumerate(parts) if _MODE_RE.fullmatch(p)), None)
    if mode_at is None:
        return None, None, None
    place = _PLACE_RE.fullmatch(parts[mode_at - 1]) if mode_at else None
    # Pay comes before the contract: the first field, when it holds a number and is not the place.
    pay = parts[0] if mode_at >= 2 and parts[0] != (place and place.group(0)) and re.search(r"\d", parts[0]) else None
    return pay, place.group(1) if place else None, parts[mode_at]


class CollectiveWorkSource(BaseSource):
    # The job page's data: createdAt appears once (this job); publishedAt also appears for the
    # "similar jobs" further down the page.
    DATE_FROM_DETAIL = True
    DETAIL_DATE_FIELDS = ("createdAt",)

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen = set()

        try:
            html = fetch_rendered(_JOBS_URL, wait_for=_CARD_SEL, timeout=25000)
            soup = BeautifulSoup(html, "lxml")

            for card in soup.select(_CARD_SEL):
                # Job URL: first <a> with /jobs/fr/ in href
                link = card.find("a", href=lambda h: h and "/jobs/fr/" in h and len(h.split("/")) > 4)
                if not link:
                    continue
                href = link.get("href", "")
                url = href if href.startswith("http") else _BASE_URL + href
                if url in seen:
                    continue
                seen.add(url)

                # Title: h2.chakra-heading inside card
                title_el = card.find("h2", class_=lambda c: c and "chakra-heading" in c)
                title = title_el.get_text(strip=True) if title_el else ""

                # Company: p.chakra-text (first one = company name)
                company_el = card.find("p", class_=lambda c: c and "chakra-text" in c)
                company = company_el.get_text(strip=True) if company_el else ""
                # Fallback: company logo alt attribute
                if not company:
                    img = card.find("img")
                    if img:
                        company = img.get("alt", "")

                if not title and not company:
                    continue

                # Card text for location/remote detection
                card_text = card.get_text(" | ", strip=True)

                # External ID from slug last segment (4-char suffix)
                external_id = href.rstrip("/").split("/")[-1]

                records.append({
                    "_url": url,
                    "_title": title,
                    "_company": company,
                    "_external_id": external_id,
                    "_card_text": card_text,
                })

        except BrowserNotAvailableError:
            print(f"  WARN [{SOURCE_NAME}]: Playwright not installed — skipping")
            return []
        except Exception as e:
            print(f"  WARN [{SOURCE_NAME}]: render error — {e}")
            return []

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("_title", "")
        card_text = raw.get("_card_text", "")

        pay, place, mode = _card_fields(card_text)
        remote = mode is not None and "Hybride" not in mode and "Sur site" not in mode
        tags = ["hybrid"] if mode and "Hybride" in mode else []
        location = place or ("Remote" if remote else "France")
        if tags:
            location += " (hybrid)"
        # A commission in percent is not a pay amount.
        salary_min, salary_max, currency = (self._parse_salary_range(pay) if pay and "%" not in pay
                                            else (None, None, None))

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("_external_id", ""),
            "title": title,
            "company_name": raw.get("_company", ""),
            "company_domain": None,
            "url": raw.get("_url", ""),
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": currency,
            "posting_language": self._detect_language(title) or "fr",
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": self._fetch_description(raw.get("_url", "")),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
