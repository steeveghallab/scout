"""indeed_fr — NEEDS_BROWSER: Playwright scraper for Indeed France.

Uses rendered job cards (data-jk attribute) after Playwright loads the page.
Falls back to __NEXT_DATA__ JSON blob if cards are not present.
Same structure as indeed_es, French locale.
"""

import json
import re
from datetime import date, timedelta

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "indeed_fr"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_BASE_URL = "https://fr.indeed.com"
# sc=0kf%3Aattr(DSQF7)%3B = télétravail/remote filter
_SEARCH_URL = (
    "https://fr.indeed.com/emplois"
    "?q={keyword}&sc=0kf%3Aattr%28DSQF7%29%3B&start={start}"
)
_WAIT_SEL = "div.job_seen_beacon"
_RESULTS_PER_PAGE = 15

_REMOTE_RE = re.compile(r"t[ée]l[ée]travail|t[ée]l[ée]work|remote|[àa]\s+distance", re.I)
_DATE_RE = re.compile(
    r"il\s+y\s+a\s+(\d+)\s+(heure|jour|semaine|mois)",
    re.I,
)


class IndeedFrSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen_jk = set()
        keywords = profile.get("keywords", ["product manager"])
        keyword = keywords[0] if keywords else "product manager"

        try:
            for page_num in range(self.max_pages):
                start = page_num * _RESULTS_PER_PAGE
                url = _SEARCH_URL.format(
                    keyword=keyword.replace(" ", "+"),
                    start=start,
                )
                html = fetch_rendered(url, wait_for=_WAIT_SEL, timeout=20000)
                soup = BeautifulSoup(html, "lxml")

                cards = soup.find_all("div", class_="job_seen_beacon")
                if not cards:
                    recs = _try_next_data(soup)
                    for r in recs:
                        jk = r.get("_jk", "")
                        if jk and jk not in seen_jk:
                            seen_jk.add(jk)
                            records.append(r)
                    break

                page_count = 0
                for card in cards:
                    jk = _extract_jk(card)
                    if not jk or jk in seen_jk:
                        continue
                    seen_jk.add(jk)
                    records.append(_parse_card(card, jk, _BASE_URL))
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
        location = raw.get("location", "France")
        remote = raw.get("remote", False) or bool(_REMOTE_RE.search(location)) or bool(_REMOTE_RE.search(title))
        jk = raw.get("_jk", "")
        url = f"{_BASE_URL}/viewjob?jk={jk}" if jk else raw.get("url", "")

        salary_min, salary_max, salary_currency = self._parse_salary_range(
            raw.get("_salary_text", "") or ""
        )

        return {
            "source": SOURCE_NAME,
            "external_id": jk,
            "title": title,
            "company_name": raw.get("company", "") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "fr",
            "date_posted": raw.get("_date_iso"),
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }


_JK_RE = re.compile(r"jk=([a-f0-9]+)")


def _extract_jk(card) -> str:
    a = card.find("a", href=lambda h: h and "/rc/clk?jk=" in h)
    if not a:
        return ""
    m = _JK_RE.search(a.get("href", ""))
    return m.group(1) if m else ""


def _parse_card(card, jk: str, base_url: str) -> dict:
    # Title: link text inside h3.jobTitle
    title = ""
    title_el = card.find("h3", class_=lambda c: c and "jobTitle" in c)
    if title_el:
        a = title_el.find("a")
        title = a.get_text(strip=True) if a else title_el.get_text(strip=True)

    # Company
    company_el = card.find(attrs={"data-testid": "company-name"})
    company = company_el.get_text(strip=True) if company_el else ""

    # Location
    loc_el = card.find(attrs={"data-testid": "text-location"})
    location = loc_el.get_text(strip=True) if loc_el else ""

    # Salary — in metadataContainer ul
    salary_text = ""
    meta_ul = card.find("ul", class_=lambda c: c and "metadataContainer" in c)
    if meta_ul:
        for li in meta_ul.find_all("li"):
            txt = li.get_text(strip=True)
            if any(ch in txt for ch in ["€", "$", "£"]) and re.search(r"\d", txt):
                salary_text = txt
                break

    # Date — "il y a 3 jours", "aujourd'hui"
    date_el = card.find(attrs={"data-testid": lambda v: v and "date" in str(v).lower()})
    date_text = date_el.get_text(strip=True) if date_el else ""
    date_iso = _relative_date_to_iso(date_text)

    return {
        "_jk": jk,
        "title": title,
        "company": company,
        "location": location,
        "remote": bool(_REMOTE_RE.search(location)) or bool(_REMOTE_RE.search(title)),
        "_salary_text": salary_text,
        "_date_text": date_text,
        "_date_iso": date_iso,
        "url": f"{base_url}/viewjob?jk={jk}",
    }


def _try_next_data(soup) -> list[dict]:
    script = soup.find("script", id="__NEXT_DATA__")
    if not script or not script.string:
        return []
    try:
        data = json.loads(script.string)
        jobs = (
            data.get("props", {})
                .get("pageProps", {})
                .get("jobResults", [])
        )
        records = []
        for j in jobs:
            jk = j.get("jobkey") or j.get("jk", "")
            if not jk:
                continue
            records.append({
                "_jk": jk,
                "title": j.get("title", ""),
                "company": j.get("company", ""),
                "location": j.get("formattedLocation") or j.get("location", ""),
                "remote": bool(j.get("remoteLocation", False)),
                "_salary_text": "",
                "_date_text": "",
                "_date_iso": None,
                "url": f"https://fr.indeed.com/viewjob?jk={jk}",
            })
        return records
    except Exception:
        return []


def _relative_date_to_iso(text: str):
    """Convert 'il y a 3 jours' style text to ISO date string, or None."""
    if not text:
        return None
    text_l = text.lower().strip()
    if "aujourd" in text_l or "heure" in text_l:
        return date.today().isoformat()
    m = _DATE_RE.search(text_l)
    if not m:
        return None
    n = int(m.group(1))
    unit = m.group(2).lower()
    if "jour" in unit:
        delta = timedelta(days=n)
    elif "semaine" in unit:
        delta = timedelta(weeks=n)
    elif "mois" in unit:
        delta = timedelta(days=n * 30)
    else:
        return None
    return (date.today() - delta).isoformat()
