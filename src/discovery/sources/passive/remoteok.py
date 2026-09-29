"""RemoteOK — E1 free JSON API, no auth required.

Pattern: API skeleton. Copy this for any source with a clean JSON endpoint.
The API sends some text UTF-8-encoded twice ("MecÃ¡nico" for "Mecánico"); `_repair` undoes it in
the normalized fields (raw_data keeps what the API sent).
"""

import re
import requests
from datetime import date

from discovery.base import BaseSource

SOURCE_NAME = "remoteok"
SOURCE_TIER = "core"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False

_API_URL = "https://remoteok.com/api"
# "Ã¡", "Ã³", "â\x80\x93": a UTF-8 lead byte read as Latin-1, followed by continuation bytes
_DOUBLE_ENCODED_RE = re.compile("[\xc2-\xf4][\x80-\xbf]+")


def _undo(match: re.Match) -> str:
    try:
        return match.group().encode("latin-1").decode("utf-8")
    except UnicodeDecodeError:
        return match.group()   # not a double-encoded character: left as it is


def _repair(text):
    """Undo UTF-8 text that was encoded twice, spot by spot, only where that is what happened —
    repeated while it changes something (some texts were encoded three times)."""
    if not isinstance(text, str):
        return text
    for _ in range(3):
        fixed = _DOUBLE_ENCODED_RE.sub(_undo, text)
        if fixed == text:
            break
        text = fixed
    return text


class RemoteOKSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        headers = {"User-Agent": "scout-job-tool/1.0"}
        resp = requests.get(_API_URL, headers=headers, timeout=self.timeout_api)
        resp.raise_for_status()

        data = resp.json()
        # First element is a legal/attribution notice dict — skip it
        records = [r for r in data if isinstance(r, dict) and r.get("id")]

        self._save_cache(records)
        return records

    def normalize(self, raw: dict) -> dict:
        url = raw.get("url", "")
        domain = url.split("/")[2] if url.startswith("http") else None
        return {
            "source": SOURCE_NAME,
            "external_id": str(raw.get("id", "")),
            "title": _repair(raw.get("position", "")),
            "company_name": _repair(raw.get("company", "")),
            "company_domain": domain,
            "url": url,
            "location": _repair(raw.get("location")) or "Remote",
            "remote": True,
            "salary_min": raw.get("salary_min") or None,
            "salary_max": raw.get("salary_max") or None,
            "salary_currency": "USD" if (raw.get("salary_min") or raw.get("salary_max")) else None,
            "posting_language": "en",
            "date_posted": (raw.get("date") or "")[:10] or None,
            "date_found": date.today().isoformat(),
            "tags": list(raw.get("tags") or []),
            "description": self._clean_description(_repair(raw.get("description", ""))),
            "apply_url": raw.get("apply_url"),
            "contact_email": None,
            "contact_name": None,
            "contact_phone": None,
            "raw_data": raw,
        }
