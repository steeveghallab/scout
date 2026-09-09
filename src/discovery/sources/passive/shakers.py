"""Shakers — Playwright browser plugin.

NEEDS_BROWSER: No job links in server HTML — full SPA.
After render: Spanish freelance/project job listings.
"""

import re
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "shakers"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = True

_BASE_URL = "https://www.shakers.com"
_JOBS_URL = f"{_BASE_URL}/en/jobs"


class ShakersSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen = set()

        try:
            for page in range(1, self.max_pages + 1):
                url = f"{_JOBS_URL}?page={page}" if page > 1 else _JOBS_URL
                html = fetch_rendered(url, timeout=25000)
                soup = BeautifulSoup(html, "lxml")

                cards = (
                    soup.select("[class*='job-card']")
                    or soup.select("[class*='JobCard']")
                    or soup.select("[class*='project-card']")
                    or soup.select("[class*='ProjectCard']")
                    or soup.select("article.job")
                    or soup.select("article.project")
                    or soup.select("li.job")
                    or []
                )

                if not cards:
                    links = soup.find_all("a", href=re.compile(r"/(job|project|jobs|projects)/\w"))
                    if not links:
                        break
                    for a in links:
                        href = a.get("href", "")
                        if href and href not in seen:
                            seen.add(href)
                            records.append({"_html": str(a.parent), "_href": href, "_page": page})
                    continue

                page_count = 0
                for card in cards:
                    link = card.find("a", href=re.compile(r"/(job|project)/\w"))
                    if not link:
                        link = card.find("a", href=True)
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

        title_el = soup.find(["h2", "h3", "h4"]) or soup.find(class_=re.compile("title|position|name", re.I))
        title = title_el.get_text(strip=True) if title_el else ""

        company_el = soup.find(class_=re.compile("company|empresa|client|employer", re.I))
        company = company_el.get_text(strip=True) if company_el else ""

        location_el = soup.find(class_=re.compile("location|ciudad|city|place", re.I))
        location = location_el.get_text(strip=True) if location_el else "Spain"

        url = (_BASE_URL + href) if href.startswith("/") else href
        external_id = href.rstrip("/").split("/")[-1]

        remote = bool(re.search(r"remote|remoto|teletrabajo|distributed|worldwide", (location + title).lower()))

        return {
            "source": SOURCE_NAME,
            "external_id": external_id,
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
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
