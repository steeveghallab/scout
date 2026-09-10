"""ageelink — SKIP.

Ageelink is a French niche tech/digital recruitment agency board.
Fetch works (6 job links found) but all roles are French CDI in-person/hybrid —
no remote filter available on listing page; all fail SG keep filter (Barcelona/Remote).
Probed 2026-09-10.
"""

SOURCE_NAME = "ageelink"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = True

from discovery.base import BaseSource


class AgeelinkSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: French agency board — all in-person France roles (E12 2026-09-10)")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}
