"""Workable ATS pattern — E1 unauthenticated JSON per company token.

Add tokens to config.yaml under workable.tokens: {token: "Company Name"}
"""

import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "workable"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False

_API_URL = "https://apply.workable.com/api/v3/accounts/{token}/jobs"

DEFAULT_TOKENS: dict[str, str] = {
    "skyscanner": "Skyscanner",
    "factorial": "Factorial",
    "gft": "GFT Technologies",
}


class WorkableSource(BaseSource):

    def _tokens(self) -> dict[str, str]:
        extra = self.config.get("workable", {}).get("tokens", {})
        return {**DEFAULT_TOKENS, **extra}

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        tokens = self._tokens()
        if not tokens:
            return []

        records = []
        headers = {"User-Agent": "scout-job-tool/1.0"}
        for token, company_name in tokens.items():
            try:
                resp = requests.post(
                    _API_URL.format(token=token),
                    json={"query": "", "location": [], "department": [], "worktype": [], "remote": []},
                    headers={**headers, "Content-Type": "application/json"},
                    timeout=self.timeout_api,
                    verify=False,
                )
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                for job in resp.json().get("results", []):
                    job["_company_name"] = company_name
                    job["_token"] = token
                    records.append(job)
            except Exception as exc:
                print(f"  WARN [workable/{token}]: {exc}")

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        location = ", ".join(filter(None, [raw.get("city"), raw.get("state"), raw.get("country")]))
        is_remote = bool(raw.get("telecommuting")) or raw.get("workplace") == "remote" or bool(raw.get("remote"))
        url = raw.get("url", "") or raw.get("shortlink", "")
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("shortcode", ""),
            "title": raw.get("title", ""),
            "company_name": raw.get("_company_name", ""),
            "company_domain": None,
            "url": url,
            "location": location,
            "remote": is_remote,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(raw.get("title", "")),
            "date_posted": (raw.get("published_on") or raw.get("created_at") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": [t for t in [raw.get("department"), raw.get("employment_type")] if t],
            "description": self._fetch_description(url),
            "apply_url": raw.get("shortlink"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
