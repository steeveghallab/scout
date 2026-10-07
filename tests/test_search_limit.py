"""R12: each search (one keyword in one place) finishes within limits.stop_search_after_seconds (S18)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import discovery.base as base  # noqa: E402
from discovery.base import BaseSource  # noqa: E402

SITE = "https://site.com/search"


class Searches(BaseSource):
    """Three searches of 3 requests each; the second one's requests take 200 s each."""

    def __init__(self, config, clock):
        super().__init__(config)
        self.clock = clock

    def fetch(self, profile):
        jobs = []
        for keyword, place, seconds in (("Product Ops", "Barcelona", 1), ("Jira", "Barcelona", 200),
                                        ("Agile", "Spain", 1)):
            found = self.run_search(f"'{keyword}' in {place}", lambda k=keyword, s=seconds: self._search(k, s))
            jobs += found or []
        self._save_cache(jobs)
        self.mark_fetch_complete()
        return jobs

    def _search(self, keyword, seconds):
        found = []
        for page in range(3):
            try:   # a plugin's own catch-all does not swallow the stop
                self.wait_for_site(SITE)
            except Exception:
                pass
            self.clock.now += seconds
            found.append({"title": f"{keyword} {page}"})
        return found

    def normalize(self, raw):
        return raw


class Clock:
    def __init__(self, monkeypatch):
        self.now = 1000.0
        monkeypatch.setattr(base.time, "monotonic", lambda: self.now)
        monkeypatch.setattr(base.time, "sleep", lambda s: None)


def test_search_over_its_time_limit_is_stopped(monkeypatch, tmp_path, capsys):
    config = {"cache_dir": str(tmp_path), "rate_limits": {}, "waits": {"pause_between_requests_seconds": 0},
              "limits": {"stop_search_after_seconds": 300}}
    source = Searches(config, Clock(monkeypatch))

    jobs = source.fetch({})

    titles = [j["title"] for j in jobs]
    assert titles == ["Product Ops 0", "Product Ops 1", "Product Ops 2", "Agile 0", "Agile 1", "Agile 2"]
    out = capsys.readouterr().out
    assert "'Jira' in Barcelona" in out and "stop_search_after_seconds" in out
    assert source.fetch_completed is False
    assert not list(tmp_path.glob("*.json")), "a fetch with a stopped search is cached"
