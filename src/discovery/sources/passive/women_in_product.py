"""women_in_product — NEEDS_BROWSER: React SPA shell (14KB, identical for /jobs and /job-board).
No job data in server HTML; job listings are likely member-gated. Probe date: 2026-09-08."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "women_in_product"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.womeninproduct.com/jobs"


class WomenInProductSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: domain womenin.co parked on GoDaddy for sale (E12 2026-09-10)")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
