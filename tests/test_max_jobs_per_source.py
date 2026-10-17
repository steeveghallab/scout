"""V4.8: a profile's `max_jobs_per_source` stops a source's fetch at that many kept jobs. Fake source,
no network."""
from conftest import with_settings
from discovery.base import BaseSource


class _Pages(BaseSource):
    """3 list pages of 4 jobs; a title with "drop" fails the keep filter."""
    PAGES = [[f"Job {p}.{i}" for i in range(4)] for p in range(3)]

    def __init__(self, config):
        super().__init__(config)
        self.pages_read = 0
        self.job_pages_opened = 0

    def fetch(self, profile):
        records = []
        for page in self.PAGES:
            self.pages_read += 1
            records += [{"title": t} for t in page]
            if self.enough_jobs(records):
                break
        self.mark_fetch_complete()
        return records

    def normalize(self, raw):
        url = f"https://site.com/{raw['title']}"
        return {"title": raw["title"], "external_id": raw["title"], "company_name": "Acme", "url": url,
                "description": self._fetch_description(url)}

    def _fetch_description_uncached(self, url, selector=None):
        self.job_pages_opened += 1
        return "The ad."

    def _matches_profile(self, normalized, profile):
        return "drop" not in normalized["title"]


class _FirstPageDropped(_Pages):
    PAGES = [["drop 1", "drop 2", "drop 3", "drop 4"], ["Job 1", "Job 2", "Job 3"], ["Job 4", "Job 5"]]


def run(cls, profile):
    source = cls(with_settings({"cache_dir": "unused"}))
    return source, source.run(profile)


def test_a_source_stops_at_max_jobs_per_source():
    source, jobs = run(_Pages, {"_name": "SG_test", "max_jobs_per_source": 5})
    assert source.pages_read == 2
    assert len(jobs) == 5
    assert source.job_pages_opened == 5
    assert source.fetch_completed is True   # a fetch stopped at the cap is complete


def test_without_the_key_every_page_is_read_and_every_job_kept():
    source, jobs = run(_Pages, {"_name": "SG"})
    assert source.pages_read == 3
    assert len(jobs) == 12
    assert source.job_pages_opened == 12
    assert source.fetch_completed is True


def test_jobs_the_keep_filter_drops_do_not_count():
    source, jobs = run(_FirstPageDropped, {"_name": "SG_test", "max_jobs_per_source": 5})
    assert source.pages_read == 3
    assert [j["title"] for j in jobs] == ["Job 1", "Job 2", "Job 3", "Job 4", "Job 5"]
