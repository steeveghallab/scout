"""Dynamite Jobs — Playwright browser plugin.

NEEDS_BROWSER: React SPA. Jobs render as li.result-item elements.
Job URL is in <h2 href="..."> (React component renders href on h2).
All listings are remote by design.
"""

import re
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "dynamite_jobs"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = True

_BASE_URL = "https://dynamitejobs.com"
_JOBS_URL = f"{_BASE_URL}/remote-jobs"


class DynamiteJobsSource(BaseSource):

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

                items = soup.select("li.result-item")
                if not items:
                    break

                page_count = 0
                for item in items:
                    # Job URL is on the h2 href attribute (React Link component)
                    h2 = item.find("h2", href=True)
                    if not h2:
                        continue
                    href = h2.get("href", "").strip()
                    if not href or href in seen:
                        continue
                    seen.add(href)
                    records.append({
                        "_html": str(item),
                        "_href": href,
                        "_page": page,
                    })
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

        # Title from h2 text
        h2 = soup.find("h2")
        title = h2.get_text(strip=True) if h2 else ""

        # Company name: typically the second significant text block after the title
        # Structure: h2(title) | company | contract + salary | location | tags
        text_blocks = [t.strip() for t in soup.stripped_strings if len(t.strip()) > 2]
        company = text_blocks[1] if len(text_blocks) > 1 else ""

        # Salary: match "$Xk" or "$X.Xk - $Xk" patterns
        raw_text = soup.get_text(" ", strip=True)
        sal_match = re.search(r"\$([\d,.]+k?)\s*(?:per month|-\s*\$([\d,.]+k?))", raw_text, re.I)
        salary_text = sal_match.group(0) if sal_match else ""

        # Location tags (e.g. "Latin America", "Europe", "United States")
        location_parts = []
        for t in text_blocks:
            if re.search(r"America|Europe|Asia|Canada|United States|Mexico|Africa|Worldwide|Global|Anywhere", t, re.I):
                location_parts.append(t)
        location = ", ".join(location_parts[:3]) or "Remote"

        url = (_BASE_URL + href) if href.startswith("/") else href
        external_id = href.rstrip("/").split("/")[-1]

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
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
