"""Manfred — public REST API (no browser needed).

API: https://www.getmanfred.com/api/v2/public/offers?lang=ES&onlyActive=true&currency=%E2%82%AC
Returns a list of active offers. Spanish tech marketplace.
remote = remotePercentage == 100. Job URL: /ofertas-empleo/{id}/{slug} (every ad's language; /es/job-offers/ answers a 301
to it). The list's only date, updatedAt, is the offer's last change: the publication date is the job page's
JSON-LD datePosted (DATE_FROM_DETAIL).
`lang` is required (400 without it) and translates only Manfred's own labels ("Híbrido" / "Hybrid"):
every `lang` returns the same offers. The ad's own language is `offerLanguages`.
The answer is a plain JSON list (empty: `[]`); the site has no keyword search, no "no results" text and no
check page.
"""

import json
import urllib.request
from datetime import date

from discovery.base import NO_JOB_LIST, BaseSource

SOURCE_NAME = "manfred"
SOURCE_TIER = "experimental"
NEEDS_BROWSER = False

_BASE_URL = "https://www.getmanfred.com"
_API_URL = f"{_BASE_URL}/api/v2/public/offers?lang=ES&onlyActive=true&currency=%E2%82%AC"
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0",
    "Accept": "application/json",
}


class ManfredSource(BaseSource):
    DATE_FROM_DETAIL = True

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = self.run_search("list of offers", self._read_list)
        if records is None:   # its one search not fetched: no job at all
            raise RuntimeError(self.searches_not_fetched[-1]["reason"])

        self._save_cache(records)
        self.mark_fetch_complete()
        return records

    def _read_list(self) -> list:
        """Manfred's one search: every active offer, in one answer."""
        try:
            req = urllib.request.Request(_API_URL, headers=_HEADERS)
            with self.site_request(_API_URL), urllib.request.urlopen(req, timeout=self.timeout_api) as r:
                records = json.loads(r.read())
        except (OSError, ValueError) as e:   # HTTP, network, timeout; an answer that is not JSON
            raise RuntimeError(f"list of offers not read ({_API_URL}): {e}") from e
        # A list with no job: its answer's kind is said; an answer that is no list is not fetched.
        if self.empty_answer("list of offers", records, data_list=()) == NO_JOB_LIST:
            raise RuntimeError(f"list of offers not read ({_API_URL}): {NO_JOB_LIST}: {str(records)[:200]}")
        return records

    def normalize(self, raw: dict) -> dict:
        offer_id = raw.get("id")
        slug = raw.get("slug", "")
        position = raw.get("position", "")
        remote_pct = raw.get("remotePercentage", 0)
        remote = remote_pct == 100
        is_freelance = raw.get("isFreelance", False)

        # Location
        locations = raw.get("locations") or []
        location = ", ".join(str(loc) for loc in locations) if locations else ""
        if not location and remote:
            location = "Remote"

        # Company
        company = ""
        co = raw.get("company")
        if isinstance(co, dict):
            company = co.get("name", "") or ""
            company_domain = co.get("web", "") or None
        else:
            company_domain = None

        # URL
        url = f"{_BASE_URL}/ofertas-empleo/{offer_id}/{slug}" if offer_id and slug else ""

        # Salary
        sal_from = raw.get("salaryFrom") or 0
        sal_to = raw.get("salaryTo") or 0
        currency = raw.get("currency", "EUR") or "EUR"
        if currency == "€":
            currency = "EUR"
        salary_min = sal_from if sal_from and sal_from > 0 else None
        salary_max = sal_to if sal_to and sal_to > 0 else None

        # Language of the ad: Spanish for an ad in both, the version its page shows
        ad_langs = [str(lang).lower() for lang in raw.get("offerLanguages") or []]
        posting_language = "es" if "es" in ad_langs else (ad_langs[0] if ad_langs else None)

        extra_tags = []
        if raw.get("bonus"):
            extra_tags.append("bonus")
        if raw.get("equityInf") or raw.get("equitySup"):
            extra_tags.append("equity")

        # Date: the job page's publication date (read with its description), else the offer's last change
        description = self._fetch_description(url)
        date_posted = self._detail_dates.get(url) or (raw.get("updatedAt") or "")[:10] or None

        return {
            "source": SOURCE_NAME,
            "external_id": str(offer_id) if offer_id else slug,
            "title": position,
            "company_name": company,
            "company_domain": company_domain,
            "url": url,
            "location": location,
            "remote": remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": currency if (salary_min or salary_max) else None,
            "posting_language": posting_language,
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": (["freelance"] if is_freelance else []) + list(raw.get("highlights") or []) + extra_tags,
            "description": description,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
