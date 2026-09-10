"""reforge_jobs — SKIPPED: reforge.com/jobs redirects to /not-found (HTTP 404).
No public job board exists on this site. Probe date: 2026-09-08."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "reforge_jobs"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.reforge.com/jobs"


class ReforgeJobsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: reforge.com/jobs redirects to /not-found (HTTP 404)")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
