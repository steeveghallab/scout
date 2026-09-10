"""pagepersonnel_fr — NEEDS_BROWSER: 200 but 0 job links in HTML. Probe date: 2026-09-08."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "pagepersonnel_fr"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.pagepersonnel.fr/offre-emploi/"


class PagepersonnelFrSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: JS-rendered — 200 but 0 job links in server HTML (E4 2026-09-08)")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
