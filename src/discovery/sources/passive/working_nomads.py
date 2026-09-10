"""Working Nomads — PAYWALL confirmed E13 2026-09-10.

All known URL patterns (/remote-product-management-jobs, /remote-product-manager-jobs)
return HTTP 200 but page contains "premium" 21+ times with no job cards.
Premium subscription required for all product management job listings.
No public access path exists. Re-probe if the site changes its model.
"""

from discovery.base import BaseSource

SOURCE_NAME = "working_nomads"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False


class WorkingNomadsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: paywall — premium subscription required on all URL patterns (confirmed E13 2026-09-10)")
        return []

    def normalize(self, raw: dict) -> dict:
        return {}
