"""The site software SwissDevJobs and GermanTechJobs share (DevJobs): same listing, job cards and job pages.
A change here changes both; each plugin keeps its addresses, its paging and its own values.

A rendered listing holds an LD+JSON ItemList (the job urls) and the job cards (`_job_cards`, `_read_card`).
The ad and its dates come from the job page's `window.__detailedJob`.
"""

import json
import re
from datetime import date

import requests
from bs4 import BeautifulSoup

from discovery.base import BaseSource
from discovery.dates import date_value, page_posted_date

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


_JOB_LINK_RE = re.compile(r"/jobs/[^/]+$")         # a job's page
_SKILL_LINK_RE = re.compile(r"/jobs/[^/]+/all$")   # a skill tag of a card


def _job_cards(soup: BeautifulSoup, base_url: str) -> dict[str, str]:
    """{job url: card html} of a rendered listing. Each card is an <article>; its job url is the first
    job link (the logo of a highlighted card links to the company page instead)."""
    cards = {}
    wrapper = soup.select_one("div#job-postings-inner-wrapper")
    for card in wrapper.find_all("article") if wrapper else []:
        a = card.find("a", href=_JOB_LINK_RE)
        if a:
            href = a["href"]
            cards[(base_url + href) if href.startswith("/") else href] = str(card)
    return cards


def _is_remote_mark(text: str) -> bool:
    """The "+ Remote (CH)" mark after a card's address."""
    return text.startswith("+") and "remote" in text.lower()


def _read_card(html: str) -> dict:
    """Title, company, salary text, place, remote mark and skill tags of a job card."""
    soup = BeautifulSoup(html, "lxml")
    title = next((a.get_text(strip=True) for a in soup.find_all("a", href=_JOB_LINK_RE)
                  if a.get_text(strip=True)), "")
    salary = soup.select_one('[class*="text-salary"]')
    company = soup.select_one(".icon-building")
    place = soup.select_one(".icon-map-marker")
    place_texts = list(place.parent.stripped_strings) if place else []
    return {
        "title": title,
        "company": company.parent.get_text(strip=True) if company else "",
        "salary": salary.get_text(strip=True) if salary else "",
        "location": " ".join(t for t in place_texts if not _is_remote_mark(t)),
        "remote": any(_is_remote_mark(t) for t in place_texts),
        "tags": [a.get_text(strip=True) for a in soup.find_all("a", href=_SKILL_LINK_RE)],
    }


def listing_records(html: str, base_url: str, seen: set[str], **extra) -> list[dict]:
    """The jobs of a rendered listing not in `seen` (added to it), each with its url, `extra` and its card's html."""
    soup = BeautifulSoup(html, "lxml")
    records = []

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
                    records.append({"_url": job_url, **extra})
        except Exception:
            continue

    # Match LD+JSON urls to the rendered cards
    card_map = _job_cards(soup, base_url)
    if not records:
        for full, html_str in card_map.items():
            if full not in seen:
                seen.add(full)
                records.append({"_url": full, "_html": html_str, **extra})
    else:
        for r in records:
            if r["_url"] in card_map:
                r["_html"] = card_map[r["_url"]]
    return records


class DevJobs(BaseSource):
    # Set by each plugin
    COUNTRY: str
    REMOTE_RE: re.Pattern   # a remote job, from its title and url
    POSTING_LANGUAGE: str | None = None   # None: detected from the title

    DATE_FROM_DETAIL = True
    # window.__detailedJob on the job page: activeFrom = the day the ad was last put online (a job
    # re-published because it is still open counts from then); createdAt = first created.
    DETAIL_DATE_FIELDS = ("activeFrom", "createdAt")

    def _fetch_description_uncached(self, url: str, selector: str | None = None) -> str | None:
        """The job page's ad comes from its window.__detailedJob data, not its (empty) HTML.
        `_fetch_description()` around it still reuses saved descriptions."""
        self._count_detail(url, reused=False)
        try:
            resp = requests.get(url, headers={"User-Agent": _UA}, timeout=self.timeout_scraper)
            resp.raise_for_status()
            html = resp.content.decode("utf-8", errors="replace")
        except requests.RequestException as exc:
            print(f"  WARN [{self.SOURCE_NAME}] job page failed for {url}: {exc}")
            return None
        posted = page_posted_date(html, self.DETAIL_DATE_FIELDS)
        if posted:
            self._detail_dates[url] = posted
        if _is_republished(_detailed_job(html)):
            self._republished.add(url)
        return _detailed_job_text(html)

    def normalize(self, raw: dict) -> dict:
        job_url = raw.get("_url", "")
        slug = job_url.rstrip("/").split("/")[-1]
        html = raw.get("_html", "")

        title = ""
        company = ""
        location = self.COUNTRY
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
        remote = remote or bool(self.REMOTE_RE.search((title + slug).lower()))
        if remote and location == self.COUNTRY:
            location = f"Remote, {self.COUNTRY}"

        return {
            "source": self.SOURCE_NAME,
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
            "posting_language": self.POSTING_LANGUAGE or self._detect_language(title),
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
