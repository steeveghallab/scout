"""Lenny's Jobs — product-management job board curated by Lenny's Newsletter.

Was DNS-dead as of a prior session's probe; confirmed back online 2026-09-11. Client-rendered
(Next.js) — the site's own DNS being dead before was the real blocker, not the SPA rendering,
though Playwright is still required since the server HTML has only ~2 links pre-hydration.

Each job card is a `div.p-4` containing: a company link to trueup.io/co/<slug> (company name is
its link text), a title link to the job's own ATS/apply page (external — ashbyhq, amazon.jobs,
google careers, etc., each with lennysjobs utm tracking already on the URL), a location line,
and a relative "posted N days ago" line. No salary or description in the card; the target URL
is itself the original job posting, so no separate detail-page fetch needed.
The card (div.p-4) is kept whole in raw_data["card"], the job page's own data (JSON-LD JobPosting, else its
microdata element) in raw_data["job_page"].
"""

import re
from datetime import date, timedelta

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "lennys_jobs"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.lennysjobs.com/"
_AGE_RE = re.compile(r"(\d+)\s*(day|hour|week|month)s?\b", re.I)  # card text is "17 days", no "ago"


def _parse_age(text: str) -> str | None:
    m = _AGE_RE.search(text or "")
    if not m:
        return None
    n, unit = int(m.group(1)), m.group(2).lower()
    delta = {
        "hour": timedelta(hours=n),
        "day": timedelta(days=n),
        "week": timedelta(weeks=n),
        "month": timedelta(days=n * 30),
    }[unit]
    return (date.today() - delta).isoformat()


class LennysJobsSource(BaseSource):
    KEEPS_JOB_PAGE = True

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            html = fetch_rendered(_JOBS_URL, wait_for="div.p-4", timeout=25000)
        except BrowserNotAvailableError:
            print(f"  WARN [{SOURCE_NAME}]: Playwright not installed — skipping")
            return []
        except Exception as e:
            print(f"  WARN [{SOURCE_NAME}]: render error — {e}")
            return []

        soup = BeautifulSoup(html, "lxml")
        records = []
        seen_urls: set[str] = set()

        for card in soup.select("div.p-4"):
            # Each card has TWO links to the same trueup.io/co/<slug> URL — one wraps
            # just the logo <img> (empty text), one wraps the visible company name.
            company_candidates = card.find_all("a", href=lambda h: h and h.startswith("https://trueup.io/co/"))
            company = next((a.get_text(strip=True) for a in company_candidates if a.get_text(strip=True)), "")
            title_a = card.find("a", target="_blank")
            if not company or not title_a:
                continue
            job_url = title_a.get("href", "").split("?")[0]
            if not job_url or job_url in seen_urls:
                continue
            seen_urls.add(job_url)

            title = title_a.get_text(strip=True)

            # Location has its own distinguishing class; the company tagline
            # ("Buy now, pay later...") sits between company and location in
            # document order with a different class, so a positional/heuristic
            # scan over stripped_strings would grab the wrong one — target the
            # location's class directly instead.
            location_el = card.find(class_="line-clamp-3")
            location = location_el.get_text(strip=True) if location_el else ""

            age_text = ""
            for t in card.stripped_strings:
                if _AGE_RE.fullmatch(t.strip()):
                    age_text = t.strip()
                    break

            records.append({
                "_url": job_url,
                "_title": title,
                "_company": company,
                "_location": location,
                "_age_text": age_text,
                "card": str(card),
            })

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        title = raw.get("_title", "")
        location = raw.get("_location") or "Remote"
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("_url", ""),
            "title": title,
            "company_name": raw.get("_company", ""),
            "company_domain": None,
            "url": raw.get("_url", ""),
            "location": location,
            "remote": "remote" in location.lower(),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),
            "date_posted": _parse_age(raw.get("_age_text", "")),
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(raw.get("_url", "")),
            "apply_url": raw.get("_url", ""),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": self._with_job_page(raw, raw.get("_url", "")),
        }
