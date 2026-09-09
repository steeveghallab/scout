"""4 Day Week — Playwright browser plugin.

After render: div[data-testid='job-card'] — 50 cards confirmed.
Card text format: "Title NEW 5h Company · Remote · Location score tags"
Job links: /job/title-at-company-hexid
All listings have reduced hours; most are remote.
"""

import re
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "fourday_week"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 20
NEEDS_BROWSER = True

_BASE_URL = "https://4dayweek.io"
_JOBS_URL = f"{_BASE_URL}/remote-jobs"
_CARD_SEL = "div[data-testid='job-card']"


class FourDayWeekSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen = set()

        try:
            for page in range(1, self.max_pages + 1):
                url = f"{_JOBS_URL}?page={page}" if page > 1 else _JOBS_URL
                html = fetch_rendered(url, wait_for=_CARD_SEL, timeout=25000)
                soup = BeautifulSoup(html, "lxml")

                cards = soup.select(_CARD_SEL)
                if not cards:
                    break

                page_count = 0
                for card in cards:
                    link = card.find("a", href=re.compile(r"^/job/"))
                    href = (link["href"] if link else "").strip()
                    if not href or href in seen:
                        continue
                    seen.add(href)
                    records.append({"_html": str(card), "_href": href, "_page": page})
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
        soup = BeautifulSoup(raw.get("_html", ""), "lxml")
        href = raw.get("_href", "")

        # Title: first h2/h3/h4 or the heading element
        title_el = soup.find(["h2", "h3", "h4"])
        title = title_el.get_text(strip=True) if title_el else ""

        # Strip trailing "NEW" tag if present
        title = re.sub(r"\s+NEW\s*$", "", title, flags=re.I).strip()

        # Company: text after "·" separator in card; or parse from href slug
        # Slug format: /job/backend-developer-at-handlerbund-7309cc6a
        company = ""
        m = re.search(r"-at-(.+?)-[0-9a-f]{8}$", href)
        if m:
            company = m.group(1).replace("-", " ").title()

        if not company:
            # Try to find company in card text after the title
            texts = [t.strip() for t in soup.stripped_strings]
            for i, t in enumerate(texts):
                if t == title and i + 1 < len(texts):
                    company = texts[i + 1]
                    break

        # Location: look for text after "·" that matches location pattern
        full_text = soup.get_text(" ", strip=True)
        location = "Remote"
        loc_match = re.search(r"Remote\s*[·•]\s*(.+?)(?:\s*\d|\s*$)", full_text)
        if loc_match:
            location = "Remote, " + loc_match.group(1).strip()
        elif re.search(r"\bRemote\b", full_text, re.I):
            location = "Remote"

        url = _BASE_URL + href
        external_id = href.rstrip("/").split("/")[-1]

        # Date: look for "Xh" or "Xd" age indicator
        age_match = re.search(r"\b(\d+)([hd])\b", full_text)
        date_posted = None
        if age_match:
            n, unit = int(age_match.group(1)), age_match.group(2)
            from datetime import timedelta
            delta = timedelta(hours=n) if unit == "h" else timedelta(days=n)
            date_posted = (date.today() - delta).isoformat()

        return {
            "source": SOURCE_NAME,
            "external_id": external_id,
            "title": title,
            "company_name": company,
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": True,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
