"""lesjeudis — NEEDS_BROWSER: JS-rendered content, no job listings in server HTML. Probe date: 2026-09-08."""
from datetime import date
from discovery.base import BaseSource
SOURCE_NAME = "lesjeudis"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True
class LesjeudisSource(BaseSource):
    def fetch(self, profile):
        print(f"  SKIP [{SOURCE_NAME}]: site rebuilt — account login required to view jobs (E12 2026-09-10)")
        return []

    def normalize(self, raw):
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
