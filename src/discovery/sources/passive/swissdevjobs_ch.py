"""SwissDevJobs — Playwright browser plugin. Listing, cards and job pages: `discovery/devjobs.py`.

Reads the remote-only listing `/jobs/all/remote`, which shows every current remote job on one
page (no paging, nothing more loads on scroll). The all-jobs listing `/jobs` ignores `?page=N`
(it returns page 1 again) and its jobs are Swiss on-site roles the keep filter drops anyway.
The listing also holds a "Job Alert" advert card, which is skipped.
"""

import re

from discovery.browser import fetch_rendered, BrowserNotAvailableError
from discovery.devjobs import DevJobs, listing_records

SOURCE_NAME = "swissdevjobs_ch"
NEEDS_BROWSER = True

_BASE_URL = "https://swissdevjobs.ch"
_LISTING_URL = f"{_BASE_URL}/jobs/all/remote"


def _is_advert(record: dict) -> bool:
    """The "Job Alert" card ("Haven't found your dream IT job yet?") is not a job; in the LD+JSON
    list it is `/jobs/-Newsletter-Teaser`."""
    url = record.get("_url", "").lower()
    return "newsletter-teaser" in url or "job alert" in (record.get("_html") or "").lower()


class SwissDevJobsSource(DevJobs):
    SOURCE_NAME = SOURCE_NAME
    COUNTRY = "Switzerland"
    REMOTE_RE = re.compile(r"remote|homeoffice")

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            html = fetch_rendered(_LISTING_URL, waits=self.config["waits"], timeout=25000)
            records = [r for r in listing_records(html, _BASE_URL, set()) if not _is_advert(r)]

        except BrowserNotAvailableError:
            return self.not_run("browser missing: Playwright is not installed")
        except Exception as e:
            print(f"  WARN [{SOURCE_NAME}]: render error — {e}")
            return []

        self._save_cache(records)
        return records
