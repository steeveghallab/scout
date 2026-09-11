"""jobs_ch — BeautifulSoup scraper. Server-rendered HTML, no public API.

Probe 2026-09-08: page is fully server-rendered (no __NEXT_DATA__, no SPA shell).
Job links follow /en/vacancies/detail/{uuid}/ pattern. Pagination via ?page=N.
robots.txt blocks /api/ for bots — no internal API accessible.
~20 jobs per page, 600+ results for "product manager" across Switzerland.
Language detection needed: Swiss board posts in en/de/fr.
"""

import logging
import re
import time
from datetime import date, timedelta

import requests
import urllib3
from bs4 import BeautifulSoup

from discovery.base import BaseSource

urllib3.disable_warnings()

SOURCE_NAME = "jobs_ch"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_BASE_URL = "https://www.jobs.ch"
_SEARCH_URL = "https://www.jobs.ch/en/vacancies/"
_VACANCY_RE = re.compile(r"/en/vacancies/detail/([0-9a-f\-]+)/")
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
_RELATIVE_DATE_RE = re.compile(r"(\d+)\s+(hour|day|week|month)", re.I)


def _parse_relative_date(text: str) -> str | None:
    m = _RELATIVE_DATE_RE.search(text or "")
    if not m:
        if re.search(r"today|heute|aujourd", text or "", re.I):
            return date.today().isoformat()
        if re.search(r"yesterday|gestern|hier", text or "", re.I):
            return (date.today() - timedelta(days=1)).isoformat()
        return None
    n, unit = int(m.group(1)), m.group(2).lower()
    if unit == "hour":
        return date.today().isoformat()
    if unit == "day":
        return (date.today() - timedelta(days=n)).isoformat()
    if unit == "week":
        return (date.today() - timedelta(weeks=n)).isoformat()
    if unit == "month":
        return (date.today() - timedelta(days=n * 30)).isoformat()
    return None


def _parse_card_texts(texts: list[str]) -> tuple[str, str, str, str]:
    """Parse text fragments from a jobs.ch card <a data-cy='job-link'> tag.

    Observed fragment sequence (verified 2026-09-08):
      ['2 weeks ago', 'Product Manager', 'Place of work', ':', 'Uzwil',
       'Workload', ':', '80 – 100%', 'Contract type', ':', 'Permanent position',
       'Bühler AG', 'Is this job relevant to you?']

    Labels ('Place of work', 'Workload', 'Contract type') and ':' are separate.
    Company appears directly after the contract-type value.
    """
    _NOISE = re.compile(r"^Is this job relevant|^\s*:\s*$|^$", re.I)
    _DATE_RE = re.compile(
        r"\b(today|yesterday|gestern|heute|hier|maintenant|"
        r"\d+\s+(hour|day|week|month|stunde|tag|woche|monat)s?\s+(ago|vor))\b",
        re.I,
    )
    _LABEL = {
        "place of work", "arbeitsort", "lieu de travail",
        "workload", "pensum", "taux d'activité",
        "contract type", "anstellungsart", "type de contrat",
    }
    _WORKLOAD_RE = re.compile(r"^\d+\s*[–\-]\s*\d+\s*%$|\d+\s*%$")
    _CONTRACT_VAL_RE = re.compile(r"permanent|temporary|unbefristet|befristet|CDI|CDD|freelance", re.I)

    date_text = title = location = company_name = ""
    last_label = ""
    after_contract = False

    for t in texts:
        if _NOISE.search(t):
            continue

        tl = t.lower().strip()

        if tl in _LABEL:
            last_label = tl
            continue

        # Fragment is a value following a known label
        if last_label:
            if "place of work" in last_label or "arbeitsort" in last_label or "lieu" in last_label:
                location = t
            elif "workload" in last_label or "pensum" in last_label or "taux" in last_label:
                pass  # percentage — skip
            elif "contract" in last_label or "anstellungsart" in last_label or "type de contrat" in last_label:
                # Contract value consumed; next fragment = company
                after_contract = True
            last_label = ""
            continue

        if _DATE_RE.search(t):
            if not date_text:
                date_text = t
            continue

        if _WORKLOAD_RE.match(t):
            continue

        if _CONTRACT_VAL_RE.search(t):
            after_contract = True
            continue

        if after_contract and not company_name:
            company_name = t
            after_contract = False
            continue

        if not title:
            title = t

    return title, company_name, location, date_text


class JobsChSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = " ".join(profile.get("keywords", ["product manager"]))
        scraper_delay = self.config.get("network", {}).get("scraper_delay_seconds", 2)
        records = []

        for page in range(1, self.max_pages + 1):
            try:
                resp = requests.get(
                    _SEARCH_URL,
                    params={"term": keywords, "page": page},
                    headers=_HEADERS,
                    timeout=self.timeout_scraper,
                    verify=False,
                )
            except requests.exceptions.Timeout:
                logging.warning("jobs_ch: timeout on page %d", page)
                break

            if resp.status_code in (403, 404, 429):
                logging.warning("jobs_ch: HTTP %d on page %d", resp.status_code, page)
                break
            resp.raise_for_status()

            soup = BeautifulSoup(resp.content, "lxml")

            # Job links: <a data-cy="job-link" href="/en/vacancies/detail/{uuid}/">
            links = soup.find_all("a", attrs={"data-cy": "job-link"})
            if not links:
                break

            seen_ids: set[str] = set()
            for link in links:
                href = link.get("href", "")
                m = _VACANCY_RE.search(href)
                if not m:
                    continue
                external_id = m.group(1)
                if external_id in seen_ids:
                    continue
                seen_ids.add(external_id)

                full_url = _BASE_URL + href if href.startswith("/") else href

                # The <a> tag wraps the entire card. Parse structured children.
                # Observed structure (all inside the link):
                #   [date_text] [title] Place of work:[location]
                #   Workload:[X%] Contract type:[type] [company] [noise]
                texts = [s.strip() for s in link.stripped_strings if s.strip()]

                title, company_name, location, date_text = _parse_card_texts(texts)

                records.append({
                    "external_id": external_id,
                    "title": title,
                    "company_name": company_name,
                    "url": full_url,
                    "location": location or "Switzerland",
                    "date_text": date_text,
                })

            if page < self.max_pages:
                time.sleep(scraper_delay)

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location = raw.get("location") or "Switzerland"
        url = raw.get("url") or ""
        remote = bool(
            re.search(r"\bremote\b|home.?office|télétravail|homeoffice", location, re.I)
            or re.search(r"\bremote\b|home.?office", title, re.I)
        )
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": _parse_relative_date(raw.get("date_text", "")),
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
