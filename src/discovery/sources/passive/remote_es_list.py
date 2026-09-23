"""remote_es_list — GitHub raw README parser.

Fetches the community repo remote-es/remotes README.md (master branch).
Each line matching "* Company Name [Open positions](URL)" becomes one record.

Probe 2026-09-18: branch=master, 6 files total (.md only). README.md (28799 bytes)
has a "# Companies" section with hundreds of Spanish remote-friendly companies listed
as bullet points. No YAML files exist — the research claim was wrong. One HTTP request
replaces the previous multi-page /api/jobs HTML scraper.

Records are company leads, not individual job postings. title = "Company — Open positions".
"""

import hashlib
import logging
import re
from datetime import date

import requests

from discovery.base import BaseSource

SOURCE_NAME = "remote_es_list"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 50
NEEDS_BROWSER = False

_README_URL = "https://raw.githubusercontent.com/remote-es/remotes/master/README.md"
_HEADERS = {
    "User-Agent": "scout-job-tool/1.0",
    "Accept": "text/plain",
}
_COMPANY_RE = re.compile(r"^\* (.+?) \[Open positions\]\((.+?)\)", re.MULTILINE)


class RemoteEsListSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            resp = requests.get(
                _README_URL,
                headers=_HEADERS,
                timeout=self.timeout_scraper,
            )
        except requests.exceptions.Timeout:
            logging.warning("remote_es_list: timeout fetching README")
            return []

        if resp.status_code in (403, 404, 429):
            logging.warning("remote_es_list: HTTP %d fetching README", resp.status_code)
            return []
        resp.raise_for_status()

        records = []
        for m in _COMPANY_RE.finditer(resp.text):
            company_name = m.group(1).strip()
            jobs_url = m.group(2).strip()
            external_id = hashlib.sha256(jobs_url.encode()).hexdigest()[:16]
            records.append({
                "external_id": external_id,
                "company_name": company_name,
                "url": jobs_url,
            })

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        company_name = raw.get("company_name", "")
        url = raw.get("url") or ""
        title = f"{company_name} — Open positions" if company_name else "Open positions"
        return {
            "source": SOURCE_NAME,
            "external_id": raw.get("external_id", ""),
            "title": title,
            "company_name": company_name,
            "company_domain": None,
            "url": url,
            "location": "Spain",
            "remote": True,
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": "es",
            "date_posted": None,
            "date_found": date.today().isoformat(),
            "tags": [],
            "description": None,
            "apply_url": None,
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
