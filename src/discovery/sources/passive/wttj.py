"""Welcome to the Jungle — Playwright browser plugin.

NEEDS_BROWSER: Next.js SPA — no job data in server HTML.
After render: li[data-testid='search-results-list-item'] cards.
"""

import re
from datetime import date, timedelta

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "wttj"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = True

_BASE_URL = "https://www.welcometothejungle.com"
_SEARCH_URL = f"{_BASE_URL}/en/jobs"
_CARD_SEL = "li[data-testid='search-results-list-item']"


def _parse_relative_date(text: str) -> str | None:
    text = (text or "").lower()
    today = date.today()
    m = re.search(r"(\d+)\s*day", text)
    if m:
        return (today - timedelta(days=int(m.group(1)))).isoformat()
    if "today" in text or "just" in text or "now" in text:
        return today.isoformat()
    if "yesterday" in text:
        return (today - timedelta(days=1)).isoformat()
    return None


class WTTJSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            keywords = "+".join((profile.get("keywords") or [])[:3])
            url = f"{_SEARCH_URL}?query={keywords}&page=1"
            records = []

            for page in range(1, self.max_pages + 1):
                page_url = f"{_SEARCH_URL}?query={keywords}&page={page}"
                html = fetch_rendered(page_url, wait_for=_CARD_SEL, timeout=20000)
                soup = BeautifulSoup(html, "lxml")
                cards = soup.select(_CARD_SEL)
                if not cards:
                    break

                for card in cards:
                    link = card.find("a", href=re.compile(r"/en/jobs/"))
                    records.append({
                        "_html": str(card),
                        "_page": page,
                        "_href": link["href"] if link else "",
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
        soup = BeautifulSoup(raw.get("_html", ""), "lxml")

        # Title: h3 or first strong element, or any heading
        title_el = soup.find(["h3", "h4", "h2"]) or soup.find("strong")
        title = title_el.get_text(strip=True) if title_el else ""

        # Company: second prominent text block or span with company-like attributes
        company_el = soup.find(attrs={"data-testid": re.compile("company", re.I)})
        if not company_el:
            company_el = soup.find("span", class_=re.compile("company", re.I))
        company = company_el.get_text(strip=True) if company_el else ""

        # Location
        location_el = soup.find(attrs={"data-testid": re.compile("location|city", re.I)})
        if not location_el:
            location_el = soup.find("span", class_=re.compile("location|city", re.I))
        location = location_el.get_text(strip=True) if location_el else ""

        # URL: prefer card href, else reconstruct from link
        href = raw.get("_href", "")
        url = (_BASE_URL + href) if href and href.startswith("/") else href

        # External ID from href slug
        slug = href.rstrip("/").split("/")[-1] if href else ""

        # Remote
        remote = bool(re.search(r"remote|télétravail|teletrabajo", (location + str(soup)).lower()))

        # Date
        date_el = soup.find("time")
        if date_el:
            dp = date_el.get("datetime", "")[:10] or _parse_relative_date(date_el.get_text())
        else:
            dp = None

        return {
            "source": SOURCE_NAME,
            "external_id": slug,
            "title": title,
            "company_name": company,
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": dp,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
