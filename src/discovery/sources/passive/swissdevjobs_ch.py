"""SwissDevJobs — Playwright browser plugin.

Reads the remote-only listing `/jobs/all/remote`, which shows every current remote job on one
page (no paging, nothing more loads on scroll). The all-jobs listing `/jobs` ignores `?page=N`
(it returns page 1 again) and its jobs are Swiss on-site roles the keep filter drops anyway.
After render: LD+JSON ItemList + `data-test="card-body"` cards. The listing also holds a
"Job Alert" advert card, which is skipped. Same site architecture as germantechjobs_de.
"""

import json
import re
from datetime import date

import requests
from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError
from discovery.dates import date_value, page_posted_date

SOURCE_NAME = "swissdevjobs_ch"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_BASE_URL = "https://swissdevjobs.ch"
_LISTING_URL = f"{_BASE_URL}/jobs/all/remote"
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


_DETAILED_JOB_RE = re.compile(r"window\.__detailedJob\s*=\s*")
# The ad's parts in window.__detailedJob, in the order the job page shows them
_AD_PARTS = [("description", ""), ("responsibilitiesTextArea", "Responsibilities"),
             ("requirementsMustTextArea", "Requirements"), ("requirementsNiceTextArea", "Nice to have")]


_REPUBLISHED_AFTER_DAYS = 7   # activeFrom this long after createdAt = put online again (not the first time)


def _detailed_job(html: str) -> dict | None:
    """The job page's `window.__detailedJob` object (the page is a JavaScript app, its HTML is empty)."""
    m = _DETAILED_JOB_RE.search(html or "")
    if not m:
        return None
    try:
        job, _ = json.JSONDecoder().raw_decode(html, m.end())
    except ValueError:
        return None
    return job if isinstance(job, dict) else None


def _is_republished(job: dict | None) -> bool:
    """True when the ad was put online again: `activeFrom` more than a week after `createdAt`
    (created in May, online again in September). The day after creation is its first publication."""
    created, active = (date_value((job or {}).get(k)) for k in ("createdAt", "activeFrom"))
    if not created or not active:
        return False
    return (date.fromisoformat(active) - date.fromisoformat(created)).days > _REPUBLISHED_AFTER_DAYS


def _detailed_job_text(html: str) -> str | None:
    """The ad text of a job page, from `window.__detailedJob`: intro, responsibilities,
    must / nice-to-have requirements."""
    job = _detailed_job(html)
    if job is None:
        return None
    parts = []
    for key, heading in _AD_PARTS:
        text = (job.get(key) or "").strip() if isinstance(job.get(key), str) else ""
        if text:
            parts.append(f"{heading}\n{text}" if heading else text)
    return "\n\n".join(parts) or None


def _is_advert(record: dict) -> bool:
    """The "Job Alert" card ("Haven't found your dream IT job yet?") is not a job; in the LD+JSON
    list it is `/jobs/-Newsletter-Teaser`."""
    url = record.get("_url", "").lower()
    return "newsletter-teaser" in url or "job alert" in (record.get("_html") or "").lower()


class SwissDevJobsSource(BaseSource):
    DATE_FROM_DETAIL = True
    # window.__detailedJob on the job page: activeFrom = the day the ad was last put online (a job
    # re-published because it is still open counts from then); createdAt = first created.
    DETAIL_DATE_FIELDS = ("activeFrom", "createdAt")

    def _fetch_description_uncached(self, url: str, selector: str | None = None) -> str | None:
        """The job page's ad comes from its window.__detailedJob data, not its (empty) HTML.
        `_fetch_description()` around it still reuses saved descriptions."""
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
            html = fetch_rendered(_LISTING_URL, timeout=25000)
            soup = BeautifulSoup(html, "lxml")

            # Primary: LD+JSON ItemList
            for s in soup.find_all("script", type="application/ld+json"):
                try:
                    data = json.loads(s.string or "{}")
                    if data.get("@type") == "ItemList":
                        for item in data.get("itemListElement", []):
                            job_url = item.get("url", "")
                            if not job_url or job_url in seen:
                                continue
                            seen.add(job_url)
                            records.append({"_url": job_url})
                except Exception:
                    continue

            # Match LD+JSON urls to whole DOM cards: data-test="card-body" is the card container
            # (each card has two anchors with the same href; an anchor's parent is only a slice
            # of the card). Same markup as germantechjobs_de.py.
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

                if not records:
                    for full, html_str in card_map.items():
                        if full not in seen:
                            seen.add(full)
                            records.append({"_url": full, "_html": html_str})
                else:
                    for r in records:
                        if r["_url"] in card_map:
                            r["_html"] = card_map[r["_url"]]

            records = [r for r in records if not _is_advert(r)]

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
