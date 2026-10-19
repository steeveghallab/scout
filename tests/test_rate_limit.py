"""R11: two requests of a source to the same host are spaced as its `wait_seconds` (config/sources.yaml) says."""
from conftest import with_settings
import discovery.base as base
from discovery.base import BaseSource

CONFIG = with_settings({"cache_dir": "unused", "sources": {"listed": {"wait_seconds": 5}},
                        "waits": {"pause_between_requests_seconds": 2, "after_429_seconds": 10},
                        "limits": {"detail_429s_in_a_row": 3}})


class Listed(BaseSource):
    SOURCE_NAME = "listed"

    def fetch(self, profile):
        return []

    def normalize(self, raw):
        return {}


class Other(Listed):
    SOURCE_NAME = "other"


class Clock:
    """time.monotonic and time.sleep of base.py: sleeping moves the clock; every sleep is recorded."""

    def __init__(self, monkeypatch):
        self.now, self.slept = 1000.0, []
        monkeypatch.setattr(base.time, "monotonic", lambda: self.now)
        monkeypatch.setattr(base.time, "sleep", self.sleep)

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def test_a_source_waits_its_wait_seconds(monkeypatch):
    clock, s = Clock(monkeypatch), Listed(CONFIG)
    s.wait_for_site("https://listed.com/jobs?page=1")
    s.wait_for_site("https://listed.com/job/2")
    assert clock.slept == [5]


def test_a_source_without_wait_seconds_waits_the_default_pause(monkeypatch):
    clock, s = Clock(monkeypatch), Other(CONFIG)
    s.wait_for_site("https://other.org/a")
    s.wait_for_site("https://other.org/b")
    assert clock.slept == [2]


def test_time_already_passed_counts_toward_the_wait(monkeypatch):
    clock, s = Clock(monkeypatch), Listed(CONFIG)
    s.wait_for_site("https://listed.com/a")
    clock.now += 3
    s.wait_for_site("https://listed.com/b")
    clock.now += 9
    s.wait_for_site("https://listed.com/c")
    assert clock.slept == [2]


def test_two_hosts_do_not_wait_for_each_other(monkeypatch):
    clock, s = Clock(monkeypatch), Listed(CONFIG)
    s.wait_for_site("https://listed.com/a")
    s.wait_for_site("https://other.org/a")
    assert clock.slept == []


class Page:
    status_code, headers = 200, {"Content-Type": "text/html; charset=utf-8"}
    text = "<html><main>" + "job text " * 20 + "</main></html>"

    def raise_for_status(self):
        pass


def test_job_pages_are_spaced_as_wait_seconds_says(monkeypatch):
    import requests
    clock, s = Clock(monkeypatch), Listed(CONFIG)
    asked = []
    monkeypatch.setattr(requests, "get", lambda url, **k: asked.append((url, clock.now)) or Page())
    for n in range(3):
        assert s._fetch_description(f"https://listed.com/job/{n}")
    assert [t for _, t in asked] == [1000, 1005, 1010]


def test_the_wait_counts_from_the_end_of_the_previous_request(monkeypatch):
    """S25: each job page takes 1 s to come back; the next one is sent wait_seconds after that answer."""
    import requests
    clock, s = Clock(monkeypatch), Listed(CONFIG)
    sent = []

    def get(url, **k):
        sent.append(clock.now)
        clock.now += 1
        return Page()

    monkeypatch.setattr(requests, "get", get)
    for n in range(3):
        assert s._fetch_description(f"https://listed.com/job/{n}")
    assert sent == [1000, 1006, 1012]
