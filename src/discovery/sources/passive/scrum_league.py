"""scrum_league — NEEDS_BROWSER: AWS WAF bot-challenge page (HTTP 202, "verify you're not a robot").
Server returns a CloudFront WAF challenge that requires JavaScript to solve. Probe date: 2026-09-08."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "scrum_league"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.scrum.org/resources/job-board"


class ScrumLeagueSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: AWS WAF CAPTCHA block — Human Verification Error (E12 2026-09-10)")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
