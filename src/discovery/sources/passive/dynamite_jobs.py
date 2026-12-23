"""Dynamite Jobs — the site's own Algolia search index.

The listing page (`/remote-jobs`) asks `/api/jobs-search-key` for a search key (a POST with an empty
body; the answer: `key`, `indexName`, `expiresAt`, one hour later) and sends it in the headers of its
Algolia queries, to the application its search script names. The plugin does the same with plain
`requests`. Each hit carries everything: title, full description (`descriptionHTML`), company,
`publishedAt`, `salary` (`type` hourly / monthly / yearly), `locationSlugs` (regions and country
codes applicants may live in), `status` ("published" or "finished") and `flags`.

One search per keyword of the profile, sent as the site's search box sends its text
(`/remote-jobs?text=…`, chunk.MyJobsFilterButtons.*.js): `query` is the keyword, with
`disableExactOnAttributes: ["description"]` and `removeWordsIfNoResults: "lastWords"` (a keyword with
no job is searched again without its last words, by the index).
Filter: `flags.isCompanyHidden:-true`, `flags.isVisible:true` and `flags.isBlocked:false` (what the
site shows), then `status == "published"` in code — `status` is not filterable in the index, and the
listing page also mixes in finished jobs whose pages the site no longer serves. Hits with less than
`_MIN_DESCRIPTION` characters of description are skipped: they are the site's internal test
entries ("Pentest Probe Job", "ZZ Integration Test Job Host …").
A search returns at most 1,000 hits, 40 per page whatever `hitsPerPage` asks, so a keyword finding more
is searched again in two splits: jobs open to the US (`locationSlugs:US`) and all others
(`locationSlugs:-US`). All listings are remote.

Each search asks only for jobs since `fetch_since()` (first run: one month back) with a
`numericFilters` on `publishedAt`, so the fetch is complete once every keyword is read. Both the key
and the queries need a `Referer: https://dynamitejobs.com/` header.
"""

from datetime import date, datetime, timezone

import requests

from discovery.base import NO_JOB_LIST, BaseSource
from discovery.dates import date_value

SOURCE_NAME = "dynamite_jobs"
SOURCE_TIER = "experimental"

_BASE_URL = "https://dynamitejobs.com"
_KEY_URL = f"{_BASE_URL}/api/jobs-search-key"
_APP_ID = "49HKL9G3SB"  # the site's Algolia application, named in its search script (cdn.dynamitejobs.com/djassets/2026/chunk.JobsSearch.*.js)
_MAX_HITS = 1000  # the site's limit, algolia.com/doc/api-reference/api-parameters/hitsPerPage: max 1000
_VISIBLE = ["flags.isCompanyHidden:-true", "flags.isVisible:true", "flags.isBlocked:false"]
_SPLITS = [["locationSlugs:US"], ["locationSlugs:-US"]]
_MIN_DESCRIPTION = 20  # the site's own test entries, dynamitejobs.com/remote-jobs: under 20 characters of description
_SALARY_PERIOD = {"yearly": "year", "monthly": "month", "weekly": "week", "daily": "day", "hourly": "hour"}  # salary.type
# Region codes of `locationSlugs` whose name is not the code's own words, named as the site's location filter
# names them (cdn.dynamitejobs.com/djassets/2026/chunk.job-locations.*.js); any other region code is read as its
# words ("eastern-europe" → "Eastern Europe"), a country code as it is.
_REGIONS = {
    "latinamerica": "Latin America", "southamerica": "South America", "northamerica": "North America",
    "apac": "APAC", "western-asia": "Middle East", "australia": "Australia/New Zealand",
    "south-eastern-asia": "South-eastern Asia",
}
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
_HEADERS = {"User-Agent": _UA, "Referer": f"{_BASE_URL}/"}


class DynamiteJobsSource(BaseSource):

    def _search_key(self) -> tuple[str, str]:
        """The search key and index name the site gives its listing page."""
        with self.site_request(_KEY_URL):
            resp = requests.post(_KEY_URL, headers=_HEADERS, json={}, timeout=self.timeout_api)
        resp.raise_for_status()
        answer = resp.json()
        if not (answer.get("success") and answer.get("key") and answer.get("indexName")):
            raise RuntimeError(f"the site gave no search key ({answer.get('reason') or 'no reason given'})")
        return answer["key"], answer["indexName"]

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            api_key, index = self._search_key()
        except Exception as e:
            reason = f"error: could not read the search key, {str(e) or type(e).__name__}"
            print(f"  WARN [{SOURCE_NAME}]: {reason}")
            self.search_not_fetched("search key", reason)
            return []

        url = f"https://{_APP_ID.lower()}-dsn.algolia.net/1/indexes/*/queries"
        headers = {**_HEADERS, "X-Algolia-Application-Id": _APP_ID, "X-Algolia-API-Key": api_key,
                   "Content-Type": "application/json"}
        since_ms = int(datetime.combine(self.fetch_since(), datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000)
        records, seen = [], set()

        def search(keyword: str, split: list, read: list) -> list:
            """Every page of `keyword` in `split` (none, "locationSlugs:US" or "locationSlugs:-US"), its new
            kept jobs added to `read` and `records`; a keyword finding more than `_MAX_HITS` with no split is
            added to `too_many`, its hits not read; a request that fails or answers with no hit list is an
            error of this search; an empty hit list is named an empty data list."""
            name = " ".join([f"'{keyword}'"] + split)
            for page in range(self.max_pages):
                body = {"requests": [{"indexName": index, "query": keyword, "hitsPerPage": _MAX_HITS,
                                      "page": page, "facetFilters": _VISIBLE + split,
                                      "numericFilters": [f"publishedAt>={since_ms}"],
                                      "disableExactOnAttributes": ["description"],
                                      "removeWordsIfNoResults": "lastWords"}]}
                with self.site_request(url):
                    resp = requests.post(url, headers=headers, json=body, timeout=self.timeout_api)
                resp.raise_for_status()
                results = resp.json().get("results")
                result = results[0] if isinstance(results, list) and results and isinstance(results[0], dict) else {}
                # A search with no job: its answer's kind is said; one with no hit list is not fetched.
                if page == 0 and self.empty_answer(name, result, data_list=("hits",)) == NO_JOB_LIST:
                    raise ValueError(NO_JOB_LIST)
                if page == 0 and result.get("nbHits", 0) > _MAX_HITS:
                    if not split:
                        too_many.append(keyword)
                        return read
                    print(f"  WARN [{SOURCE_NAME} {name}]: {result['nbHits']} jobs, only the first "
                          f"{_MAX_HITS} can be read — split this search further")
                hits = [h for h in result.get("hits", []) if h.get("objectID") not in seen]
                for h in hits:
                    seen.add(h.get("objectID"))
                    text = h.get("description") or h.get("descriptionHTML") or ""
                    if h.get("status") == "published" and len(text.strip()) >= _MIN_DESCRIPTION:
                        read.append(h)
                        records.append(h)
                if self.enough_jobs(records) or not hits or page + 1 >= result.get("nbPages", 0):
                    break
            else:
                self.mark_page_limit_reached(name)
            return read

        # A keyword finding more than the site answers is searched again in each split.
        too_many: list = []
        searches = [(keyword, []) for keyword in profile.get("keywords", [])]
        while searches:
            keyword, split = searches.pop(0)
            if self.enough_jobs(records):
                break
            read: list = []
            self.run_search(" ".join([f"'{keyword}'"] + split),
                            lambda k=keyword, s=split, r=read: search(k, s, r), jobs_of=lambda f: f, read=read)
            if too_many:
                keyword = too_many.pop()
                searches = [(keyword, s) for s in _SPLITS] + searches

        self.mark_fetch_complete()
        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        company = raw.get("company") or {}
        slug = raw.get("slug") or raw.get("objectID", "")
        username = company.get("username") or ""
        url = f"{_BASE_URL}/company/{username}/remote-job/{slug}" if username else f"{_BASE_URL}/{raw.get('path', '')}"

        places = [s if len(s) == 2 else _REGIONS.get(s) or s.replace("-", " ").title()
                  for s in (raw.get("locationSlugs") or [])]
        location = ("Remote: " + ", ".join(places)) if places else "Remote"

        tags = []
        job_type = ((raw.get("type") or {}).get("name") or {}).get("display")
        if job_type:
            tags.append(job_type)
        sal = raw.get("salary") or {}
        salary_min, salary_max, salary_currency, salary_tag = self._salary_by_period(
            {"min": sal.get("from"), "max": sal.get("to"), "currency": sal.get("currency"),
             "unit": _SALARY_PERIOD.get(sal.get("type"), sal.get("type"))} if sal.get("public") else {})
        if salary_tag:
            tags.append(salary_tag)
        tags += [s.get("name") for s in (raw.get("skills") or []) if isinstance(s, dict) and s.get("name")]

        date_posted = date_value(raw.get("publishedAt"))
        title = raw.get("title", "")
        description = self._clean_description(raw.get("descriptionHTML") or raw.get("description") or "")

        return {
            "source": SOURCE_NAME,
            "external_id": slug,
            "title": title,
            "company_name": company.get("name", ""),
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": True,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "posting_language": self._detect_language(title + " " + (description or "")),
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
