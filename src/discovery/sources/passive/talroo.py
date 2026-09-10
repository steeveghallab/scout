"""talroo — SKIPPED: B2B employer ad platform for frontline/hourly workers, not a browsable job board.
Only /careers links in server HTML are for Talroo's own company jobs. Probe date: 2026-09-08."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "talroo"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.talroo.com/"


class TalrooSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: B2B employer ad platform — not a browsable job board")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
