"""Tecnoempleo — Spain's largest tech job board.

No RSS or public JSON API exists. Server-rendered HTML returns 200 OK.
Rewritten from RSS placeholder to BeautifulSoup scraper in E4.
Job URLs end with /rf-[hex]; company URLs end with /re-[digits].
Location is in <span.d-block.d-lg-none><b>Location</b> (Modality) - Date</span>.
Pagination via ?pagina=N.
"""

import json
import re
import time
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource

SOURCE_NAME = "tecnoempleo"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_SEARCH_URL = "https://www.tecnoempleo.com/ofertas-trabajo/"
_HEADERS = {"User-Agent": "scout-job-tool/1.0"}

_JOB_HREF_RE = re.compile(r"/rf-[0-9a-f]+$")
_COMPANY_HREF_RE = re.compile(r"/re-\d+$")
_DATE_RE = re.compile(r"(\d{2}/\d{2}/\d{4})")
_RF_ID_RE = re.compile(r"/rf-([0-9a-f]+)$")


def _parse_date(text: str) -> str | None:
    m = _DATE_RE.search(text)
    if not m:
        return None
    d, mo, y = m.group(1).split("/")
    return f"{y}-{mo}-{d}"


class TecnoempleoSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        scraper_delay = self.config.get("network", {}).get("scraper_delay_seconds", 2)
        records = []

        for page in range(1, self.max_pages + 1):
            url = _SEARCH_URL if page == 1 else f"{_SEARCH_URL}?pagina={page}"
            try:
                resp = requests.get(
                    url,
                    headers=_HEADERS,
                    timeout=self.timeout_scraper,
                )
            except requests.exceptions.Timeout:
                import logging
                logging.warning("tecnoempleo: timeout on page %d", page)
                break

            if resp.status_code in (403, 404):
                break
            resp.raise_for_status()

            soup = BeautifulSoup(resp.text, "lxml")
            job_anchors = soup.find_all("a", href=_JOB_HREF_RE)
            if not job_anchors:
                break

            for a in job_anchors:
                href = a.get("href", "")
                title = a.get_text(strip=True)
                if not title:
                    continue

                m = _RF_ID_RE.search(href)
                external_id = m.group(1) if m else href

                # Container: h3 parent div
                h3 = a.find_parent("h3")
                container = h3.parent if h3 else a.parent

                # Company: anchor ending with /re-NNN
                comp_a = container.find("a", href=_COMPANY_HREF_RE)
                company_name = comp_a.get_text(strip=True) if comp_a else ""

                # Location + date: in <span> containing <b> with location text
                location = ""
                date_str = None
                for span in container.find_all("span"):
                    b = span.find("b")
                    if b:
                        span_text = span.get_text(" ", strip=True)
                        location = b.get_text(strip=True)
                        # Append modality if present (text after the <b>)
                        rest = span_text[len(location):].strip()
                        if rest.startswith("("):
                            paren_end = rest.find(")")
                            if paren_end != -1:
                                modality = rest[:paren_end + 1]
                                location = f"{location} {modality}"
                        date_str = _parse_date(span_text)
                        break

                loc_lower = (location or "").lower()
                is_remote = any(
                    w in loc_lower
                    for w in ("remoto", "teletrabajo", "remote")
                )

                records.append({
                    "external_id": external_id,
                    "title": title,
                    "company_name": company_name,
                    "url": href,  # already a full URL
                    "location": location,
                    "remote": is_remote,
                    "date_str": date_str,
                })

            if page < self.max_pages:
                time.sleep(scraper_delay)

        self._save_cache(records)
        return records

    def _fetch_description_uncached(self, url: str, selector: str | None = None) -> str | None:
        """Each detail page embeds a schema.org JobPosting JSON block with the full description;
        the generic CSS selectors of the base class find nothing on this site."""
        try:
            resp = requests.get(url, headers={"User-Agent": "scout-job-tool/1.0"},
                                timeout=self.timeout_scraper)
            resp.raise_for_status()
            for tag in BeautifulSoup(resp.text, "lxml").find_all("script", type="application/ld+json"):
                try:
                    data = json.loads(tag.string or "")
                except ValueError:
                    continue
                for item in data if isinstance(data, list) else [data]:
                    if isinstance(item, dict) and item.get("@type") == "JobPosting" and item.get("description"):
                        return self._clean_description(item["description"])
        except Exception as exc:
            print(f"  WARN [tecnoempleo] description fetch failed for {url}: {exc}")
            return None
        # Pages without the JSON block hold the text in this container
        return super()._fetch_description_uncached(url, selector or "div.fs--16.text-gray-800")

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": raw.get("location") or "Spain",
            "remote": raw.get("remote", False),
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "es",
            "date_posted": raw.get("date_str"),
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
