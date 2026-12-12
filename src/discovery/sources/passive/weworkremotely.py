"""We Work Remotely — Remote jobs board.

One search per profile keyword, sent as the site's search box sends it: `/remote-jobs/search?term=<keyword>`.
The site lists every match on one page: `page=2` gives the same jobs again, so a search is one request.
Its hidden field `sort` keeps only the jobs of a past window ("Past 24 Hours", "Past Week", "Past 2 Weeks"), counted
in hours back from now: each search sends the smallest that reaches the last complete run's day
(pick_window), none when that day is older (first run: one month back).
Server-rendered HTML. Job cards are <li class="new-listing-container"> linking to /remote-jobs/<slug>; a paid ad
card has no such link and is skipped. The card is kept whole in raw_data["card"].

A card shows the title, company, headquarters, age ("17d"; "New" for today) and its tags: badges (Featured, Top
100), contract type, salary band ("$100,000 or more USD") and the places the job is open to ("🇨🇦 Canada",
"Anywhere in the World", "EMEA Only"). The job page's JSON-LD JobPosting holds the full ad: the description is read
from it, the JobPosting kept in raw_data["job_page"], and a card with no day ("New") gets the page's date. An ad put
on the list again keeps its first datePosted on its page; its card's age counts from the latest.

A search that answers an error (run_search) is printed and listed not fetched; the next keyword still runs, and the
fetch is neither complete nor cached. An answer with no job card says why (empty_answer): the site's own "no results"
("There aren't any jobs that match your search."), a page with no job card, or Cloudflare's check page (header
cf-mitigated: challenge, sent with a 403); the last two are listed not fetched.
"""

import re
from datetime import date

import requests
from bs4 import BeautifulSoup

from discovery.base import NO_JOB_LIST, BaseSource
from discovery.dates import relative_date

SOURCE_NAME = "weworkremotely"
SOURCE_TIER = "best_effort"
NEEDS_BROWSER = False

_BASE_URL = "https://weworkremotely.com"
_SEARCH_URL = "https://weworkremotely.com/remote-jobs/search"
_WINDOWS = {1: "Past 24 Hours", 7: "Past Week", 14: "Past 2 Weeks"}   # days → the site's `sort` choice
_FLAG = re.compile("[\U0001F1E6-\U0001F1FF]")   # the two letters of a flag emoji

_CHECK_PAGE = ("cf-mitigated: challenge",)   # Cloudflare's header on its check page
_NO_RESULTS = ("jobs that match your search",)   # "There aren&rsquo;t any jobs that match your search."
_JOB_LIST = ("new-listing-container",)   # the class of each job card


def _is_place(tag: str) -> bool:
    """A card tag naming where the job is open to: a country with its flag, a region ("EMEA Only"), or anywhere."""
    return bool(_FLAG.search(tag)) or tag.endswith(" Only") or tag == "Anywhere in the World"


class WeworkremotelySource(BaseSource):

    KEEPS_JOB_PAGE = True
    DESCRIPTION_FROM_JSONLD = True   # the JSON-LD holds the full ad

    @staticmethod
    def _read_cards(html: str) -> list[dict]:
        """One raw record per job card of a search page."""
        records = []
        for card in BeautifulSoup(html, "lxml").select("li.new-listing-container"):
            link = card.select_one("a.listing-link--unlocked[href^='/remote-jobs/']")
            if not link:   # a paid ad, not a job
                continue

            def text(selector):
                node = card.select_one(selector)
                return " ".join(node.get_text(" ", strip=True).split()) if node else ""

            hq = card.select_one(".new-listing__company-headquarters")
            url = _BASE_URL + link["href"]
            records.append({
                "id": url,
                "url": url,
                "title": text(".new-listing__header__title__text"),
                "company": text(".new-listing__company-name"),
                "headquarters": " ".join(hq.find_all(string=True, recursive=False)).strip() if hq else "",   # "HQ:" left out
                "age": text(".new-listing__header__icons__date"),
                "categories": [" ".join(p.get_text(" ", strip=True).split())
                               for p in card.select("p.new-listing__categories__category")],
                "card": str(card),
            })
        return records

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = profile.get("keywords") or []
        if not keywords:
            print(f"  WARN [{SOURCE_NAME}]: profile has no keywords — nothing searched")
            return []

        window = self.pick_window(_WINDOWS)   # R7: jobs since the last complete run
        since = {"sort": _WINDOWS[window]} if window else {}
        records, seen = [], set()

        def search(keyword: str) -> list:
            what = f"'{keyword}'"
            with self.site_request(_SEARCH_URL):
                resp = requests.get(_SEARCH_URL, params={"term": keyword, **since},
                                    headers={"User-Agent": self.identify_as}, timeout=self.timeout_scraper)
            mitigated = resp.headers.get("cf-mitigated")
            if mitigated and self.empty_answer(what, f"cf-mitigated: {mitigated}", refusal=_CHECK_PAGE):
                raise RuntimeError(f"HTTP {resp.status_code}, check page")
            resp.raise_for_status()
            cards = self._read_cards(resp.text)
            if not cards and self.empty_answer(what, resp.text, no_results=_NO_RESULTS,
                                               job_list=_JOB_LIST) == NO_JOB_LIST:
                raise ValueError(NO_JOB_LIST)
            found = []
            for record in cards:
                if record["url"] in seen:   # already found by an earlier keyword
                    continue
                seen.add(record["url"])
                found.append(record)
                records.append(record)
            return found

        for keyword in keywords:
            self.run_search(f"'{keyword}'", lambda k=keyword: search(k), jobs_of=lambda f: f)
            if self.enough_jobs(records):
                break

        self.mark_fetch_complete()
        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        places, tags, salary_text = [], [], ""
        for tag in raw.get("categories") or []:
            if _is_place(tag):
                places.append(_FLAG.sub("", tag).strip())
            elif self._parse_salary_range(tag)[2]:   # a pay band names its currency; "Top 100" is a badge
                salary_text = tag
            else:
                tags.append(tag)
        salary_min, salary_max, salary_currency = self._parse_salary_range(salary_text)
        if "or more" in salary_text:   # "$100,000 or more USD": a floor, no maximum
            salary_max = None
        url = raw.get("url", "")

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id") or url,
            "title": raw.get("title", ""),
            "company_name": raw.get("company", ""),
            "company_domain": None,
            "url": url,
            "location": "; ".join(places) or "Remote",
            "remote": True,   # We Work Remotely is a remote-only board
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "en",   # English-only board; run() detects the language from the ad when it has enough text
            "date_posted": relative_date(raw.get("age")),   # "17d"; "New" has no day: run() takes the job page's
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": self._fetch_description(url),
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": self._with_job_page(raw, url),
        }
