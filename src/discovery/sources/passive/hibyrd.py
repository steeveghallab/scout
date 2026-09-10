"""hibyrd — DEAD: SSL EOF error on re-probe 2026-09-10.
www.hibyrd.com returns SSL unexpected EOF — server broken or domain abandoned."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "hibyrd"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.hibyrd.com/jobs"


class HibyrdSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: SSL EOF error — server broken, confirmed E13 2026-09-10")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
