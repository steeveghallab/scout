"""indeed_es — JobSpy-based fetcher for Indeed Spain. No browser required.

One search per profile keyword, written in quotes so Indeed matches the words in the ad's text (a
job found by several keywords is kept once). Ads written only in Catalan are not matched by the
Spanish keywords. Per keyword: one search per profile city (Indeed answers with the city's whole
area, nearby towns included; the radius makes no difference) and, when the profile's `locations`
holds "Remote", one search with no place: all of Indeed Spain, where the remote jobs are, then the same
search on the Indeed site of each of the profile's `remote_countries` (places.py). The city searches'
Indeed country site is the one country of `countries` in config/sources.yaml. A country with no Indeed
site in JobSpy is printed and listed as not fetched. Indeed stops each search at 1,000 jobs.
Jobs of the last 72 hours (`hours_old=72`), remote or not. Work mode from the ad's own words
(`discovery/work_mode.py`) — full remote → `remote: True`; partial home office → tag "hybrid",
"(hybrid)" after the location, `remote: False`, kept like an on-site job; else Indeed's flag. The keep filter
keeps Barcelona, remote and hybrid jobs.
"""

import math
import re
from datetime import date
from urllib.parse import urlsplit

from discovery.base import BaseSource
from discovery.places import city_name, remote_country_codes
from discovery.work_mode import wants_remote, work_mode

SOURCE_NAME = "indeed_es"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_REMOTE_RE = re.compile(r"teletrabajo|remoto|remote|en\s+casa", re.I)


class IndeedEsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        from jobspy import scrape_jobs
        from jobspy.indeed import jobs_per_page

        keywords = profile.get("keywords") or []
        if not keywords:
            print(f"  WARN [{SOURCE_NAME}]: profile has no keywords — nothing searched")
            return []

        codes = self.config["sources"][SOURCE_NAME]["countries"]["value"]
        country = _indeed_country(codes[0]) if len(codes) == 1 else None
        if country is None:
            print(f"  WARN [{SOURCE_NAME}]: needs one Indeed country in config/sources.yaml countries, got {codes} — nothing searched")
            return []

        # One search per profile city (Indeed returns the city's whole area, nearby towns included)
        # and, when the profile takes remote jobs, one with no place: all of the country, then all of
        # each country of the profile's remote_countries.
        locations = profile.get("locations") or []
        searches = [(city_name(loc), country) for loc in locations if loc.lower() != "remote"]
        if wants_remote(profile):
            searches.append((None, country))
            for code in remote_country_codes(profile, self.config):
                other = _indeed_country(code)
                if other is None:
                    print(f"  WARN [{SOURCE_NAME}]: no Indeed site for {code} in JobSpy — its remote jobs are not searched")
                    self.search_not_fetched(f"remote jobs in {code}", "no Indeed site in JobSpy")
                elif other != country:
                    searches.append((None, other))

        raw_list = []
        seen = set()
        for keyword in keywords:
            for place, site in searches:
                try:
                    df = scrape_jobs(
                        site_name=["indeed"],
                        # In quotes Indeed matches the words in the ad's text; without quotes it
                        # returns only its own job category for those words (far fewer jobs).
                        search_term=f'"{keyword}"',
                        location=place,
                        country_indeed=site,
                        # Every page up to the page limit, at JobSpy's Indeed page size; no total cap
                        results_wanted=self.max_pages * jobs_per_page,
                        hours_old=72,
                    )
                except Exception as e:
                    where = place or f"all of {site}"
                    print(f"  WARN [{SOURCE_NAME}]: JobSpy error for '{keyword}' in {where} — {e}")
                    continue
                if len(df) >= self.max_pages * jobs_per_page and not self.page_limit_reached:
                    self.mark_page_limit_reached()   # JobSpy stopped at results_wanted: more jobs may exist
                for r in df.to_dict("records"):
                    rec = _sanitize(r)
                    key = rec.get("id") or rec.get("job_url")
                    if key in seen:
                        continue
                    seen.add(key)
                    raw_list.append(rec)

        self._save_cache(raw_list)
        return raw_list

    def normalize(self, raw: dict) -> dict:
        from jobspy.model import Location

        title = raw.get("title") or ""
        company = raw.get("company") or ""
        url = raw.get("job_url") or ""
        site = _indeed_site_of(url)
        # A job Indeed gives no place: the country of the Indeed site it was found on, as JobSpy writes it.
        location = raw.get("location") or (Location(country=site).display_location() if site else "")
        # Spanish only for a job of the Indeed site of config/sources.yaml countries; another Indeed
        # site's job has the language run() detects, or none.
        home = site is not None and site.indeed_domain_value[1] == str(self.config["sources"][SOURCE_NAME]["countries"]["value"][0]).upper()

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
            "posting_language": "es" if home else None,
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


def _indeed_country(code: str) -> str | None:
    """JobSpy's name of the Indeed site of a country code, matched to Indeed's own country code
    (ES → "spain", GB → "uk"); None when JobSpy has none."""
    from jobspy.model import Country

    names = {c.indeed_domain_value[1]: c.value[0].split(",")[0] for c in Country}
    return names.get(str(code).upper())


def _indeed_site_of(url: str):
    """JobSpy's Indeed site (a `Country`) of a job link, read from its host (be.indeed.com → BELGIUM,
    www.indeed.com → USA); None for an address that is no Indeed site of JobSpy."""
    from jobspy.model import Country

    host = urlsplit(url).hostname or ""
    if not host.endswith(".indeed.com"):
        return None
    sub = host.removesuffix(".indeed.com")
    return next((c for c in Country if c.indeed_domain_value[0] == sub and c.indeed_domain_value[1] != "WWW"), None)


def _sanitize(record: dict) -> dict:
    """Replace pandas NaN with None in a DataFrame record dict."""
    return {k: None if isinstance(v, float) and math.isnan(v) else v for k, v in record.items()}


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
    except TypeError:
        return None
