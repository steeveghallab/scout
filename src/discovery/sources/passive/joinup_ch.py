"""JoinUp.ch — Playwright browser plugin.

NEEDS_BROWSER: Apollo GraphQL SPA — __NEXT_DATA__ has only ROOT_QUERY (no jobs).
After render: try to extract from __APOLLO_STATE__ or DOM cards.
"""

import json
import re
from datetime import date

from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "joinup_ch"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 5
NEEDS_BROWSER = True

_BASE_URL = "https://www.joinup.ch"
_JOBS_URL = f"{_BASE_URL}/jobs"


def _extract_apollo_state(html: str) -> list[dict]:
    """Try to pull job records out of embedded Apollo cache."""
    records = []
    m = re.search(r"__APOLLO_STATE__\s*=\s*(\{.+?});?\s*</script>", html, re.DOTALL)
    if not m:
        return records
    try:
        state = json.loads(m.group(1))
    except Exception:
        return records

    for key, val in state.items():
        if not isinstance(val, dict):
            continue
        # Apollo keys look like "Job:123" or "JobPosting:xyz"
        if not re.match(r"^(Job|JobPosting|Position|Offer)[:_]", key, re.I):
            continue
        title = val.get("title") or val.get("name") or val.get("position") or ""
        if not title:
            continue
        company = ""
        company_ref = val.get("company") or val.get("organization") or {}
        if isinstance(company_ref, dict):
            company_ref_id = company_ref.get("__ref", "")
            company_obj = state.get(company_ref_id, {})
            company = company_obj.get("name") or company_obj.get("title") or ""
        location = val.get("location") or val.get("city") or "Switzerland"
        slug = val.get("slug") or val.get("id") or key.split(":")[-1]
        url = val.get("url") or val.get("canonicalUrl") or f"{_JOBS_URL}/{slug}"
        records.append({
            "_apollo_key": key,
            "title": title,
            "company_name": company,
            "location": str(location),
            "remote": bool(val.get("remote") or val.get("isRemote") or "remote" in str(location).lower()),
            "url": url,
            "external_id": str(slug),
            "_raw_apollo": val,
        })

    return records


class JoinUpChSource(BaseSource):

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

                # Try Apollo state first
                apollo_records = _extract_apollo_state(html)
                if apollo_records:
                    for r in apollo_records:
                        eid = r.get("external_id", "")
                        if eid and eid not in seen:
                            seen.add(eid)
                            records.append(r)
                    if len(apollo_records) < 5:
                        break
                    continue

                # Fallback: DOM cards
                soup = BeautifulSoup(html, "lxml")
                cards = (
                    soup.select("[class*='job-card']")
                    or soup.select("[class*='JobCard']")
                    or soup.select("[class*='job-listing']")
                    or soup.select("article.job")
                    or []
                )

                if not cards:
                    links = soup.find_all("a", href=re.compile(r"/job[s]?/\w"))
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
                    link = card.find("a", href=re.compile(r"/job"))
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
        # Apollo state path
        if "_apollo_key" in raw:
            return {
                "source": SOURCE_NAME,
                "external_id": raw.get("external_id", ""),
                "title": raw.get("title", ""),
                "company_name": raw.get("company_name", ""),
                "company_domain": None,
                "url": raw.get("url", ""),
                "location": raw.get("location", "Switzerland"),
                "remote": raw.get("remote", False),
                "salary_min": None,
                "salary_max": None,
                "salary_currency": None,
                "posting_language": self._detect_language(raw.get("title", "")),
                "date_posted": None,
                "date_found": date.today().isoformat(),
                "tags": [],
                "apply_url": None,
                "contact_email": None,
                "contact_name": None,
                "contact_phone": None,
                "raw_data": raw,
            }

        # DOM fallback path
        soup = BeautifulSoup(raw.get("_html", ""), "lxml")
        href = raw.get("_href", "")

        title_el = soup.find(["h2", "h3", "h4"]) or soup.find(class_=re.compile("title|position", re.I))
        title = title_el.get_text(strip=True) if title_el else ""

        company_el = soup.find(class_=re.compile("company|employer", re.I))
        company = company_el.get_text(strip=True) if company_el else ""

        location_el = soup.find(class_=re.compile("location|city|canton", re.I))
        location = location_el.get_text(strip=True) if location_el else "Switzerland"

        url = (_BASE_URL + href) if href.startswith("/") else href
        external_id = href.rstrip("/").split("/")[-1]
        remote = bool(re.search(r"remote|homeoffice", (location + title).lower()))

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
