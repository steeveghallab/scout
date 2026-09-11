"""USAJobs — US federal government job board. Free API key required.

Register at https://developer.usajobs.gov to get an API key.
Set usajobs.api_key and usajobs.user_agent (your email) in config.yaml.

Auth: two required headers — Authorization-Key and User-Agent (must be your email).
Results are nested inside SearchResult.SearchResultItems[].MatchedObjectDescriptor.
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "usajobs"
SOURCE_TIER = "best_effort"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_SEARCH_URL = "https://data.usajobs.gov/api/search"
_PAGE_SIZE = 500  # USAJobs allows up to 500 results per page


class UsaJobsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        api_key = self.config.get("usajobs", {}).get("api_key", "")
        user_agent = self.config.get("usajobs", {}).get("user_agent", "")
        if not api_key or not user_agent:
            print("  SKIPPED [usajobs]: no api_key or user_agent — register at developer.usajobs.gov")
            return []

        headers = {
            "Authorization-Key": api_key,
            "User-Agent": user_agent,
            "Host": "data.usajobs.gov",
        }

        keywords = (profile.get("keywords") or [])[:3]
        keyword_str = " OR ".join(keywords)
        records: list[dict] = []

        for page in range(1, self.max_pages + 1):
            try:
                resp = requests.get(
                    _SEARCH_URL,
                    params={
                        "Keyword": keyword_str,
                        "ResultsPerPage": _PAGE_SIZE,
                        "Page": page,
                        "DatePosted": 60,  # jobs posted in last 60 days
                        "RemoteIndicator": "True",  # remote-eligible only
                    },
                    headers=headers,
                    timeout=self.timeout_api,
                    verify=False,
                )
                resp.raise_for_status()
                data = resp.json()
                search_result = data.get("SearchResult", {})
                items = search_result.get("SearchResultItems", [])
                if not items:
                    break
                records.extend(items)
                total = int(search_result.get("SearchResultCountAll", 0))
                if page * _PAGE_SIZE >= total:
                    break
            except requests.RequestException as exc:
                print(f"  WARN [usajobs p{page}]: {exc}")
                break

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        descriptor = raw.get("MatchedObjectDescriptor", {})
        user_area = descriptor.get("UserArea", {}).get("Details", {})

        title = descriptor.get("PositionTitle", "")
        org = descriptor.get("OrganizationName", descriptor.get("DepartmentName", ""))
        location_display = descriptor.get("PositionLocationDisplay", "")
        position_uri = descriptor.get("PositionURI", "")

        apply_uris = descriptor.get("ApplyURI") or []
        url = apply_uris[0] if apply_uris else position_uri

        # Salary from PositionRemuneration array
        salary_min = salary_max = None
        salary_currency = "USD"
        remuneration = descriptor.get("PositionRemuneration") or []
        if remuneration:
            r = remuneration[0]
            try:
                salary_min = float(r.get("MinimumRange", 0)) or None
                salary_max = float(r.get("MaximumRange", 0)) or None
            except (ValueError, TypeError):
                pass

        close_date = (descriptor.get("ApplicationCloseDate") or "")[:10] or None

        is_remote = "remote" in location_display.lower() or \
                    bool(descriptor.get("RemoteIndicator"))

        major_duties = user_area.get("MajorDuties") or []
        description_parts = [
            user_area.get("JobSummary"),
            "\n".join(major_duties) if major_duties else None,
            descriptor.get("QualificationSummary"),
        ]
        description = self._clean_description(
            "\n\n".join(p for p in description_parts if p)
        )

        agency_contacts = descriptor.get("AgencyContact") or user_area.get("AgencyContacts") or []
        contact = agency_contacts[0] if agency_contacts else {}

        return {
            "source": SOURCE_NAME,
            "external_id": descriptor.get("PositionID", ""),
            "title": title,
            "company_name": org,
            "company_domain": None,
            "url": url,
            "location": location_display,
            "remote": is_remote,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency if (salary_min or salary_max) else None,
            "posting_language": "en",  # USAJobs is always English
            "date_posted": close_date,  # USAJobs returns close date, not open date
            "date_found": date.today().isoformat(),
            "tags": [c.get("Name", "") for c in (descriptor.get("JobCategory") or []) if c.get("Name")],
            "description": description,
            "apply_url": apply_uris[0] if apply_uris else None,
            "contact_email": contact.get("ContactEmail"),  # TODO: verify field name when API key available
            "contact_name": contact.get("ContactName") or contact.get("Name"),
            "contact_phone": contact.get("ContactPhone") or contact.get("Phone"),
            "raw_data": raw,
        }
