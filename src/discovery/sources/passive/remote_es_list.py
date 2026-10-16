"""remote_es_list — JSON API scraper. Public /api/jobs endpoint.

Probe 2026-09-08: https://remote.es/api/jobs returns JSON {html, page, hasMore, total}.
HTML contains <article class="job-row" data-href="/{slug}-{id}"> cards.
Card structure: h3 > a (title), .company (company), .chip-green (remote badge), .posted (date).
Search: ?q=<keyword>&page=N — stop when hasMore=False. The search matches the exact capital letters,
so each keyword is searched as written, in lower case and with each word capitalised.
~12 articles per page. A job found by several searches is kept once.
All jobs on this board are remote (chip-green present on every card).
"""

import logging
import re
import time
from datetime import date, timedelta

import requests
from bs4 import BeautifulSoup

from discovery.base import BaseSource

SOURCE_NAME = "remote_es_list"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = False

_API_URL = "https://remote.es/api/jobs"
_BASE_URL = "https://remote.es"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}
_RELATIVE_DATE_RE = re.compile(r"(\d+)\s+(hour|day|week|month)", re.I)
_SLUG_ID_RE = re.compile(r"-(\d+)$")


def _parse_relative_date(text: str) -> str | None:
    m = _RELATIVE_DATE_RE.search(text or "")
    if not m:
        if re.search(r"today|ahora|now", text or "", re.I):
            return date.today().isoformat()
        if re.search(r"yesterday|ayer", text or "", re.I):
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


def _parse_articles(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    articles = soup.find_all("article", class_="job-row")
    records = []
    for article in articles:
        href = article.get("data-href", "")
        id_match = _SLUG_ID_RE.search(href)
        if not id_match:
            continue
        external_id = id_match.group(1)
        url = _BASE_URL + href

        title_el = article.find("h3")
        title = title_el.get_text(strip=True) if title_el else ""

        company_el = article.find(class_="company")
        company_name = company_el.get_text(strip=True) if company_el else ""

        posted_el = article.find(class_="posted")
        date_text = posted_el.get_text(strip=True) if posted_el else ""

        is_remote = bool(article.find(class_="chip-green"))

        records.append({
            "external_id": external_id,
            "title": title,
            "company_name": company_name,
            "url": url,
            "location": "Spain",
            "remote": is_remote,
            "date_text": date_text,
        })
    return records


def _spellings(keyword: str) -> list[str]:
    return list(dict.fromkeys([keyword, keyword.lower(), keyword.title()]))


class RemoteEsListSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        searches = [s for keyword in profile.get("keywords", []) for s in _spellings(keyword)]
        scraper_delay = self.config.get("waits", {}).get("pause_between_requests_seconds", 2)
        records = []
        seen_ids: set[str] = set()

        enough = False
        for keyword in searches:
            if enough:
                break
            for page in range(1, self.max_pages + 1):
                try:
                    resp = requests.get(
                        _API_URL,
                        params={"q": keyword, "page": page},
                        headers=_HEADERS,
                        timeout=self.timeout_scraper,
                    )
                except requests.exceptions.Timeout:
                    logging.warning("remote_es_list: timeout on '%s' page %d", keyword, page)
                    break

                if resp.status_code in (403, 404, 429):
                    logging.warning("remote_es_list: HTTP %d on '%s' page %d", resp.status_code, keyword, page)
                    break
                resp.raise_for_status()

                try:
                    data = resp.json()
                except Exception:
                    logging.warning("remote_es_list: invalid JSON on '%s' page %d", keyword, page)
                    break

                for record in _parse_articles(data.get("html", "")):
                    if record["external_id"] not in seen_ids:
                        seen_ids.add(record["external_id"])
                        records.append(record)

                enough = self.enough_jobs(records)
                if not data.get("hasMore", False) or enough:
                    break

                time.sleep(scraper_delay)

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        location = raw.get("location") or "Spain"
        url = raw.get("url") or ""
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": raw.get("remote", True),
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
