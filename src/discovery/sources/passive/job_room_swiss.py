"""Swiss Job Room (arbeit.swiss / job-room.ch) — Switzerland's official public job bank.

Previously SKIPPED: the official job-room.ch REST API requires SECO approval, and the site
itself is an Angular SPA with no API URLs visible in its static JS bundles. Re-investigated
2026-09-15 by intercepting the SPA's own network traffic with Playwright (one-time research,
not a runtime dependency) — the SPA calls an undocumented but fully public endpoint with no
auth, no cookie, no key required:

    POST https://www.job-room.ch/jobadservice/api/jobAdvertisements/_search?page=N&size=M&sort=date_desc
    body: {"workloadPercentageMin":10,"workloadPercentageMax":100,"permanent":null,
           "companyName":null,"onlineSince":60,"displayRestricted":false,
           "professionCodes":[],"keywords":[<free text>],"communalCodes":[],"cantonCodes":[]}

Response is a plain JSON list of {"jobAdvertisement": {...}, "favouriteItem": ...}. Total match
count comes back in the `X-Total-Count` response header. No salary data is exposed.
"""

import html
import re
from datetime import date
from urllib.parse import urlparse

import requests

from discovery.base import BaseSource

SOURCE_NAME = "job_room_swiss"
SOURCE_TIER = "best_effort"
NEEDS_BROWSER = False

_SEARCH_URL = "https://www.job-room.ch/jobadservice/api/jobAdvertisements/_search"
_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
}
_REMOTE_HINTS = (
    "remote", "home office", "homeoffice", "télétravail", "teletravail",
    "heimarbeit", "lavoro da remoto", "smart working",
)


class JobRoomSwissSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        keywords = (profile.get("keywords") or [])[:5] or ["product manager"]
        page_size = self.config["job_room_swiss"]["page_size"]
        by_id: dict[str, dict] = {}

        enough = False
        for keyword in keywords:
            if enough:
                break
            for page in range(self.max_pages):
                payload = {
                    "workloadPercentageMin": 10,
                    "workloadPercentageMax": 100,
                    "permanent": None,
                    "companyName": None,
                    "onlineSince": 60,
                    "displayRestricted": False,
                    "professionCodes": [],
                    "keywords": [keyword],
                    "communalCodes": [],
                    "cantonCodes": [],
                }
                try:
                    resp = requests.post(
                        _SEARCH_URL,
                        params={"page": page, "size": page_size, "sort": "date_desc"},
                        json=payload,
                        headers={"User-Agent": self.identify_as, **_HEADERS},
                        timeout=self.timeout_api,
                    )
                    resp.raise_for_status()
                    items = resp.json()
                except requests.RequestException as exc:
                    print(f"  WARN [job_room_swiss]: keyword={keyword!r} page={page}: {exc}")
                    break

                if not items:
                    break
                for item in items:
                    job_id = (item.get("jobAdvertisement") or {}).get("id")
                    if job_id:
                        by_id[job_id] = item
                enough = self.enough_jobs(list(by_id.values()))
                if enough or len(items) < page_size:
                    break

        records = list(by_id.values())
        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        ja = raw.get("jobAdvertisement", {})
        jc = ja.get("jobContent", {})
        descs = jc.get("jobDescriptions") or [{}]
        desc0 = descs[0]

        title = self._strip_markup(desc0.get("title", ""))
        description = self._clean_description(self._strip_markup(desc0.get("description", "")))

        company = jc.get("company") or {}
        company_name = company.get("name", "")
        company_domain = None
        website = company.get("website")
        if website:
            netloc = urlparse(website if "://" in website else f"//{website}").netloc
            company_domain = (netloc or website).replace("www.", "") or None

        loc = jc.get("location") or {}
        location_str = ", ".join(p for p in [loc.get("city"), loc.get("cantonCode")] if p)

        haystack = f"{title} {description or ''}".lower()
        is_remote = any(hint in haystack for hint in _REMOTE_HINTS)

        employment = jc.get("employment") or {}
        tags = []
        if employment.get("permanent") is True:
            tags.append("permanent")
        elif employment.get("permanent") is False:
            tags.append("temporary")
        wmin, wmax = employment.get("workloadPercentageMin"), employment.get("workloadPercentageMax")
        if wmin is not None and wmax is not None:
            tags.append(f"{wmin}-{wmax}%")

        apply_channel = jc.get("applyChannel") or {}
        apply_url = self._absolute_url(apply_channel.get("formUrl") or jc.get("externalUrl"))

        date_posted = ((ja.get("publication") or {}).get("startDate")) or None

        # The API's own languageIsoCode covers Switzerland's 4 languages (en/fr/de/it), but
        # this project's posting_language schema only distinguishes en/fr/es elsewhere — and
        # the tag has been observed not matching the actual text (e.g. "de" on English body
        # copy). Detect from content instead of trusting the tag, for consistency with every
        # other plugin.
        posting_language = self._detect_language(f"{title} {description or ''}")

        return {
            "source": SOURCE_NAME,
            "external_id": ja.get("id", ""),
            "title": title,
            "company_name": company_name,
            "company_domain": company_domain,
            "url": apply_url or "",
            "location": location_str,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,  # job-room.ch does not expose salary data
            "posting_language": posting_language,
            "date_posted": date_posted,
            "date_found": date.today().isoformat(),
            "tags": tags,
            "description": description,
            "apply_url": apply_url,
            "contact_email": apply_channel.get("emailAddress"),
            "contact_name": None,
            "contact_phone": apply_channel.get("phoneNumber"),
            "raw_data": raw,
        }

    @staticmethod
    def _strip_markup(text: str) -> str:
        if not text:
            return ""
        text = html.unescape(text)
        text = re.sub(r"</?em>", "", text)
        text = text.replace("\\&", "&").replace("\\-", "-")
        return text.strip()

    @staticmethod
    def _absolute_url(url: str | None) -> str | None:
        if not url:
            return None
        return url if url.startswith("http") else f"https://{url}"
