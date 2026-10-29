"""SmartRecruiters ATS pattern — E1 unauthenticated JSON per company token.

Add tokens to config/settings.yaml under smartrecruiters.tokens or extend DEFAULT_TOKENS.

Each company is searched once per profile keyword (?q=<keyword>, the site's own full-text search
on title and location), so a company with more postings than one request returns is not left
mostly unseen. A job matching several keywords is kept once.

Each job's own answer (/postings/<id>) is kept whole in raw_data["detail"].
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "smartrecruiters"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_API_URL = "https://api.smartrecruiters.com/v1/companies/{token}/postings"
_DETAIL_URL = "https://api.smartrecruiters.com/v1/companies/{token}/postings/{posting_id}"

DEFAULT_TOKENS: dict[str, str] = {
    "DeliveryHero": "Glovo / Delivery Hero",
    "Wallbox": "Wallbox",
}


class SmartRecruitersSource(BaseSource):

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("smartrecruiters", {}).get("tokens", {})
        return {**DEFAULT_TOKENS, **extra}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        headers = {"User-Agent": self.identify_as}
        # The site's "released after" filter takes a UTC time; jobs from the start of fetch_since()'s day
        released_after = f"{self.fetch_since().isoformat()}T00:00:00.000Z"
        keywords = profile.get("keywords") or []
        for token, company_name in self._tokens().items():
            seen_ids: set[str] = set()
            for keyword in keywords:
                params = {"releasedAfter": released_after, "q": keyword}
                try:
                    resp = requests.get(
                        _API_URL.format(token=token),
                        params=params,
                        headers=headers,
                        timeout=self.timeout_api,
                    )
                    if resp.status_code == 404:
                        break
                    resp.raise_for_status()
                    for job in resp.json().get("content", []):
                        if job["id"] in seen_ids:
                            continue
                        seen_ids.add(job["id"])
                        job["_company_name"] = company_name
                        job["_token"] = token
                        records.append(job)
                except Exception as exc:
                    print(f"  WARN [smartrecruiters/{token}]: search '{keyword}' failed: {exc}")
                if self.enough_jobs(records):
                    break
            if self.enough_jobs(records):
                break

        self._save_cache(records)
        return records

    def _fetch_detail(self, token: str, posting_id: str) -> dict:
        try:
            resp = requests.get(
                _DETAIL_URL.format(token=token, posting_id=posting_id),
                headers={"User-Agent": self.identify_as},
                timeout=self.timeout_api,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            print(f"  WARN [smartrecruiters/{token}] detail fetch failed for {posting_id}: {exc}")
            return {}

    def normalize(self, raw: dict) -> dict:
        location = raw.get("location") or {}
        loc_str = ", ".join(filter(None, [location.get("city"), location.get("country")]))

        detail = self._fetch_detail(raw.get("_token", ""), raw.get("id", ""))
        sections = ((detail.get("jobAd") or {}).get("sections")) or {}
        description = self._clean_description(
            "\n\n".join(
                (sections.get(key) or {}).get("text", "")
                for key in ("jobDescription", "qualifications", "additionalInformation")
                if (sections.get(key) or {}).get("text")
            )
        )
        apply_url = detail.get("applyUrl")

        tags = [
            t for t in [
                (raw.get("industry") or {}).get("label"),
                (raw.get("function") or {}).get("label"),
                (raw.get("typeOfEmployment") or {}).get("label"),
                (raw.get("experienceLevel") or {}).get("label"),
                "hybrid" if location.get("hybrid") else None,
            ] if t
        ]

        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("id", ""),
            "title": raw.get("name", ""),
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": f"https://jobs.smartrecruiters.com/{raw.get('_token', '')}/{raw.get('id', '')}",
            "location": loc_str,
            "remote": bool(location.get("remote")),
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
