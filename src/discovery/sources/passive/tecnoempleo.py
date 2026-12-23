"""Tecnoempleo — Spain's largest tech job board.

No RSS or public JSON API exists. Server-rendered HTML returns 200 OK.
Job URLs end with /rf-[hex]; the company link is `a.link-muted` (href `/<company>-trabajo`, older
cards `/re-[digits]`).
Location is in <span.d-block.d-lg-none><b>Location</b> (Modality) y otras - Date<br/>Salary</span>; a job listed under
the country alone has no <b>: "España - Date". The text before the date is kept as the site writes it ("Valencia
(Híbrido) y otras"). "y otras": the job is also in other provinces, named by its job page's "Otras Provincias" row
(kept in raw_data["detail"]["other_places"]) and listed after its place, "Valencia (hybrid) - Granada - Sevilla", so
the keep filter reads every one; until the page is read the place ends "y otras" and the list does not drop the job
by its first place.
The card's place and modality ("(Híbrido)", "(Presencial)"; a fully remote card shows "100% remoto" and no city)
and the title are read by `work_mode`: hybrid → tag "hybrid", "(hybrid)" after the place; remote → "(remote)" after
the place, or after the city of the job page loaded for the description (page_work_place, kept in
raw_data["detail"]) when the card names none, "Madrid (remote)"; then the countries the job page says applicants
must live in (applicantLocationRequirements), "Madrid (remote), Spain", read by the keep filter. The ad's text
decides one thing only: a remote job it puts at a set place all week is on-site, in that city, else "España"
(the text has its "%" and punctuation removed, so its other words are not read). Salary "48.000€ - 60.000€ b/a"
(yearly gross) → salary fields.
The job page is loaded on every run (DATE_FROM_DETAIL): its JSON-LD gives the description, the work place and its
datePosted; date_posted is the later of the card's date and the page's.
One search per profile keyword (?te=<keyword>), paged via &pagina=N until an empty page or the site's 404
past the last page; a search still going at limits.max_pages_per_source is reported (mark_page_limit_reached);
any other error answer stops that search only (run_search). A first page with no job card says why (empty_answer):
the site's own "no results" ("No hemos encontrado ofertas de empleo para <keyword>"), or a page with no job card box
(div.p-3.border.rounded; its search not fetched). The site has no check page.
A job found by several keywords is kept once.
The card (div.p-3.border.rounded) is kept whole in raw_data["card"], the job page's JobPosting in raw_data["job_page"].
No date filter: the site's only one, ?ult_24h=1, does not follow the cards' dates, and a search lists several
blocks each newest first, so every page is read; the fetch is complete when every search reached its last page.
"""

import re
import requests
from datetime import date

from bs4 import BeautifulSoup
from discovery.base import NO_JOB_LIST, BaseSource
from discovery.dates import date_value, page_work_place
from discovery.work_mode import work_mode

SOURCE_NAME = "tecnoempleo"
SOURCE_TIER = "experimental"
NEEDS_BROWSER = False

_SEARCH_URL = "https://www.tecnoempleo.com/ofertas-trabajo/"

_JOB_HREF_RE = re.compile(r"/rf-[0-9a-f]+$")
_COMPANY_HREF_RE = re.compile(r"/re-\d+$|-trabajo$")
_SALARY_RE = re.compile(r"[\d.]+\s*€(?:\s*-\s*[\d.]+\s*€)?\s*b/a")
_DATE_RE = re.compile(r"\d{2}/\d{2}/\d{4}")
_RF_ID_RE = re.compile(r"/rf-([0-9a-f]+)$")
_OTHERS_RE = re.compile(r"\s+y otras$")   # "<b>Barcelona</b> y otras": also in other provinces
_LIST_SPLIT_RE = re.compile(r",\s*|\s+y\s+")   # "Granada, Sevilla y Tarragona"
_DESCRIPTION_SELECTOR = "div.fs--16.text-gray-800"   # the ad text of a job page without a JSON-LD description
_NO_RESULTS = ("No hemos encontrado ofertas de empleo para",)   # "... para <span>zqxwvjkp</span>"
_JOB_LIST = ("p-3 border rounded",)   # the class of each job card box


class TecnoempleoSource(BaseSource):
    DATE_FROM_DETAIL = True        # the job page's datePosted can be later than the card's date
    DESCRIPTION_FROM_JSONLD = True
    KEEPS_JOB_PAGE = True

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
            what = f"'{keyword}'"
            found = self.run_search(what, lambda: self._search(what, keyword, seen_ids, records, read),
                                    jobs_of=lambda f: f, read=read)
            records += found or []
            if self.enough_jobs(records):
                break
        else:
            if not self.page_limit_reached:
                self.mark_fetch_complete()   # not when a search was not fetched (search_not_fetched)

        self._save_cache(records)   # not saved when a search was not fetched
        return records

    def _search(self, what: str, keyword: str, seen_ids: set[str], records: list[dict],
                found: list[dict]) -> list[dict]:
        """The new jobs of one keyword (the search `what`), read page by page into `found`, until an empty page,
        the site's 404 past the last page, or enough jobs with those of `records`; still going at the page limit:
        reported. A first page with no job card says why (empty_answer). Any other error answer (a 404 on page 1,
        403, 429, 5xx), a first page with no job list or a timeout raises."""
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
                if page == 1 and self.empty_answer(what, resp.text, no_results=_NO_RESULTS,
                                                   job_list=_JOB_LIST) == NO_JOB_LIST:
                    raise ValueError(NO_JOB_LIST)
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

                # Location, date and salary: <span.d-block.d-lg-none>, the place the text before the date (before
                # the salary when there is no date), as the site writes it
                location = ""
                date_str = None
                salary_text = None
                span = container.select_one("span.d-block.d-lg-none")
                if span:
                    span_text = span.get_text(" ", strip=True)
                    when = _DATE_RE.search(span_text)
                    sal = _SALARY_RE.search(span_text)
                    end = when or sal
                    location = (span_text[:end.start()] if end else span_text).strip(" -")
                    date_str = date_value(when.group(0)) if when else None
                    salary_text = sal.group(0) if sal else None

                found.append({
                    "external_id": external_id,
                    "title": title,
                    "company_name": company_name,
                    "url": href,  # already a full URL
                    "location": location,
                    "date_str": date_str,
                    "salary_text": salary_text,
                    "keyword": keyword,
                    "card": str(_card(a) or container),
                })

            if self.enough_jobs(records + found):
                break
        else:
            if not self.page_limit_reached:
                self.mark_page_limit_reached()
        return found

    def _load_job_page(self, url: str):
        """The job page, its work place and its other provinces kept for normalize."""
        resp = super()._load_job_page(url)
        if resp is not None:
            self._places[url] = page_work_place(resp.text)
            others = _other_places(resp.text)
            if others:
                self._places[url]["other_places"] = others
        return resp

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title", "")
        url = raw.get("url") or ""
        listed_elsewhere = bool(_OTHERS_RE.search(raw.get("location") or ""))
        card = _OTHERS_RE.sub("", raw.get("location") or "")
        place = card.split("(")[0].strip()   # "Barcelona (Híbrido)" → "Barcelona"
        salary_min, salary_max, salary_currency = self._parse_salary_range(raw.get("salary_text") or "")
        description = self._fetch_description(url, _DESCRIPTION_SELECTOR)
        mode = work_mode(title, card)
        if mode == "remote" and work_mode(title, description or "") == "onsite":
            mode = "onsite"
        # Read after the job page: kept from it now, else saved by an earlier run. Not while the keep filter
        # decides from the list (no job page then), so the decision is the same on every run.
        detail = None
        if not self._defer_details:
            detail = self._places[url] if url in self._places else (self._known_job(url) or {}).get("detail")
        city = (detail or {}).get("city") if work_mode(place, "") == "remote" else place   # "100% remoto": no city
        if mode == "remote":
            location = f"{city} (remote)" if city else card
        elif mode == "onsite":
            location = city or "España"
        else:
            location = f"{place} (hybrid)" if mode == "hybrid" else card
        if (detail or {}).get("other_places"):   # every place read by the keep filter
            location += " - " + " - ".join(detail["other_places"])
        elif listed_elsewhere:   # its other places not read yet: not judged by the first one
            location += " y otras"
        if mode == "remote" and (detail or {}).get("countries"):   # where applicants must live: read by the keep filter
            location += ", " + ", ".join(detail["countries"])
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": raw.get("company_name") or "",
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": mode == "remote",
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "es",
            "date_posted": max(filter(None, (raw.get("date_str"), self._detail_dates.get(url))), default=None),
            "date_found": date.today().isoformat(),
            "tags": ["remote"] if mode == "remote" else ["hybrid"] if mode == "hybrid" else [],
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": self._with_job_page({**raw, "detail": detail} if detail is not None else raw, url),
        }


def _card(a):
    """The job's card on the list page: the box (div.p-3.border.rounded) around its title link; None outside one."""
    return next((p for p in a.parents if p.name == "div" and {"p-3", "border", "rounded"} <= set(p.get("class") or [])),
                None)


def _other_places(html: str) -> list[str]:
    """The provinces of the job page's "Otras Provincias" row ("Granada, Sevilla y Tarragona" → its three names);
    [] without the row."""
    for label in BeautifulSoup(html, "lxml").select("li > span.d-inline-block"):
        value = label.parent.select_one("span.float-end")
        if label.get_text(strip=True) == "Otras Provincias" and value:
            return [p for p in _LIST_SPLIT_RE.split(value.get_text(" ", strip=True)) if p]
    return []
