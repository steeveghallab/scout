"""getpro — DEAD: read timeout on re-probe 2026-09-10.
www.getpro.com/candidats/jobs timed out after 15s — server unresponsive or domain abandoned."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "getpro"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.getpro.com/candidats/jobs"


class GetproSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: timeout — server unresponsive, confirmed dead E13 2026-09-10")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
