"""Recruitee ATS pattern — each company's careers site (https://{token}.recruitee.com/, or the company's own domain
it redirects to) lists every offer in its page data; no token needed (the JSON API needs one from 10 February 2027).

Add tokens to config/settings.yaml under recruitee.tokens: {token: "Company Name"}
An offer's texts are in the site's language when the offer has it, else in the offer's own. Its date is only on its
job page (JSON-LD datePosted). An offer can have several work models at once (remote, hybrid, onSite): each is
offered. The ad's words decide (`work_mode`); when they say nothing, remote when it is offered, else hybrid; remote
offered with hybrid or on-site is tagged LOOSE_REMOTE. Its
location is every place of `locationIds`, joined by ";".
The job page's JSON-LD JobPosting is kept in raw_data["job_page"].
"""

import json
import requests
from bs4 import BeautifulSoup
from datetime import date

from discovery.base import NO_JOB_LIST, BaseSource
from discovery.work_mode import LOOSE_REMOTE, work_mode

SOURCE_NAME = "recruitee"
SOURCE_TIER = "core"
NEEDS_BROWSER = False

_CAREERS_URL = "https://{token}.recruitee.com/"

DEFAULT_TOKENS: dict[str, str] = {
    "holded": "Holded",
}


class RecruiteeSource(BaseSource):
    DATE_FROM_DETAIL = True   # publication date only on the job page (JSON-LD datePosted)
    KEEPS_JOB_PAGE = True

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("recruitee", {}).get("tokens", {})
        return {**DEFAULT_TOKENS, **extra}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        # A company whose list is not read is printed and listed as not fetched (run_search): the other
        # companies still run, and the fetch is neither reported complete nor cached.
        records = []
        cut_short = False
        for token, company_name in self._tokens().items():
            records += self.run_search(f"company {token}", lambda: self._offers(token, company_name)) or []
            if self.enough_jobs(records):
                cut_short = True   # max_jobs_per_source: the other companies were not read
                break

        if not cut_short:
            self.mark_fetch_complete()   # every company was read (not when one failed: search_not_fetched)
        self._save_cache(records)
        return records

    def _offers(self, token: str, company_name: str) -> list[dict]:
        """One company's search: every offer its careers page lists, with the page's places and departments."""
        url = _CAREERS_URL.format(token=token)
        with self.site_request(url):
            resp = requests.get(url, headers={"User-Agent": self.identify_as}, timeout=self.timeout_scraper)
        resp.raise_for_status()
        # html.parser: lxml finds no element at all in some careers pages (trustedshops.recruitee.com).
        app = BeautifulSoup(resp.text, "html.parser").find(attrs={"data-component": "PublicApp", "data-props": True})
        app = json.loads(app["data-props"]).get("appConfig") or {} if app else {}
        # A company with no job: its answer's kind is said; a page with no list of offers (an unknown token:
        # Recruitee's homepage) is not fetched. The site's "no open positions" texts are in every page.
        if self.empty_answer(f"company {token}", app, data_list=("offers",)) == NO_JOB_LIST:
            raise ValueError(NO_JOB_LIST)
        offers = app["offers"]
        site = app.get("site") or {}
        locations = {loc.get("id"): loc for loc in app.get("locations") or []}
        departments = {dep.get("id"): dep for dep in app.get("departments") or []}
        for job in offers:
            texts = job.get("translations") or {}
            job["_lang"] = site.get("primaryLangCode") if site.get("primaryLangCode") in texts else job.get(
                "primaryLangCode")
            job["_locations"] = [locations[i] for i in job.get("locationIds") or [] if i in locations]
            job["_department"] = departments.get(job.get("departmentId"))
            job["_url"] = f"https://{site.get('host')}/o/{job.get('slug')}"
            job["_mailbox_email"] = f"job.{job.get('guid')}@{site.get('subdomain')}.recruitee.com"
            job["_company_name"] = company_name
            job["_token"] = token
        return offers

    def normalize(self, raw: dict) -> dict:
        lang = raw.get("_lang")

        def in_lang(record: dict | None) -> dict:
            return ((record or {}).get("translations") or {}).get(lang) or {}

        text = in_lang(raw)
        url = raw.get("_url", "")
        self._fetch_description(url)   # loads the job page for its date; the ad is in the careers page
        salary = raw.get("salary") or {}
        salary_min, salary_max, salary_currency, salary_tag = self._salary_by_period(
            {**salary, "unit": salary.get("period")})
        description = self._clean_description(
            "\n\n".join(
                p for p in [text.get("descriptionHtml"), text.get("requirementsHtml")] if p
            ) or text.get("sharingDescription", "")
        )
        loose_remote = bool(raw.get("remote")) and bool(raw.get("hybrid") or raw.get("onSite"))
        mode = (work_mode(text.get("title", ""), description, site_says_remote=bool(raw.get("remote")))
                or ("hybrid" if raw.get("hybrid") else None))
        places = ([(in_lang(p).get("city"), in_lang(p).get("country")) for p in raw.get("_locations") or []]
                  or [(raw.get("city"), text.get("country"))])
        location = "; ".join(dict.fromkeys(p for p in (", ".join(filter(None, p)) for p in places) if p))
        if location and mode == "hybrid":
            location += " (hybrid)"
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("externalId") or ""),   # the offer's id in Recruitee (its page's own is "id")
            "title": text.get("title", ""),
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": mode == "remote",
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(text.get("title", "")),
            "date_posted": self._detail_dates.get(url),
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []) + [
                t for t in [
                    in_lang(raw.get("_department")).get("name"),
                    raw.get("employmentType"),
                    raw.get("experience"),
                    raw.get("category"),
                    "hybrid" if mode == "hybrid" else None,
                    LOOSE_REMOTE if loose_remote else None,
                    salary_tag,
                ] if t
            ],
            "description": description,
            "apply_url": f"{url}/c/new" if url else None,
            "contact_email": raw.get("_mailbox_email"),
            "contact_name": None,
            "contact_phone": None,
            "raw_data": self._with_job_page(raw, url),
        }
