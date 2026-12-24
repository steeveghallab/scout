"""GermanTechJobs — Playwright browser plugin.

After render: extracts from LD+JSON ItemList (15 items/page).
URL format: /jobs/CompanyName-Job-Title-slug
Pagination: /jobs/all/all?page=N
"""

import json
import re
from datetime import date

import requests
from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError
from discovery.dates import page_posted_date
from discovery.sources.passive.swissdevjobs_ch import (_UA, _detailed_job, _detailed_job_text, _is_republished,
                                                       _job_cards, _read_card)

SOURCE_NAME = "germantechjobs_de"
SOURCE_TIER = "experimental"
NEEDS_BROWSER = True

_BASE_URL = "https://germantechjobs.de"
_LISTING_URL = f"{_BASE_URL}/jobs/all/all"


def _parse_slug(slug: str) -> tuple[str, str]:
    """Extract (company, title) from URL slug like 'CompanyName-Job-Title-slug'."""
    parts = slug.split("-")
    if len(parts) < 3:
        return "", slug.replace("-", " ").title()
    # Heuristic: company is usually the first capitalized word(s) before the job title
    # The slug is: CompanyName-Title-Words-location?
    # Try to split at the first verb or standard job-title word
    text = slug.replace("-", " ").replace("_", " ").strip()
    return "", text  # Return raw text as title; company extracted from card HTML


class GermanTechJobsSource(BaseSource):
    DATE_FROM_DETAIL = True
    # window.__detailedJob on the job page: activeFrom = the day the ad was last put online (a job
    # re-published because it is still open counts from then); createdAt = first created.
    DETAIL_DATE_FIELDS = ("activeFrom", "createdAt")

    def _fetch_description_uncached(self, url: str, selector: str | None = None) -> str | None:
        """The job page's ad comes from its window.__detailedJob data, not its (empty) HTML —
        same site software as swissdevjobs_ch. `_fetch_description()` still reuses saved ones."""
        self._count_detail(url, reused=False)
        try:
            resp = requests.get(url, headers={"User-Agent": _UA}, timeout=self.timeout_scraper)
            resp.raise_for_status()
            html = resp.content.decode("utf-8", errors="replace")
        except requests.RequestException as exc:
            print(f"  WARN [{SOURCE_NAME}] job page failed for {url}: {exc}")
            return None
        posted = page_posted_date(html, self.DETAIL_DATE_FIELDS)
        if posted:
            self._detail_dates[url] = posted
        if _is_republished(_detailed_job(html)):
            self._republished.add(url)
        return _detailed_job_text(html)

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen = set()

        try:
            for page in range(1, self.max_pages + 1):
                url = f"{_LISTING_URL}?page={page}" if page > 1 else _LISTING_URL
                html = fetch_rendered(url, waits=self.config["waits"], timeout=25000)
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

                # Match LD+JSON urls to the rendered cards (card markup: swissdevjobs_ch._job_cards)
                card_map = _job_cards(soup, _BASE_URL)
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
            return self.not_run("browser missing: Playwright is not installed")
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
        location = "Germany"
        salary_min = salary_max = salary_currency = None
        tags: list[str] = []
        remote = False

        if html:
            card = _read_card(html)
            title, company, tags, remote = card["title"], card["company"], card["tags"], card["remote"]
            location = card["location"] or location
            if card["salary"]:
                salary_min, salary_max, salary_currency = self._parse_salary_range(card["salary"])

        if not title:
            # Fallback: parse from slug (Company-Job-Title, hyphen-joined)
            title = slug.replace("-", " ").strip()

        external_id = slug
        remote = remote or bool(re.search(r"remote|homeoffice|home.office", (title + slug).lower()))
        if remote and location == "Germany":
            location = "Remote, Germany"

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
            "posting_language": "de",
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
