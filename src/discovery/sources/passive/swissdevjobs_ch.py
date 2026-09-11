"""SwissDevJobs — Playwright browser plugin.

After render: extracts from LD+JSON ItemList (15 items/page).
Same site architecture as germantechjobs_de (same operator).
Pagination: /jobs?page=N (no /all/all needed here)
"""

import json
import re
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "swissdevjobs_ch"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_BASE_URL = "https://swissdevjobs.ch"
_LISTING_URL = f"{_BASE_URL}/jobs"


class SwissDevJobsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen = set()

        try:
            for page in range(1, self.max_pages + 1):
                url = f"{_LISTING_URL}?page={page}" if page > 1 else _LISTING_URL
                html = fetch_rendered(url, timeout=25000)
                soup = BeautifulSoup(html, "lxml")

                # Primary: LD+JSON ItemList
                page_records = []
                for s in soup.find_all("script", type="application/ld+json"):
                    try:
                        data = json.loads(s.string or "{}")
                        if data.get("@type") == "ItemList":
                            for item in data.get("itemListElement", []):
                                job_url = item.get("url", "")
                                if not job_url or job_url in seen:
                                    continue
                                seen.add(job_url)
                                page_records.append({"_url": job_url, "_page": page})
                    except Exception:
                        continue

                # Fallback: DOM links inside job-postings-inner-wrapper
                if not page_records:
                    wrapper = soup.select_one("div#job-postings-inner-wrapper")
                    if wrapper:
                        for a in wrapper.find_all("a", href=re.compile(r"/jobs/\w")):
                            href = a.get("href", "")
                            full = (_BASE_URL + href) if href.startswith("/") else href
                            if full and full not in seen and "/jobs/C++" not in full and "/jobs/dot" not in full:
                                seen.add(full)
                                page_records.append({"_url": full, "_html": str(a.parent), "_page": page})

                # Match LD+JSON urls to DOM cards for title/company
                wrapper = soup.select_one("div#job-postings-inner-wrapper")
                if wrapper:
                    card_map = {}
                    for a in wrapper.find_all("a", href=re.compile(r"/jobs/\w")):
                        href = a.get("href", "")
                        full = (_BASE_URL + href) if href.startswith("/") else href
                        if full and not re.search(r"/jobs/(C\+\+|dot|Data|Golang|Java|Python|React|Angular|Vue|Swift|Kotlin|PHP|Ruby|Rust|Scala|all)", full):
                            card_map[full] = str(a.parent)
                    for r in page_records:
                        if r["_url"] in card_map and "_html" not in r:
                            r["_html"] = card_map[r["_url"]]

                records.extend(page_records)
                if not page_records:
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
        job_url = raw.get("_url", "")
        slug = job_url.rstrip("/").split("/")[-1]
        html = raw.get("_html", "")

        title = ""
        company = ""

        if html:
            soup = BeautifulSoup(html, "lxml")
            title_el = soup.find(["h2", "h3", "h4"]) or soup.find(class_=re.compile("title|position|role", re.I))
            if title_el:
                title = title_el.get_text(strip=True)
            company_el = soup.find(class_=re.compile("company|employer", re.I))
            if company_el:
                company = company_el.get_text(strip=True)

        if not title:
            title = slug.replace("-", " ").strip()

        external_id = slug
        remote = bool(re.search(r"remote|homeoffice", (title + slug).lower()))
        location = "Remote" if remote else "Switzerland"

        return {
            "source": SOURCE_NAME,
            "external_id": external_id,
            "title": title,
            "company_name": company,
            "company_domain": None,
            "url": job_url,
            "location": location,
            "remote": remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(job_url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
