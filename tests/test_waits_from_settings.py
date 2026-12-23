"""S9: each wait of the shared code and of run_jobs.py is the one of config/settings.yaml. No network, no browser."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests
from playwright import sync_api

from conftest import with_settings
from discovery import apify, browser
from discovery.sources.passive.infojobs_api import InfoJobsApiSource
from discovery.sources.passive.linkedin import LinkedInSource

_SPEC = importlib.util.spec_from_file_location("run_jobs", Path(__file__).parent.parent / "scripts/run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)


class FakeBrowser:
    """Playwright, its browser and its page in one: keeps the timeout of each wait asked for."""

    def __init__(self):
        self.asked = {}
        self.chromium = self

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False

    def launch(self, **options):
        return self

    def new_context(self, **options):
        return self

    def new_page(self):
        return self

    def goto(self, url, wait_until, timeout):
        self.asked["page"] = timeout

    def wait_for_selector(self, selector, timeout):
        self.asked["selector" if selector == "#jobs" else "consent"] = timeout

    def wait_for_load_state(self, state, timeout):
        self.asked["settle"] = timeout

    def evaluate(self, *args):
        pass

    def content(self):
        return "<html></html>"

    def close(self):
        pass


def test_a_page_in_the_browser_uses_the_configured_waits(monkeypatch):
    fake = FakeBrowser()
    monkeypatch.setattr(sync_api, "sync_playwright", lambda: fake)
    browser.fetch_rendered("https://demo.com", wait_for="#jobs", waits={
        "browser_render_seconds": 3, "browser_consent_seconds": 1.5, "browser_settle_seconds": 2})
    assert fake.asked == {"page": 3000, "selector": 3000, "consent": 1500, "settle": 2000}


@pytest.mark.parametrize("plugin", [InfoJobsApiSource, LinkedInSource])
def test_an_apify_run_uses_the_configured_waits(plugin, tmp_path, monkeypatch):
    source = plugin(with_settings({"cache_dir": str(tmp_path), "waits": {
        "apify_run_seconds": 42, "api_seconds": 7, "pause_between_requests_seconds": 0}}))
    started, asked = [], {}

    def answer(body):
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: body, text="log")

    def post(url, params, **kwargs):
        started.append(params["timeout"])
        return answer({"data": {"id": "1", "status": "SUCCEEDED", "defaultDatasetId": "1"}})

    def get(url, timeout, **kwargs):
        asked[url] = timeout
        return answer([] if url.endswith("/items") else {"data": {}})

    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(requests, "get", get)
    source.apify_run("a search", {}, "key", [])
    source._apify_usage("key")
    source._run_cost("9", "key")
    assert started == [42]
    assert asked[apify._LIMITS_URL] == asked[apify._RUN_URL.format(id="9")] == 7


def test_a_stopped_source_gets_the_configured_time_to_end(monkeypatch):
    waited = []
    monkeypatch.setattr(rj.subprocess, "run", lambda *a, **k: None)
    monkeypatch.setattr(rj.os, "killpg", lambda *a: None, raising=False)
    proc = SimpleNamespace(pid=1, wait=lambda timeout: waited.append(timeout))
    rj.kill_process_tree(proc, 4)
    assert waited == [4]


def test_the_running_sources_are_checked_at_the_configured_wait(monkeypatch):
    slept, polls = [], iter([None, 0])
    monkeypatch.setattr(rj.time, "sleep", slept.append)
    monkeypatch.setattr(rj, "_start_process", lambda task: setattr(
        task, "proc", SimpleNamespace(poll=lambda: next(polls))))
    task = rj.SourceTask("demo", 1, [], Path("demo.json"), Path("demo.log"))
    rj.run_parallel([task], 1, lambda t: None, lambda t, s: None,
                    {"check_sources_seconds": 0.7, "stopped_source_seconds": 1})
    assert slept == [0.7]


def test_todays_file_is_swapped_again_after_the_configured_wait(tmp_path, monkeypatch):
    slept, swap, failures = [], Path.replace, iter([PermissionError()])

    def replace(self, target):
        for error in failures:
            raise error
        return swap(self, target)

    monkeypatch.setattr(rj.time, "sleep", slept.append)
    monkeypatch.setattr(Path, "replace", replace)
    rj.write_today(tmp_path / "jobs.json", [], {"save_retry_seconds": 0.6})
    assert slept == [0.6]
    assert (tmp_path / "jobs.json").exists()
