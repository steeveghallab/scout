"""wellfound — NEEDS_BROWSER: Playwright scraper for Wellfound (formerly AngelList Talent).

Verified 2026-09-14: page renders with domcontentloaded + wait_for a[href^="/jobs/"].
No login required for the role-based search page. ~40 jobs per page across 30+ pages.
Job structure: grouped by company under data-testid="startup-header" divs.
"""

import re
from datetime import date, timedelta

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "wellfound"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_BASE_URL = "https://wellfound.com"
# Role-based remote search; page=N for pagination
_SEARCH_URL = "https://wellfound.com/role/r/product-manager?remote=true&page={page}"
_WAIT_SEL = "a[href^='/jobs/']"

_SALARY_RE = re.compile(r"[\$€£][\d,.]+[kK]?\s*[–\-]\s*[\$€£]?[\d,.]+[kK]?")
_DATE_RE = re.compile(r"(\d+)\s+(day|week|month|year)s?\s+ago|today|yesterday", re.I)
_REMOTE_RE = re.compile(r"remote", re.I)


class WellfoundSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen_ids = set()

        try:
            for page_num in range(1, self.max_pages + 1):
                url = _SEARCH_URL.format(page=page_num)
                html = fetch_rendered(
                    url,
                    wait_for=_WAIT_SEL,
                    timeout=25000,
                    wait_until="domcontentloaded",
                )
                soup = BeautifulSoup(html, "lxml")

                job_links = soup.find_all("a", href=lambda h: h and h.startswith("/jobs/"))
                if not job_links:
                    break

                page_count = 0
                for link in job_links:
                    rec = _parse_job(link)
                    if not rec:
                        continue
                    job_id = rec.get("job_id", "")
                    if not job_id or job_id in seen_ids:
                        continue
                    seen_ids.add(job_id)
                    records.append(rec)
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
        title = raw.get("title", "")
        location = raw.get("location", "")
        remote = bool(_REMOTE_RE.search(location)) or bool(_REMOTE_RE.search(title))

        salary_min, salary_max, salary_currency = self._parse_salary_range(
            raw.get("_salary_text", "") or ""
        )

        url = _BASE_URL + raw.get("href", "") if raw.get("href", "").startswith("/") else raw.get("href", "")

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("job_id", ""),
            "title": title,
            "company_name": raw.get("company", "") or "",
            "company_domain": None,
            "url": url,
            "location": location or "Remote",
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "en",
            "date_posted": raw.get("date_posted"),
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }


def _parse_job(link) -> dict | None:
    href = link.get("href", "")
    if not href.startswith("/jobs/"):
        return None

    title = link.get_text(strip=True)
    if not title:
        return None

    # Job ID from href: /jobs/4675556-growth-product-manager
    parts = href.split("/jobs/", 1)[-1].split("-", 1)
    job_id = parts[0] if parts[0].isdigit() else ""
    if not job_id:
        return None

    # Traverse 5 levels up to reach the company section container
    company_section = link
    for _ in range(5):
        if company_section.parent:
            company_section = company_section.parent

    h2 = company_section.find("h2")
    company = h2.get_text(strip=True) if h2 else ""

    # Traverse 3 levels up to reach the job card (min-h div with salary/location/date)
    job_card = link
    for _ in range(3):
        if job_card.parent:
            job_card = job_card.parent

    spans = [s.get_text(strip=True) for s in job_card.find_all("span") if s.get_text(strip=True)]

    # spans[0] = employment type, spans[1] = salary (if present), then location, then date
    salary_text = ""
    location = ""
    date_text = ""

    for span in spans[1:]:  # skip employment type
        if _SALARY_RE.search(span):
            salary_text = span
        elif _DATE_RE.search(span):
            if not date_text:
                date_text = span
        elif span not in ("Save", "Apply") and not span.startswith("+"):
            # Likely a location
            if not location and len(span) > 3:
                location = span

    return {
        "job_id": job_id,
        "title": title,
        "company": company,
        "href": href,
        "location": _clean_location(location),
        "_salary_text": salary_text,
        "date_posted": _parse_date(date_text),
        "remote": bool(_REMOTE_RE.search(location)),
    }


def _clean_location(text: str) -> str:
    """Strip 'Remote only •' prefix, keep country/region part."""
    text = re.sub(r"^Remote\s+only\s*[•·]\s*", "", text, flags=re.I).strip()
    text = re.sub(r"^Remote\s*[•·]\s*", "", text, flags=re.I).strip()
    # Remove "+N" suffix (extra locations badge)
    text = re.sub(r"\s*\+\d+$", "", text).strip()
    return text or "Remote"


def _parse_date(text: str) -> str | None:
    if not text:
        return None
    text_l = text.lower().strip()
    today = date.today()
    if "today" in text_l:
        return today.isoformat()
    if "yesterday" in text_l:
        return (today - timedelta(days=1)).isoformat()
    m = _DATE_RE.match(text_l)
    if m:
        n = int(m.group(1))
        unit = m.group(2)
        if unit == "day":
            return (today - timedelta(days=n)).isoformat()
        if unit == "week":
            return (today - timedelta(weeks=n)).isoformat()
        if unit == "month":
            return (today - timedelta(days=n * 30)).isoformat()
        if unit == "year":
            return (today - timedelta(days=n * 365)).isoformat()
    return None
