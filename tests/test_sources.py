"""config/sources.yaml: one entry per source plugin, each fact `unknown` or proven (F7.1); the checker
(scripts/check_source_facts.py) finds each proof's quote on its page."""
import importlib.util
import re
import warnings
from pathlib import Path

import pytest
import yaml

from config import source_facts
from conftest import with_settings

ROOT = Path(__file__).parent.parent

# The checker reads a backlog item for a proof that names one; the proofs given to it here are pages.
pytestmark = pytest.mark.reads_no("docs/backlog")

spec = importlib.util.spec_from_file_location("check_source_facts", ROOT / "scripts/check_source_facts.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def _proven(fact) -> bool:
    """A list of proofs, each a quote with one place: a page (url), a backlog item or a commit."""
    proofs = fact.get("proof")
    return bool(proofs) and all(
        isinstance(p.get("quote"), str) and p["quote"].strip()
        and len([k for k in ("url", "backlog", "commit") if p.get(k)]) == 1
        for p in proofs)


def _allowed(name, value) -> bool:
    if name == "countries":
        return isinstance(value, list) and all(re.fullmatch(r"[A-Z]{2}", c) for c in value)
    if name == "languages":
        return isinstance(value, list) and all(re.fullmatch(r"[a-z]{2}", c) for c in value)
    if name == "sectors":
        return isinstance(value, list) and all(re.fullmatch(r"[a-z]+", s) for s in value)
    if name == "market":
        return value in (1, 2, 3)
    if name in ("dated_cards_days", "whole_list_results", "whole_list_hours"):
        return isinstance(value, int) and value > 0
    return isinstance(value, str) and value.strip() != ""


def test_every_source_is_in_sources_yaml():
    plugins = {p.stem for p in (ROOT / "src/discovery/sources/passive").glob("*.py")
               if not p.name.startswith("_")}
    sources = yaml.safe_load((ROOT / "config/sources.yaml").read_text(encoding="utf-8"))["sources"]
    assert set(sources) == plugins
    profiles = set(yaml.safe_load((ROOT / "config/profiles.yaml").read_text(encoding="utf-8"))["profiles"])
    wrong = []
    for name, entry in sources.items():
        if set(entry) - {"enabled", "countries", "market", "languages", "sectors", "dated_cards_days",
                         "whole_list_results", "whole_list_hours", "limits", "wait_seconds", "requests_per_run"}:
            wrong.append((name, "unknown field"))
        enabled = entry.get("enabled")
        if not (isinstance(enabled, bool) or (isinstance(enabled, list) and enabled
                                              and set(enabled) <= profiles)):
            wrong.append((name, "enabled"))
        if set(entry.get("limits") or {}) != {"published", "seen_in_runs"}:
            wrong.append((name, "limits"))
        wait = entry.get("wait_seconds")
        if wait is not None and not (isinstance(wait, (int, float)) and wait > 0):
            wrong.append((name, "wait_seconds"))
        per_run = entry.get("requests_per_run")
        if per_run is not None and not (isinstance(per_run, int) and per_run > 0):
            wrong.append((name, "requests_per_run"))
        for fact_name, fact in source_facts(entry).items():
            if fact == "unknown":
                continue
            if not isinstance(fact, dict) or not _allowed(fact_name, fact.get("value")):
                wrong.append((name, fact_name))
            elif fact_name == "published" and fact["value"] == "not published":
                if not fact.get("checked"):
                    wrong.append((name, fact_name))
            elif not _proven(fact):
                wrong.append((name, fact_name))
    assert wrong == []


def test_every_source_states_its_sectors():
    """S61: each source has `sectors`, [] when it lists any sector; `unknown` only when its pages do not load."""
    sources = yaml.safe_load((ROOT / "config/sources.yaml").read_text(encoding="utf-8"))["sources"]
    assert [name for name, entry in sources.items() if "sectors" not in entry] == []


class Answer:
    def __init__(self, text):
        self.text, self.status_code = text, 200

    def raise_for_status(self):
        pass


def _sources(quote):
    return {"demo": {"countries": {"value": ["ES"], "proof": [{"url": "https://demo.com/about", "quote": quote}]},
                     "market": "unknown", "languages": "unknown",
                     "limits": {"published": "unknown", "seen_in_runs": "unknown"}}}


WAITS = {"pause_between_requests_seconds": 0, "website_seconds": 5}


def test_the_checker_finds_a_quote_on_its_page(monkeypatch):
    page = "<html><p>We list jobs   in <b>Spain</b> only.</p></html>"
    monkeypatch.setattr(checker.requests, "get", lambda url, **k: Answer(page))
    monkeypatch.setattr(checker, "fetch_rendered", lambda url, **k: "")
    assert checker.check(_sources("We list jobs in Spain only."), WAITS, "test") == [
        ("demo", "countries", "https://demo.com/about", True)]


def test_the_checker_reads_a_feed_as_xml(monkeypatch):
    feed = ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
            "<language>en-US</language><item><title>We list jobs in Spain only.</title></item></channel></rss>")
    monkeypatch.setattr(checker.requests, "get", lambda url, **k: Answer(feed))
    monkeypatch.setattr(checker, "fetch_rendered", lambda url, **k: "")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert checker.check(_sources("We list jobs in Spain only."), WAITS, "test") == [
            ("demo", "countries", "https://demo.com/about", True)]
        assert checker.check(_sources("<language>en-US</language>"), WAITS, "test") == [
            ("demo", "countries", "https://demo.com/about", True)]


def test_the_checker_reports_a_quote_missing_from_its_page(monkeypatch):
    rendered = []
    monkeypatch.setattr(checker.requests, "get", lambda url, **k: Answer("<html><p>We list jobs in France.</p></html>"))
    monkeypatch.setattr(checker, "fetch_rendered", lambda url, **k: rendered.append(url) or "<p>Loading</p>")
    assert checker.check(_sources("We list jobs in Spain only."), WAITS, "test") == [
        ("demo", "countries", "https://demo.com/about", False)]
    assert rendered == ["https://demo.com/about"]   # the browser was tried before NOT FOUND
    monkeypatch.setattr(checker, "load_config", lambda: with_settings({
        "sources": _sources("We list jobs in Spain only."), "waits": WAITS, "identify_as": "test"}))
    assert checker.main([]) == 1


def test_the_checker_stops_on_a_missing_setting(monkeypatch):
    config = with_settings({"sources": _sources("We list jobs in Spain only.")})
    del config["waits"]["website_seconds"]
    asked = []
    monkeypatch.setattr(checker, "load_config", lambda: config)
    monkeypatch.setattr(checker, "use_own_certificates", lambda: None)
    monkeypatch.setattr(checker.requests, "get", lambda url, **k: asked.append(url) or Answer(""))
    monkeypatch.setattr(checker, "fetch_rendered", lambda url, **k: "")
    with pytest.raises(SystemExit, match="config/settings.yaml has no waits.website_seconds"):
        checker.main([])
    assert asked == []
