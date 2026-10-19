"""Tecnoempleo — Spain's largest tech job board.

No RSS or public JSON API exists. Server-rendered HTML returns 200 OK.
Rewritten from RSS placeholder to BeautifulSoup scraper in E4.
Job URLs end with /rf-[hex]; the company link is `a.link-muted` (href `/<company>-trabajo`, older
cards `/re-[digits]`).
Location is in <span.d-block.d-lg-none><b>Location</b> (Modality) - Date<br/>Salary</span>.
Modality "(100% remoto)" → remote; "(Híbrido)" → tag "hybrid", "(hybrid)" after the location, kept
(`discovery/work_mode.keep_hybrid`); "(Presencial)" → on-site. Salary "48.000€ - 60.000€ b/a"
(yearly gross) → salary fields. A fully remote card shows "100% remoto" and no city: the city comes from the
job page loaded for the description (page_work_place, kept in raw_data["detail"]), "Madrid (remote)".
One search per profile keyword (?te=<keyword>), paged via &pagina=N until an empty page or the site's 404
past the last page; a search still going at limits.max_pages_per_source is reported (mark_page_limit_reached);
any other error answer stops that search only (run_search).
A job found by several keywords is kept once.
No date filter: the site's only one, ?ult_24h=1, does not follow the cards' dates, and a search lists several
blocks each newest first, so every page is read; the fetch is complete when every search reached its last page.
"""

import json
import re
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import BaseSource
from discovery.dates import page_work_place
from discovery.work_mode import keep_hybrid

SOURCE_NAME = "tecnoempleo"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_SEARCH_URL = "https://www.tecnoempleo.com/ofertas-trabajo/"

_JOB_HREF_RE = re.compile(r"/rf-[0-9a-f]+$")
_COMPANY_HREF_RE = re.compile(r"/re-\d+$|-trabajo$")
_SALARY_RE = re.compile(r"[\d.]+\s*€(?:\s*-\s*[\d.]+\s*€)?\s*b/a")
_DATE_RE = re.compile(r"(\d{2}/\d{2}/\d{4})")
_RF_ID_RE = re.compile(r"/rf-([0-9a-f]+)$")
_REMOTE_ONLY_RE = re.compile(r"(?:100\s*%\s*)?(?:remoto|teletrabajo|remote)", re.I)   # a list place with no city


def _parse_date(text: str) -> str | None:
    m = _DATE_RE.search(text)
    if not m:
        return None
    d, mo, y = m.group(1).split("/")
    return f"{y}-{mo}-{d}"


class TecnoempleoSource(BaseSource):

    def __init__(self, config: dict):
        super().__init__(config)
        self._places: dict[str, dict] = {}   # url → its job page's work place (page_work_place)

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = [k.strip() for k in (profile.get("keywords") or []) if k.strip()]
        records = []
        seen_ids: set[str] = set()
        # One keyword is one search (run_search): a failed request is printed and the keyword listed as not
        # fetched, the jobs of its pages read kept; the next keyword still runs, and nothing is cached.
        for keyword in keywords:
            read: list[dict] = []
            found = self.run_search(f"'{keyword}'", lambda: self._search(keyword, seen_ids, records, read),
                                    jobs_of=lambda f: f, read=read)
            records += found or []
            if self.enough_jobs(records):
                break
        else:
            if not self.page_limit_reached:
                self.mark_fetch_complete()   # not when a search was not fetched (search_not_fetched)

        self._save_cache(records)   # not saved when a search was not fetched
        return records

    def _search(self, keyword: str, seen_ids: set[str], records: list[dict], found: list[dict]) -> list[dict]:
        """The new jobs of one keyword, read page by page into `found`, until an empty page, the site's 404
        past the last page, or enough jobs with those of `records`; still going at the page limit: reported.
        Any other error answer (a 404 on page 1, 403, 429, 5xx) or a timeout raises."""
        for page in range(1, self.max_pages + 1):
            params = {"te": keyword}
            if page > 1:
                params["pagina"] = page
            with self.site_request(_SEARCH_URL):
                resp = requests.get(_SEARCH_URL, params=params, headers={"User-Agent": self.identify_as},
                                    timeout=self.timeout_scraper)
            if resp.status_code == 404 and page > 1:   # past the last page the site answers 404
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
                if external_id in seen_ids:
                    continue
                seen_ids.add(external_id)

                # Container: h3 parent div
                h3 = a.find_parent("h3")
                container = h3.parent if h3 else a.parent

                # Company: a.link-muted to /<company>-trabajo (older cards: /re-NNN)
                comp_a = container.find("a", href=_COMPANY_HREF_RE)
                company_name = comp_a.get_text(strip=True) if comp_a else ""

                # Location + date: in <span> containing <b> with location text
                location = ""
                date_str = None
                salary_text = None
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
                        sal = _SALARY_RE.search(span_text)
                        salary_text = sal.group(0) if sal else None
                        break

                loc_lower = (location or "").lower()
                is_remote = any(
                    w in loc_lower
                    for w in ("remoto", "teletrabajo", "remote")
                )

                found.append({
                    "external_id": external_id,
                    "title": title,
                    "company_name": company_name,
                    "url": href,  # already a full URL
                    "location": location,
                    "remote": is_remote,
                    "date_str": date_str,
                    "salary_text": salary_text,
                    "keyword": keyword,
                })

            if self.enough_jobs(records + found):
                break
        else:
            if not self.page_limit_reached:
                self.mark_page_limit_reached()
        return found

    def _fetch_description_uncached(self, url: str, selector: str | None = None) -> str | None:
        """Each detail page embeds a schema.org JobPosting JSON block with the full description;
        the generic CSS selectors of the base class find nothing on this site."""
        try:
            resp = requests.get(url, headers={"User-Agent": self.identify_as},
                                timeout=self.timeout_scraper)
            resp.raise_for_status()
            self._places[url] = page_work_place(resp.text)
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

    def _known_description(self, url: str) -> str | None:
        """A description saved by an earlier run is reused only with the work place saved from its job page
        (raw_data["detail"]): a job saved without it has its page loaded once more."""
        known = self._known_job(url) or {}
        return (known.get("description") or None) if known.get("detail") is not None else None

    def _matches_profile(self, normalized: dict, profile: dict) -> bool:
        """Also keep hybrid jobs (partial home office): not remote, kept on purpose."""
        return super()._matches_profile(normalized, profile) or keep_hybrid(normalized, profile)

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""
        location = raw.get("location") or "Spain"
        hybrid = not raw.get("remote") and bool(re.search(r"h[íi]brido", location, re.I))
        tags = ["remote"] if raw.get("remote") else ["hybrid"] if hybrid else []
        if hybrid:
            location = re.sub(r"\s*\(h[íi]brido\)", "", location, flags=re.I) + " (hybrid)"
        salary_min, salary_max, salary_currency = self._parse_salary_range(raw.get("salary_text") or "")
        description = self._fetch_description(url)
        # Read after the job page: kept from it now, else saved by an earlier run. Not while the keep filter
        # decides from the list (no job page then), so the decision is the same on every run.
        detail = None
        if not self._defer_details:
            detail = self._places[url] if url in self._places else (self._known_job(url) or {}).get("detail")
        if raw.get("remote") and _REMOTE_ONLY_RE.fullmatch(location) and (detail or {}).get("city"):
            location = f"{detail['city']} (remote)"
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": raw.get("remote", False),
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "es",
            "date_posted": raw.get("date_str"),
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": {**raw, "detail": detail} if detail is not None else raw,
        }
