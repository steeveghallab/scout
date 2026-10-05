"""R11: two requests to the same site are spaced as the rate-limit list (config `rate_limits`) says."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import discovery.base as base  # noqa: E402
from discovery.base import BaseSource  # noqa: E402

CONFIG = {"rate_limits": {"listed.com": 5}, "waits": {"pause_between_requests_seconds": 2, "after_429_seconds": 10},
          "limits": {"detail_429s_in_a_row": 3}}


class Plain(BaseSource):
    def fetch(self, profile):
        return []

    def normalize(self, raw):
        return {}


class Clock:
    """time.monotonic and time.sleep of base.py: sleeping moves the clock; every sleep is recorded."""

    def __init__(self, monkeypatch):
        self.now, self.slept = 1000.0, []
        monkeypatch.setattr(base.time, "monotonic", lambda: self.now)
        monkeypatch.setattr(base.time, "sleep", self.sleep)

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def test_two_requests_to_a_listed_site_are_spaced_as_the_list_says(monkeypatch):
    clock, s = Clock(monkeypatch), Plain(CONFIG)
    s.wait_for_site("https://www.listed.com/jobs?page=1")
    s.wait_for_site("https://listed.com/job/2")   # the domain covers its subdomains
    assert clock.slept == [5]


def test_a_site_not_in_the_list_waits_the_default_pause(monkeypatch):
    clock, s = Clock(monkeypatch), Plain(CONFIG)
    s.wait_for_site("https://other.org/a")
    s.wait_for_site("https://other.org/b")
    assert clock.slept == [2]


def test_time_already_passed_counts_toward_the_wait(monkeypatch):
    clock, s = Clock(monkeypatch), Plain(CONFIG)
    s.wait_for_site("https://listed.com/a")
    clock.now += 3
    s.wait_for_site("https://listed.com/b")
    clock.now += 9
    s.wait_for_site("https://listed.com/c")
    assert clock.slept == [2]


def test_two_sites_do_not_wait_for_each_other(monkeypatch):
    clock, s = Clock(monkeypatch), Plain(CONFIG)
    s.wait_for_site("https://listed.com/a")
    s.wait_for_site("https://other.org/a")
    assert clock.slept == []


class Page:
    status_code, headers = 200, {"Content-Type": "text/html; charset=utf-8"}
    text = "<html><main>" + "job text " * 20 + "</main></html>"

    def raise_for_status(self):
        pass


def test_job_pages_are_spaced_as_the_list_says(monkeypatch):
    import requests
    clock, s = Clock(monkeypatch), Plain(CONFIG)
    asked = []
    monkeypatch.setattr(requests, "get", lambda url, **k: asked.append((url, clock.now)) or Page())
    for n in range(3):
        assert s._fetch_description(f"https://listed.com/job/{n}")
    assert [t for _, t in asked] == [1000, 1005, 1010]
