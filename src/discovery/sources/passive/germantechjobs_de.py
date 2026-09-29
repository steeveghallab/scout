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
from discovery.sources.passive.swissdevjobs_ch import _UA, _detailed_job, _detailed_job_text, _is_republished

SOURCE_NAME = "germantechjobs_de"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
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
                # container itself instead).
                wrapper = soup.select_one("div#job-postings-inner-wrapper")
                if wrapper:
                    card_map = {}
                    for card in wrapper.find_all(attrs={"data-test": "card-body"}):
                        a = card.find("a", href=re.compile(r"/jobs/\w"))
                        if not a:
                            continue
                        href = a.get("href", "")
                        full = (_BASE_URL + href) if href.startswith("/") else href
                        if full and "/jobs/all" not in full:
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
        location = "Germany"
        salary_min = salary_max = salary_currency = None
        tags: list[str] = []
        remote = False

        if html:
            soup = BeautifulSoup(html, "lxml")
            title_el = soup.find(class_="jobteaser-name-header") or soup.find(["h2", "h3", "h4"])
            if title_el:
                title = title_el.get_text(strip=True)

            # Card text sequence (verified live 2026-09-11): [title, "Speichern",
            # salary?, company, address, "+ Remote (DE)"?, skill tags...]. Company
            # name is plain text here — reliable enough not to need the logo-image
            # slug workaround.
            texts = [
                t.strip() for t in soup.stripped_strings
                if t.strip() and t.strip().lower() != "speichern" and t.strip() != title
            ]
            idx = 0
            if idx < len(texts) and re.search(r"[\d.,]+\s*[-–]\s*[\d.,]+\s*€", texts[idx]):
                salary_min, salary_max, salary_currency = self._parse_salary_range(texts[idx])
                idx += 1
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
