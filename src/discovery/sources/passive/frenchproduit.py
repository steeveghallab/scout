"""frenchproduit — NEEDS_BROWSER: React SPA (JS required message in server HTML). /jobs/ returns HTTP
404 server-side but is likely a valid client-side route — requires JS to render. Probe date: 2026-09-08."""
from datetime import date
from discovery.base import BaseSource

SOURCE_NAME = "frenchproduit"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True

_JOBS_URL = "https://www.frenchproduit.com/jobs"


class FrenchproduitSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: Vue.js SPA shows 'JS required' even under Playwright — 0 job links (E12 2026-09-10)")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
