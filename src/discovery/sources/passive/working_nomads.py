"""Working Nomads — Playwright browser plugin.

NEEDS_BROWSER: AngularJS SPA — RSS endpoint returns HTML, not XML.
After render: job list items with category filter.
"""

import re
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "working_nomads"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = True

_BASE_URL = "https://www.workingnomads.com"
_CATEGORIES = [
    f"{_BASE_URL}/jobs?category=product-management",
    f"{_BASE_URL}/jobs?category=project-management",
]


class WorkingNomadsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen = set()

        try:
            for cat_url in _CATEGORIES:
                html = fetch_rendered(cat_url, timeout=25000)
                soup = BeautifulSoup(html, "lxml")

                # AngularJS renders li.job or similar; try several patterns
                cards = (
                    soup.select("li.job")
                    or soup.select("div.job-listing")
                    or soup.select("[ng-repeat] li")
                    or soup.select(".jobs-list li")
                    or soup.select("article.job")
                    or []
                )

                if not cards:
                    # Fallback: all links pointing to /jobs/<slug>
                    cards = []
                    for a in soup.find_all("a", href=re.compile(r"/jobs/\w")):
                        href = a["href"]
                        if href not in seen:
                            seen.add(href)
                            cards.append(a.parent)

                for card in cards:
                    link = card.find("a", href=re.compile(r"/jobs/\w"))
                    href = (link["href"] if link else "").strip()
                    if not href or href in seen:
                        continue
                    seen.add(href)
                    records.append({"_html": str(card), "_href": href, "_cat": cat_url})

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

        title_el = soup.find(["h2", "h3", "h4"]) or soup.find(class_=re.compile("title|position", re.I))
        title = title_el.get_text(strip=True) if title_el else ""

        company_el = soup.find(class_=re.compile("company|employer|org", re.I))
        company = company_el.get_text(strip=True) if company_el else ""

        url = (_BASE_URL + href) if href.startswith("/") else href
        external_id = href.rstrip("/").split("/")[-1]

        return {
            "source": SOURCE_NAME,
            "external_id": external_id,
            "title": title,
            "company_name": company,
            "company_domain": None,
            "url": url,
            "location": "Remote",
            "remote": True,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
