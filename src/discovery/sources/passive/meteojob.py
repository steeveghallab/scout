"""meteojob — NEEDS_BROWSER: JS-rendered content, no job listings in server HTML. Probe date: 2026-09-08."""
from datetime import date
from discovery.base import BaseSource
SOURCE_NAME = "meteojob"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True
class MeteojobSource(BaseSource):
    def fetch(self, profile):
        print(f"  SKIP [{SOURCE_NAME}]: cookie consent cannot be dismissed — no jobs visible (E12 2026-09-10)")
        return []

    def normalize(self, raw):
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
