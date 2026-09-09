"""Shakers — DEAD as of 2026-09-09.

shakers.com resolves to an unrelated restaurant business in Virginia, USA.
The Spanish freelance/project platform no longer exists at this domain.
"""

from discovery.base import BaseSource

SOURCE_NAME = "shakers"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = True


class ShakersSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: shakers.com is now a Virginia restaurant — Spanish platform is gone")
        return []

    def normalize(self, raw: dict) -> dict:
        return {}
