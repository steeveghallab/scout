"""meteojob — DEAD: CAPTCHA anti-bot block confirmed E13 2026-09-10.

Probe showed a reCAPTCHA/DataDome challenge on all listing pages.
No cookie consent selector matched — cookie banner itself was not the issue.
Not scrapeable without CAPTCHA bypass. Re-probe if site changes.
"""
from discovery.base import BaseSource

SOURCE_NAME = "meteojob"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True


class MeteojobSource(BaseSource):
    def fetch(self, profile):
        print(f"  SKIP [{SOURCE_NAME}]: CAPTCHA anti-bot block on all listing pages (confirmed E13 2026-09-10)")
        return []

    def normalize(self, raw):
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
