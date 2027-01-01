"""GermanTechJobs — Playwright browser plugin. Listing, cards and job pages: `discovery/devjobs.py`.

The LD+JSON ItemList holds 15 jobs per page.
URL format: /jobs/CompanyName-Job-Title-slug
Pagination: /jobs/all/all?page=N
"""

import re

from discovery.browser import fetch_rendered, BrowserNotAvailableError
from discovery.devjobs import DevJobs, listing_records

SOURCE_NAME = "germantechjobs_de"
NEEDS_BROWSER = True

_BASE_URL = "https://germantechjobs.de"
_LISTING_URL = f"{_BASE_URL}/jobs/all/all"


class GermanTechJobsSource(DevJobs):
    SOURCE_NAME = SOURCE_NAME
    COUNTRY = "Germany"
    REMOTE_RE = re.compile(r"remote|homeoffice|home.office")
    POSTING_LANGUAGE = "de"

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        records = []
        seen = set()

        try:
            for page in range(1, self.max_pages + 1):
                url = f"{_LISTING_URL}?page={page}" if page > 1 else _LISTING_URL
                html = fetch_rendered(url, waits=self.config["waits"], timeout=25000)
                page_records = listing_records(html, _BASE_URL, seen, _page=page)
                records.extend(page_records)
                if not page_records:
                    break

        except BrowserNotAvailableError:
            return self.not_run("browser missing: Playwright is not installed")
        except Exception as e:
            print(f"  WARN [{SOURCE_NAME}]: render error — {e}")
            return []

        self._save_cache(records)
        return records
