"""urban_linker — DEAD: DNS resolution failure confirmed on re-probe 2026-09-10.
www.urban-linker.com domain does not resolve (NameResolutionError). Domain gone."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "urban_linker"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.urban-linker.com/offres-emploi"


class UrbanLinkerSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: DNS dead — NameResolutionError confirmed E13 2026-09-10")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
