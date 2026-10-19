"""Working Nomads — the site's own search endpoint (Elasticsearch), public, no auth.

One search per profile keyword, sent as the site's search box sends it (`services/jobs.js` on
workingnomads.com, checked 2026-10-16): POST `/jobsapi/_search`, the keyword as a quoted phrase over
title, description and company, `min_score` 2, newest first; only jobs published since fetch_since()
(the site's `pub_date` range filter, as its own "posted" filter sends it).
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "working_nomads"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_SEARCH_URL = "https://www.workingnomads.com/jobsapi/_search"
_JOB_URL = "https://www.workingnomads.com/job/go/{}/"
_PAGE_SIZE = 50  # the site's own page size


def _phrase(keyword: str) -> str:
    """The keyword as the site's search box quotes it."""
    return '"' + keyword.strip().replace("\\", "\\\\").replace('"', '\\"') + '"'


class WorkingNomadsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = profile.get("keywords") or []
        if not keywords:
            print(f"  WARN [{SOURCE_NAME}]: profile has no keywords — nothing searched")
            return []

        # The site's date filter reads a bare day as its start in UTC: jobs from the start of fetch_since()'s day
        since = {"range": {"pub_date": {"gte": self.fetch_since().isoformat()}}}
        records, seen = [], set()
        enough = False

        def search(keyword, new):
            """One search: its new jobs, added to `new` page by page, every page until the site has no more
            (an empty page, or its total read), up to the page limit."""
            nonlocal enough
            new_ids = set()
            for page in range(self.max_pages):
                body = {
                    "track_total_hits": True,
                    "from": page * _PAGE_SIZE,
                    "size": _PAGE_SIZE,
                    "sort": [{"premium": {"order": "desc"}}, {"pub_date": {"order": "desc"}}],
                    "query": {"bool": {"must": {"query_string": {
                        "query": _phrase(keyword), "fields": ["title^2", "description", "company"]}},
                        "filter": [since]}},
                    "min_score": 2,
                }
                with self.site_request(_SEARCH_URL):
                    resp = requests.post(_SEARCH_URL, json=body, headers={"User-Agent": self.identify_as},
                                         timeout=self.timeout_api)
                resp.raise_for_status()
                hits = resp.json().get("hits", {})
                for hit in hits.get("hits", []):
                    rec = hit.get("_source") or {}
                    if rec.get("id") and rec["id"] not in seen and rec["id"] not in new_ids:
                        new_ids.add(rec["id"])
                        new.append(rec)
                total = (hits.get("total") or {}).get("value", 0)
                enough = self.enough_jobs(records + new)
                if enough or not hits.get("hits") or (page + 1) * _PAGE_SIZE >= total:
                    return new
            if not self.page_limit_reached:
                self.mark_page_limit_reached()
            return new

        for keyword in keywords:
            read = []
            found = self.run_search(f"'{keyword}'", lambda: search(keyword, read), jobs_of=lambda f: f, read=read)
            if found is None:   # stopped at its time limit: its jobs are dropped
                continue
            records += found
            seen.update(rec["id"] for rec in found)
            if enough:
                break

        self._save_cache(records)
        if not self.page_limit_reached:
            self.mark_fetch_complete()
        return records

    def normalize(self, raw: dict) -> dict:
        salary_min, salary_max, currency = self._parse_salary_range(raw.get("salary_range") or "")
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": raw.get("title", ""),
            "company_name": raw.get("company", ""),
            "company_domain": None,
            "url": _JOB_URL.format(raw.get("id", "")),
            "location": raw.get("location_base") or ", ".join(raw.get("locations") or []) or "Remote",
            "remote": True,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": currency,
            "posting_language": "en",
            "date_posted": (raw.get("pub_date") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []),
            "description": self._clean_description(raw.get("description", "")),
            "apply_url": raw.get("apply_url") or None,
            "contact_email": raw.get("apply_email") or None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
