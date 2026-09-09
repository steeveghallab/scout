"""JoinUp.ch — DEAD as of 2026-09-09.

Domain returns 404 for every URL including homepage.
Site appears to be completely offline.
"""

from discovery.base import BaseSource

SOURCE_NAME = "joinup_ch"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = True


class JoinUpChSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: domain returns 404 on all URLs — site is dead")
        return []

    def normalize(self, raw: dict) -> dict:
        return {}
