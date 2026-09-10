"""lennys_jobs — NEEDS_BROWSER: SPA, job listings are client-side rendered.

Probe 2026-09-08: __NEXT_DATA__ present but pageProps contains only {partner, _clerkSatellite,
heroLogos} — no job data. Page has only 2 links (/ and trueup.io). Jobs are loaded
client-side via React after hydration. No server-rendered job content accessible.
Requires Playwright to render the job listing section.
"""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "lennys_jobs"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.lennysjobs.com/"


class LennysJobsSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: DNS dead — jobs.lennysnewsletter.com no longer resolves (E12 2026-09-10)")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
