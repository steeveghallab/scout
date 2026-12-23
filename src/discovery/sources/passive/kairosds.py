"""Kairós DS — Single-company job board for Kairós DS (Spanish tech consultancy).

Server-rendered. Jobs in <section id="jobs-*">. Each card: div.kt-widget4__info with the title link,
then each field after its icon (category la-tag, place la-map-marker, date la-clock-o); a field may be
missing. The place is "Remoto", "Madrid (Híbrido)" or "Madrid".
Job URLs: /<slug>-<base64id>/. Remote / hybrid: `work_mode()` on the place and the job page, the place
"Remoto" being the site's remote flag. A hybrid or on-site job listed "Remoto" is where its ad says ("Residencia en
Mallorca con disponibilidad para modelo híbrido"); the job page's JobPosting gives the company's Madrid
address for every job. Date: the job page's JobPosting datePosted, else the card's "hace N días".
posting_language = "es".
The card (div.kt-widget4__item) is kept whole in raw_data["card"], the job page's JobPosting in raw_data["job_page"].
The list page is the plugin's one search (run_search): a list stopped at its time limit or not read ends
kairosds in error with its reason, nothing cached, fetch not complete. An answer with no job card says why
(empty_answer): the site's check page ("Just a moment...", sent with a 403), the site's own "No se han
encontrado ofertas" (a hidden block every list page holds, shown when no job is listed), else a page with no job
list; the check page and a page with no job list end the search not fetched.
"""

import re
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import NO_JOB_LIST, REFUSAL_PAGE, BaseSource
from discovery.dates import date_value, relative_date
from discovery.work_mode import work_mode

SOURCE_NAME = "kairosds"
SOURCE_TIER = "experimental"
NEEDS_BROWSER = False

_BASE_URL = "https://jobs.kairosds.com"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}
# Pattern: /[slug]-[base64id]/ — exclude talent-community paths
_JOB_HREF_RE = re.compile(r"^/[a-z0-9][a-z0-9-]+-[A-Za-z0-9_-]{6,}/$")
_EXCLUDE_PATHS = {"/talent-community/join/", "/talent-community/login/"}
_CHECK_PAGE = ("<title>Just a moment...</title>",)
_NO_RESULTS = ("No se han encontrado ofertas",)
_JOB_LIST = ("kt-widget4__info",)
_FIELD_ICONS = {"category": "la-tag", "location": "la-map-marker", "date_raw": "la-clock-o"}
_SITE_MODE_RE = re.compile(r"\s*\((?:h[ií]brido|remoto|presencial)\)", re.I)
# The town(s) an ad names after "Residencia en" or "oficina(s) de/en": "Pozuelo de Alarcón", "Madrid o Barcelona".
_TOWN = r"[A-ZÁÉÍÓÚÑ][\wáéíóúñü-]*(?:\s+(?:de|del|la|las|los|[A-ZÁÉÍÓÚÑ][\wáéíóúñü-]*))*"
_AD_PLACE_RE = re.compile(rf"(?:[Rr]esidencia en|oficinas? (?:de|en))\s+({_TOWN}(?:\s*(?:,|\by\b|\bo\b)\s*{_TOWN})*)")
_TOWN_SEP_RE = re.compile(r"\s*(?:,|\by\b|\bo\b)\s*")
_TRAILING_LINK_RE = re.compile(r"(?:\s+(?:de|del|la|las|los))+$")


class KairosDsSource(BaseSource):
    KEEPS_JOB_PAGE = True

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = self.run_search("job list", self._read_list)
        if records is None:   # its one search not fetched: no job at all
            raise RuntimeError(self.searches_not_fetched[-1]["reason"])

        self._save_cache(records)
        self.mark_fetch_complete()
        return records

    def _read_list(self) -> list[dict]:
        """kairosds' one search: every job card of the site's single list page."""
        with self.site_request(_BASE_URL):
            resp = requests.get(_BASE_URL, headers=_HEADERS, timeout=self.timeout_scraper)
        if resp.status_code >= 400:
            kind = self.empty_answer("job list", resp.text, refusal=_CHECK_PAGE)
            raise RuntimeError(f"HTTP {resp.status_code}" + (f", {kind}" if kind else ""))

        soup = BeautifulSoup(resp.content, "lxml")
        records = []
        seen_hrefs: set[str] = set()

        for a in soup.find_all("a", href=True):
            href = a.get("href", "")
            if href in _EXCLUDE_PATHS or not _JOB_HREF_RE.match(href):
                continue
            if href in seen_hrefs:
                continue
            seen_hrefs.add(href)

            # External ID: the whole path, slug and base64-style id
            slug_part = href.strip("/")

            # Card metadata: div.kt-widget4__info is the card container
            card = a.find_parent("div", class_=lambda c: c and "kt-widget4__info" in c)
            item = a.find_parent("div", class_=lambda c: c and "kt-widget4__item" in c)
            if card is None:
                continue
            title = a.get_text(" ", strip=True)
            if not title:
                continue

            records.append({
                "external_id": slug_part,
                "title": title,
                "company_name": "Kairós DS",
                "company_domain": "kairosds.com",
                "url": _BASE_URL + href,
                **{field: _field(card, icon) for field, icon in _FIELD_ICONS.items()},
                "card": str(item or card),
            })
        if not records:
            kind = self.empty_answer("job list", resp.text, refusal=_CHECK_PAGE, no_results=_NO_RESULTS,
                                     job_list=_JOB_LIST)
            if kind in (REFUSAL_PAGE, NO_JOB_LIST):   # not the site's own "no results": not fetched
                raise RuntimeError(kind)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""
        place = raw.get("location") or ""
        description = self._fetch_description(url)
        mode = work_mode(title, f"{place}\n{description or ''}", site_says_remote=place.lower() == "remoto")
        if mode in ("hybrid", "onsite") and place.lower() in ("", "remoto"):
            place = _ad_place(description) or place
        location = _SITE_MODE_RE.sub("", place).strip() or "Spain"
        if mode == "hybrid":
            location += " (hybrid)"
        raw_data = self._with_job_page(raw, url)
        job_page = raw_data.get("job_page")
        # The job page's JobPosting date; the card's "hace 12 días" is rounded (a day or more later).
        posted = date_value(job_page.get("datePosted")) if isinstance(job_page, dict) else None
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name", "Kairós DS"),
            "company_domain": raw.get("company_domain"),
            "url": url,
            "location": location,
            "remote": mode == "remote",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "es",
            "date_posted": posted or relative_date(raw.get("date_raw")),   # "hace 3 días"
            "date_found": date.today().isoformat(),
            "tags": [t for t in (mode, raw.get("category")) if t],
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw_data,
        }


def _ad_place(description: str | None) -> str | None:
    """The town(s) the ad names for the job ("Residencia en Mallorca" → "Mallorca"; several joined by "; "),
    None when it names none."""
    m = _AD_PLACE_RE.search(description or "")
    if not m:
        return None
    towns = [_TRAILING_LINK_RE.sub("", town) for town in _TOWN_SEP_RE.split(m.group(1)) if town]
    return "; ".join(towns) or None


def _field(card, icon: str) -> str:
    """The text after the card's `icon` ("Madrid (Híbrido)"), whitespace collapsed; "" when the card has none."""
    i = card.find("i", class_=icon)
    return " ".join(i.parent.get_text(" ", strip=True).split()) if i else ""
