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

                # Match LD+JSON urls to whole DOM cards (data-test="card-body" is the
                # stable card container — each card has TWO anchors sharing the same
                # href, one wrapping the logo, one wrapping just the title; taking
                # either anchor's `.parent` grabs only a slice of the card, not the
                # full title+company+salary+address+tags block. Select the card
                # container itself instead — same fix as germantechjobs_de.py, same
                # site operator, same markup, verified live 2026-09-11.)
                wrapper = soup.select_one("div#job-postings-inner-wrapper")
                if wrapper:
                    card_map = {}
                    for card in wrapper.find_all(attrs={"data-test": "card-body"}):
                        a = card.find("a", href=re.compile(r"/jobs/\w"))
                        if not a:
                            continue
                        href = a.get("href", "")
                        full = (_BASE_URL + href) if href.startswith("/") else href
                        if full and not re.search(r"/jobs/(C\+\+|dot|Data|Golang|Java|Python|React|Angular|Vue|Swift|Kotlin|PHP|Ruby|Rust|Scala|all)", full):
                            card_map[full] = str(card)

                    if not page_records:
                        for full, html_str in card_map.items():
                            if full not in seen:
                                seen.add(full)
                                page_records.append({"_url": full, "_html": html_str, "_page": page})
                    else:
                        for r in page_records:
                            if r["_url"] in card_map:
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
        location = "Switzerland"
        salary_min = salary_max = salary_currency = None
        tags: list[str] = []
        remote = False

        if html:
            soup = BeautifulSoup(html, "lxml")
            title_el = soup.find(class_="jobteaser-name-header") or soup.find(["h2", "h3", "h4"])
            if title_el:
                title = title_el.get_text(strip=True)

            # Same card layout as germantechjobs_de (same operator), just English UI
            # ("Save" instead of "Speichern") and Swiss-formatted salary (CHF, ' as
            # thousands separator — handled by _parse_salary_range).
            texts = [
                t.strip() for t in soup.stripped_strings
                if t.strip() and t.strip().lower() != "save" and t.strip() != title
            ]
            idx = 0
            # Require an actual currency marker, not just any numeric range — a workload
            # badge like "80-100%" is also a numeric range and would otherwise be misread
            # as a tiny, wrong salary.
            if idx < len(texts) and re.search(r"CHF|€", texts[idx]):
                salary_min, salary_max, salary_currency = self._parse_salary_range(texts[idx])
                if salary_min or salary_max:
                    idx += 1
                else:
                    salary_min = salary_max = salary_currency = None
            if idx < len(texts):
                company = texts[idx]
                idx += 1
            if idx < len(texts):
                location = texts[idx]
                idx += 1
            for t in texts[idx:]:
                if t.startswith("+") and "remote" in t.lower():
                    remote = True
                else:
                    tags.append(t)

        if not title:
            title = slug.replace("-", " ").strip()

        external_id = slug
        remote = remote or bool(re.search(r"remote|homeoffice", (title + slug).lower()))
        if remote and location == "Switzerland":
            location = "Remote, Switzerland"

        return {
            "source": SOURCE_NAME,
            "external_id": external_id,
            "title": title,
            "company_name": company,
            "company_domain": None,
            "url": job_url,
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(title),
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": self._fetch_description(job_url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
