"""SmartRecruiters ATS pattern — E1 unauthenticated JSON per company token.

Add tokens to config/settings.yaml under smartrecruiters.tokens or extend DEFAULT_TOKENS.

Each company is searched once per profile keyword (?q=<keyword>, the site's own full-text search
on title and location), paged with the site's own maximum per page (limit=100, its documented
ceiling) and offset on top, until offset reaches the site's totalFound or a page comes back short;
still going at limits.max_pages_per_source: reported (mark_page_limit_reached). A job matching
several keywords is kept once.

Each job's own answer (/postings/<id>) is loaded once, only for a kept job not saved yet, through the shared
`BaseSource._load_job_page` (R11 wait, 429 retry, no detail page during the keep/drop pass) and kept
whole in raw_data["detail"], reused on later runs.

Remote / hybrid / on-site comes from the ad's own words (title + description, `work_mode`), the
site's own location flags only when the ad says nothing: `remote` remote, `hybrid` hybrid (each job has
one location type, the postings list's `locationType` filter: Remote, Hybrid or On-site; never both
flags). A job the site flags remote whose ad names hybrid work or a split of office and home days, or a
job restricted to a country the site's location never names, is read from the ad (R9). A hybrid job is tagged "(hybrid)" on its location and
"hybrid" in its tags, kept like an on-site job (`BaseSource._matches_profile`). The location is
built from the site's own `fullLocation` (its country spelled out, "Barcelona, , Spain"), not its
bare lowercase code (`country`): the shared place code reads a two-letter code next to an
unresolved city as a US state, not a country, so the code alone never actually restricts a remote
job to its country. A remote job's applicant must live in that location (a DeliveryHero "Athens, , Greece"
posting: "Fluency in Greek"; "Vienna, Vienna, Austria": Foodora Austria GmbH): REMOTE_PLACE_IS_RESIDENCE.
"""

import requests
from datetime import date

from discovery.base import BaseSource
from discovery.work_mode import work_mode

SOURCE_NAME = "smartrecruiters"
SOURCE_TIER = "core"
NEEDS_BROWSER = False

_API_URL = "https://api.smartrecruiters.com/v1/companies/{token}/postings"
_DETAIL_URL = "https://api.smartrecruiters.com/v1/companies/{token}/postings/{posting_id}"
_PAGE_SIZE = 100   # developers.smartrecruiters.com/reference/getpostings-1: `limit`'s documented maximum

DEFAULT_TOKENS: dict[str, str] = {
    "DeliveryHero": "Glovo / Delivery Hero",
    "Wallbox": "Wallbox",
}


class SmartRecruitersSource(BaseSource):
    REMOTE_PLACE_IS_RESIDENCE = True   # the location is where the applicant must live, not just an office

    def __init__(self, config: dict):
        super().__init__(config)
        self._details: dict[str, dict] = {}   # job url → its detail endpoint's full answer, loaded this run

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("smartrecruiters", {}).get("tokens", {})
        return {**DEFAULT_TOKENS, **extra}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        # The site's "released after" filter takes a UTC time; jobs from the start of fetch_since()'s day
        released_after = f"{self.fetch_since().isoformat()}T00:00:00.000Z"
        keywords = profile.get("keywords") or []
        cut_short = False
        for token, company_name in self._tokens().items():
            seen_ids: set[str] = set()
            for keyword in keywords:
                read: list[dict] = []
                found = self.run_search(
                    f"'{keyword}' at {token}",
                    lambda token=token, company_name=company_name, keyword=keyword, seen_ids=seen_ids, read=read:
                        self._search(token, company_name, keyword, released_after, seen_ids, records, read),
                    jobs_of=lambda f: f, read=read,
                ) or []
                records += found
                if self.enough_jobs(records):
                    cut_short = True
                    break
            if cut_short:
                break

        if not cut_short and not self.page_limit_reached:
            self.mark_fetch_complete()   # every company/keyword pair was searched, every page read
        self._save_cache(records)
        return records

    def _search(self, token: str, company_name: str, keyword: str, released_after: str,
                seen_ids: set, records: list[dict], found: list[dict]) -> list[dict]:
        """One company's postings for one keyword, read page by page (the site's maximum per page,
        offset on top) into `found`: jobs not seen yet for this company, with their company name and
        token. Stops once offset reaches the site's totalFound, a page comes back short, or enough
        jobs with those of `records`; still going at the page limit: reported."""
        url = _API_URL.format(token=token)
        for page in range(1, self.max_pages + 1):
            offset = (page - 1) * _PAGE_SIZE
            params = {"releasedAfter": released_after, "q": keyword, "limit": _PAGE_SIZE, "offset": offset}
            with self.site_request(url):
                resp = requests.get(url, params=params, headers={"User-Agent": self.identify_as},
                                     timeout=self.timeout_api)
            resp.raise_for_status()
            data = resp.json()
            content = data.get("content", [])
            for job in content:
                if job["id"] in seen_ids:
                    continue
                seen_ids.add(job["id"])
                job["_company_name"] = company_name
                job["_token"] = token
                found.append(job)
            if self.enough_jobs(records + found):
                break
            if len(content) < _PAGE_SIZE or offset + len(content) >= data.get("totalFound", 0):
                break
        else:
            if not self.page_limit_reached:
                self.mark_page_limit_reached()
        return found

    def _detail_page_url(self, url: str) -> str:
        """The company's postings/<id> endpoint for a job's own `https://jobs.smartrecruiters.com/<token>/<id>`
        url, loaded through the shared `_load_job_page` (R11 wait, 429 retry, 404/410 drop)."""
        token, posting_id = url.rsplit("/", 2)[-2:]
        return _DETAIL_URL.format(token=token, posting_id=posting_id)

    def _job_detail(self, url: str) -> dict:
        """The detail endpoint's full answer for a job's own url: reused when saved on an earlier run, else
        loaded once through the shared
        `_load_job_page` (R11 wait, 429 retry, pause after repeated throttling); {} while the keep/drop
        pass only decides (`_defer_details`: no detail request yet) or the site keeps answering 429."""
        if self._defer_details:
            return {}
        known = (self._known_job(url) or {}).get("detail")
        if known:
            self._count_detail(url, reused=True)
            return known
        if url in self._details:
            return self._details[url]
        resp = self._load_job_page(url)
        detail = resp.json() if resp is not None else {}
        self._details[url] = detail
        return detail

    def normalize(self, raw: dict) -> dict:
        location = raw.get("location") or {}
        full = location.get("fullLocation") or ", ".join(filter(None, [location.get("city"), location.get("country")]))
        loc_str = ", ".join(p for p in full.split(", ") if p)
        title = raw.get("name", "")
        url = f"https://jobs.smartrecruiters.com/{raw.get('_token', '')}/{raw.get('id', '')}"

        detail = self._job_detail(url)
        sections = ((detail.get("jobAd") or {}).get("sections")) or {}
        description = self._clean_description(
            "\n\n".join(
                (sections.get(key) or {}).get("text", "")
                for key in ("jobDescription", "qualifications", "additionalInformation")
                if (sections.get(key) or {}).get("text")
            )
        )
        apply_url = detail.get("applyUrl")

        # The ad's own words win over the site's remote/hybrid flags (base.py: "Hybrid model" in the
        # ad of a job the site flags remote).
        mode = (work_mode(title, description, site_says_remote=bool(location.get("remote")))
                or ("hybrid" if location.get("hybrid") else None))
        if mode == "hybrid" and loc_str:
            loc_str += " (hybrid)"

        tags = [
            t for t in [
                (raw.get("industry") or {}).get("label"),
                (raw.get("function") or {}).get("label"),
                (raw.get("typeOfEmployment") or {}).get("label"),
                (raw.get("experienceLevel") or {}).get("label"),
                "hybrid" if mode == "hybrid" else None,
            ] if t
        ]

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": title,
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": url,
            "location": loc_str,
            "remote": mode == "remote",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": (raw.get("language") or {}).get("code") or self._detect_language(raw.get("name", "")),
            "date_posted": (raw.get("releasedDate") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": description,
            "apply_url": apply_url,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": {**raw, "detail": detail},
        }
