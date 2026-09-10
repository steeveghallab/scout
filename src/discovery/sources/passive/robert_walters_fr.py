"""robert_walters_fr — DEAD: 403 on all listing URLs confirmed E13 2026-09-10.

Correct URL (chef de produit): /expertise/marketing-et-commercial/offres-d-emploi-chef-de-produit.html
Returns HTTP 403 — Cloudflare or IP block. Not scrapeable without further investigation.
"""
from discovery.base import BaseSource

SOURCE_NAME = "robert_walters_fr"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True


class RobertWaltersFrSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: 403 blocked on all listing URLs — Cloudflare/IP block (confirmed E13 2026-09-10)")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw}  # minimal — never called
