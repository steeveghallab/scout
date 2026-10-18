"""indeed_fr — JobSpy-based fetcher for Indeed France. No browser required.

One search per profile keyword, written in quotes (a job found by several keywords is kept once).
Remote jobs only (`is_remote=True`), no date limit: JobSpy drops `is_remote` for Indeed whenever
`hours_old` is set, and French on-site jobs are all dropped by the keep filter anyway.
Indeed's remote flag includes hybrid jobs: work mode from the ad's own words
(`discovery/work_mode.py`) — full remote → `remote: True`; partial home office → tag "hybrid",
"(hybrid)" after the location, `remote: False`, still kept; else Indeed's flag.
"""

import math
import re
from datetime import date

from discovery.base import BaseSource
from discovery.work_mode import keep_hybrid, work_mode

SOURCE_NAME = "indeed_fr"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_REMOTE_RE = re.compile(r"t[ée]l[ée]travail|t[ée]l[ée]work|remote|[àa]\s+distance", re.I)


class IndeedFrSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        from jobspy import scrape_jobs

        keywords = profile.get("keywords") or []
        if not keywords:
            print(f"  WARN [{SOURCE_NAME}]: profile has no keywords — nothing searched")
            return []

        seen = set()

        def search(keyword: str) -> list[dict]:
            """The jobs of one keyword not found by an earlier one."""
            df = scrape_jobs(
                site_name=["indeed"],
                search_term=f'"{keyword}"',
                location="France",
                country_indeed="FRANCE",
                results_wanted=self.max_pages * 15,
                is_remote=True,
            )
            new = []
            for r in df.to_dict("records"):
                rec = _sanitize(r)
                key = rec.get("id") or rec.get("job_url")
                if key not in seen:
                    seen.add(key)
                    new.append(rec)
            return new

        raw_list = []
        for keyword in keywords:
            # A search that fails is printed and listed as not fetched (run_search); the next one runs.
            found = self.run_search(f"'{keyword}'", lambda: search(keyword), jobs_of=lambda f: f)
            if found is not None:
                raw_list += found

        self._save_cache(raw_list)   # not saved when a search was not fetched
        return raw_list

    def _matches_profile(self, normalized: dict, profile: dict) -> bool:
        """Also keep hybrid jobs (partial home office): not remote, kept on purpose."""
        return super()._matches_profile(normalized, profile) or keep_hybrid(normalized, profile)

    def normalize(self, raw: dict) -> dict:
        title = raw.get("title") or ""
        company = raw.get("company") or ""
        location = raw.get("location") or "France"
        url = raw.get("job_url") or ""

        salary_min = raw.get("min_amount")
        salary_max = raw.get("max_amount")
        salary_currency = raw.get("currency") or None
        interval = raw.get("interval") or ""
        if salary_min is not None and interval:
            salary_min, salary_max = _annualize(salary_min, salary_max, interval)

        date_posted = _parse_date(raw.get("date_posted"))

        desc_raw = raw.get("description") or ""
        description = self._clean_description(desc_raw) if desc_raw else self._fetch_description(url)

        contact_email = _first_email(raw.get("emails"))

        site_says_remote = bool(raw.get("is_remote")) or bool(_REMOTE_RE.search(location))
        mode = work_mode(title, desc_raw, site_says_remote)
        remote = mode == "remote"
        if mode == "hybrid":
            location += " (hybrid)"

        return {
            "source": SOURCE_NAME,
            "external_id": url,
            "title": title,
            "company_name": company,
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": "fr",
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": [mode] if mode else [],
            "description": description,
            "apply_url": url,
            "contact_email": contact_email,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }


def _sanitize(record: dict) -> dict:
    """Replace pandas NaN with None in a DataFrame record dict."""
    out = {}
    for k, v in record.items():
        try:
            out[k] = None if (isinstance(v, float) and math.isnan(v)) else v
        except (TypeError, ValueError):
            out[k] = v
    return out


def _annualize(salary_min, salary_max, interval: str):
    interval_l = interval.lower()
    if "hour" in interval_l:
        factor = 2080
    elif "month" in interval_l:
        factor = 12
    elif "week" in interval_l:
        factor = 52
    else:
        return salary_min, salary_max
    new_min = int(salary_min * factor) if salary_min is not None else None
    new_max = int(salary_max * factor) if salary_max is not None else None
    return new_min, new_max


def _parse_date(dp) -> str | None:
    if dp is None:
        return None
    try:
        return dp.isoformat()[:10]
    except AttributeError:
        s = str(dp)[:10]
        return s if len(s) == 10 else None


def _first_email(emails) -> str | None:
    if not emails:
        return None
    try:
        lst = list(emails)
        return lst[0] if lst else None
    except (TypeError, StopIteration):
        return None
