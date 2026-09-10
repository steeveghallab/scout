"""licorne_society — DEAD: DNS resolution failure confirmed on re-probe 2026-09-10.
jobs.licornesociety.com domain does not resolve (NameResolutionError). Domain gone."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "licorne_society"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://jobs.licornesociety.com/"


class LicorneSocietySource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: DNS dead — NameResolutionError confirmed E13 2026-09-10")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
