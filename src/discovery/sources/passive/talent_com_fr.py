"""talent_com_fr — BeautifulSoup scraper. Server-rendered HTML, first page only.

fr.talent.com returns ~20 server-rendered job cards per search (`/jobs?k=<keyword>`), one search per
profile keyword, deduped by job id. Cards identified by data-job-id attribute. Title/company/location
via JobCard_* class prefix selectors (CSS module classes — prefix is stable, hash suffix may change on
redeploys). View links at /view?id={numeric_id}. No server-side pagination (?page=, ?start=,
?offset= return the same results); `l=` does not narrow the results.
The ad is on the job page (`[class^=styles_jobDescriptionColumn]`, no JSON-LD). Work mode from the
ad's words (`discovery/work_mode.py`): full remote → `remote: True`; partial home office
("télétravail jusqu'à 2 jours par semaine") → tag "hybrid", "(hybrid)" after the location, kept.
The keep filter needs the ad, so job pages are loaded in `fetch()`; saved in `raw_data["detail"]`
and reused on later runs.
"""

import re
from datetime import date

import requests
from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.dates import date_value
from discovery.work_mode import keep_hybrid, work_mode

SOURCE_NAME = "talent_com_fr"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_SEARCH_URL = "https://fr.talent.com/jobs"
_BASE_URL = "https://fr.talent.com"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
_VIEW_ID_RE = re.compile(r"/view\?id=(\d+)")


def _first_by_class_substr(element, substr: str):
    """Find first descendant whose class attribute contains substr."""
    results = element.select(f'[class*="{substr}"]')
    return results[0] if results else None


class TalentComFrSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = [k for k in (profile.get("keywords") or ["product manager"]) if k.strip()]
        records, seen, complete = [], set(), True
        for kw in keywords:
            try:
                resp = requests.get(_SEARCH_URL, params={"k": kw}, headers=_HEADERS,
                                    timeout=self.timeout_scraper)
                resp.raise_for_status()
            except requests.RequestException as exc:
                print(f"  WARN [{SOURCE_NAME} {kw!r}]: {exc} — keeping what was fetched, not cached")
                complete = False
                continue

            for card in BeautifulSoup(resp.content, "lxml").find_all(attrs={"data-job-id": True}):
                title_el = _first_by_class_substr(card, "JobCard_title")
                company_el = _first_by_class_substr(card, "JobCard_company")
                location_el = _first_by_class_substr(card, "JobCard_location")
                link_el = card.find("a", href=_VIEW_ID_RE)
                # <time datetime="2026-09-28T11:58:10Z">Dernière mise à jour : il y a 20 heures</time>
                time_el = card.find("time")

                title = title_el.get_text(strip=True) if title_el else ""
                href = link_el["href"] if link_el else ""
                id_match = _VIEW_ID_RE.search(href)
                external_id = id_match.group(1) if id_match else card.get("data-job-id", "")
                if not title or external_id in seen:
                    continue
                seen.add(external_id)
                url = _BASE_URL + href if href.startswith("/") else href
                records.append({
                    "external_id": external_id,
                    "title": title,
                    "company_name": company_el.get_text(strip=True) if company_el else "",
                    "url": url,
                    "location": location_el.get_text(strip=True) if location_el else "",
                    "date_updated": time_el.get("datetime", "") if time_el else "",
                    "_detail": self._detail(url),
                })
            if self.enough_jobs(records):
                break

        if complete and records:
            self._save_cache(records)
        return records

    def _detail(self, url: str) -> dict:
        """The ad text of the job page: reused when saved on an earlier run, else loaded once."""
        known = (self._known_job(url) or {}).get("detail")
        if known:
            self._count_detail(reused=True)
            return known
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=self.timeout_scraper)
            resp.raise_for_status()
            column = BeautifulSoup(resp.content, "lxml").select_one("[class^='styles_jobDescriptionColumn']")
            detail = {"description": str(column)} if column else {}
        except requests.RequestException as exc:
            print(f"  WARN [{SOURCE_NAME}] job page failed for {url}: {exc}")
            detail = {}
        self._count_detail(reused=False)
        return detail

    def _matches_profile(self, normalized: dict, profile: dict) -> bool:
        """Also keep hybrid jobs (partial home office): not remote, kept on purpose."""
        return super()._matches_profile(normalized, profile) or keep_hybrid(normalized, profile)

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location = raw.get("location") or "France"
        url = raw.get("url") or ""
        detail = raw.get("_detail") or {}
        description = self._clean_description(detail.get("description") or "") or None
        site_remote = bool(re.search(r"\btélétravail\b|\bremote\b|\bdistance\b", location, re.I))
        mode = work_mode(title, description or "", site_remote)
        if mode == "hybrid":
            location += " (hybrid)"
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": mode == "remote",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            # The only date talent.com gives: "Dernière mise à jour" (last update) of the card
            "date_posted": date_value(raw.get("date_updated")),
            "date_found": date.today().isoformat(),
            "tags": [mode] if mode else [],
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": {**{k: v for k, v in raw.items() if k != "_detail"}, "detail": detail},
        }
