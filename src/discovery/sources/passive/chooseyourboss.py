"""chooseyourboss — NEEDS_BROWSER: JS-rendered content, no job listings in server HTML. Probe date: 2026-09-08."""
from datetime import date
from discovery.base import BaseSource
SOURCE_NAME = "chooseyourboss"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = True
class ChooseyourbossSource(BaseSource):
    def fetch(self, profile):
        raise NotImplementedError("chooseyourboss requires a browser (NEEDS_BROWSER=True).")
    def normalize(self, raw):
        title = raw.get("title", "")
        return {"source": SOURCE_NAME, "external_id": raw.get("external_id",""), "title": title, "company_name": raw.get("company_name",""), "company_domain": None, "url": raw.get("url",""), "location": raw.get("location","France"), "remote": raw.get("remote",False), "salary_min": None, "salary_max": None, "salary_currency": None, "posting_language": "fr", "date_posted": None, "date_found": date.today().isoformat(), "tags": [], "raw_data": raw, "apply_url": None, "contact_email": None, "contact_name": None, "contact_phone": None}
