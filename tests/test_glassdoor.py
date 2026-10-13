import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from discovery.sources.passive.glassdoor import GlassdoorSource  # noqa: E402


class Resp:
    def __init__(self, text):
        self.status_code, self.text = 200, text

    def raise_for_status(self):
        pass


def site(monkeypatch):
    """Fake Glassdoor: page 1 of each search has one job named after the search path, page 2 is empty.
    Returns the requested urls."""
    calls = []

    def fake_get(self, url, timeout=None):
        calls.append(url)
        if "p=1" not in url:
            return Resp("")
        path = url.split("/Job/")[1].split(".htm")[0]
        return Resp(f'<li data-jobid="{path}"><a data-test="job-title" href="/job-listing/x?jl={len(calls)}">'
                    f'{path}</a></li>')

    monkeypatch.setattr(requests.Session, "get", fake_get)
    return calls


def test_glassdoor_searches_each_profile_keyword(tmp_path, monkeypatch):
    calls = site(monkeypatch)
    recs = GlassdoorSource({"cache_dir": str(tmp_path)}).fetch(
        {"keywords": ["Jira Administrator", "Product Ops", "gestión de nóminas"]})
    searched = [u.split("/Job/")[1].split(".htm")[0] for u in calls if "p=1" in u]
    assert searched == ["jira-administrator-jobs-SRCH_KO0,18", "product-ops-jobs-SRCH_KO0,11",
                        "gesti%C3%B3n-de-n%C3%B3minas-jobs-SRCH_KO0,18"]
    assert [r["title"] for r in recs] == searched
