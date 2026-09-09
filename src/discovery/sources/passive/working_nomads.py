"""Working Nomads — PAYWALL as of 2026-09-09.

Job listings for product management require a Premium subscription.
The rendered page shows "Join Premium" and only links to /premium-subscription.
No public job data accessible without login.
"""

from discovery.base import BaseSource

SOURCE_NAME = "working_nomads"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = True


class WorkingNomadsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: premium subscription required — no public job access")
        return []

    def normalize(self, raw: dict) -> dict:
        return {}
