"""la_french_tech — SKIPPED: jobs.lafrenchtech.com DNS dead (NameResolutionError).
Main site redirects to lafrenchtech.gouv.fr (French govt org), no job board present. Probe date: 2026-09-08."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "la_french_tech"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://jobs.lafrenchtech.com/"


class LaFrenchTechSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: jobs.lafrenchtech.com DNS dead (NameResolutionError)")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
