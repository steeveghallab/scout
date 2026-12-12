import pytest
from conftest import with_settings
import discovery.sources.passive.hellowork as hw
from discovery.sources.passive.hellowork import HelloWorkSource


def make(tmp_path, max_pages=20):
    return HelloWorkSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                          "limits": {"max_pages_per_source": max_pages}}))


class Resp:
    def __init__(self, ids=(), status_code=200):
        self.ids, self.status_code = ids, status_code

    @property
    def text(self):
        return "".join(f'<a href="/fr-fr/emplois/{i}.html" aria-label="Voir offre de Job {i} à Paris - 75, chez Acme">'
                       f'x</a>' for i in self.ids)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise hw.requests.exceptions.HTTPError(f"{self.status_code} Client Error")


def test_hellowork_searches_every_profile_keyword(tmp_path, monkeypatch):
    """One search per profile keyword, sent as the site's search box sends it; no job family written in the
    code; a job found by two keywords is kept once."""
    own_job = {"Jira Administrator": "11", "Product Ops": "12", "Atlassian Consultant": "13"}
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append((url, dict(params or {})))
        return Resp(["1", own_job[params["k"]]]) if params["p"] == 1 else Resp()

    monkeypatch.setattr(hw.requests, "get", fake_get)
    recs = make(tmp_path).fetch({"keywords": list(own_job)})
    first_pages = [(url, p["k"]) for url, p in asked if p["p"] == 1]
    assert first_pages == [("https://www.hellowork.com/fr-fr/emploi/recherche.html", "Jira Administrator"),
                           ("https://www.hellowork.com/fr-fr/emploi/recherche.html", "Product Ops"),
                           ("https://www.hellowork.com/fr-fr/emploi/recherche.html", "Atlassian Consultant")]
    assert not any("metier_" in url for url, _ in asked)
    assert [r["external_id"] for r in recs] == ["1", "11", "12", "13"]


def paged_site(monkeypatch, pages):
    """A fake site serving `pages` (lists of ids) for any keyword, then empty pages. Returns the pages asked."""
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append(params["p"])
        n = params["p"] - 1
        return Resp(pages[n] if n < len(pages) else ())

    monkeypatch.setattr(hw.requests, "get", fake_get)
    return asked


def test_hellowork_reads_every_page_until_an_empty_page(tmp_path, monkeypatch, capsys):
    """Each next page is asked until the site sends an empty one; the jobs of every page are kept, and the page
    limit is not reported."""
    asked = paged_site(monkeypatch, [["1", "2"], ["3", "4"], ["5"]])
    source = make(tmp_path)
    recs = source.fetch({"keywords": ["Product Ops"]})
    assert asked == [1, 2, 3, 4]
    assert [r["external_id"] for r in recs] == ["1", "2", "3", "4", "5"]
    assert not source.page_limit_reached
    assert "page limit" not in capsys.readouterr().out


def test_hellowork_says_so_when_the_page_limit_stops_a_search(tmp_path, monkeypatch, capsys):
    """A search still going at limits.max_pages_per_source stops there and the run says so."""
    asked = paged_site(monkeypatch, [["1"], ["2"], ["3"]])
    source = make(tmp_path, max_pages=2)
    recs = source.fetch({"keywords": ["Product Ops"]})
    assert asked == [1, 2]
    assert [r["external_id"] for r in recs] == ["1", "2"]
    assert source.page_limit_reached
    assert "page limit" in capsys.readouterr().out


def test_hellowork_reports_a_failed_search(tmp_path, monkeypatch, capsys):
    """A refused search (403) is printed and listed as not fetched, its jobs dropped; the next keyword still
    runs; the partial result is not saved as complete."""
    def fake_get(url, params=None, **kwargs):
        if params["k"] == "Product Ops":
            return Resp(status_code=403)
        return Resp(["7"]) if params["p"] == 1 else Resp()

    monkeypatch.setattr(hw.requests, "get", fake_get)
    source = make(tmp_path)
    recs = source.fetch({"keywords": ["Product Ops", "Scrum Master"]})
    assert [r["external_id"] for r in recs] == ["7"]
    assert [s["search"] for s in source.searches_not_fetched] == ["'Product Ops'"]
    assert "403" in source.searches_not_fetched[0]["reason"]
    assert "Product Ops" in capsys.readouterr().out
    assert make(tmp_path)._load_cache() is None


def test_hellowork_saves_only_a_complete_fetch(tmp_path, monkeypatch):
    """A fetch with every search read is saved, and the next fetch serves it without asking the site."""
    paged_site(monkeypatch, [["1"]])
    make(tmp_path).fetch({"keywords": ["Product Ops"]})
    monkeypatch.setattr(hw.requests, "get", lambda *a, **k: Resp(status_code=500))
    assert [r["external_id"] for r in make(tmp_path).fetch({"keywords": ["Product Ops"]})] == ["1"]


def test_hellowork_sends_a_list_page_once_more_after_a_lost_connection(tmp_path, monkeypatch, capsys):
    """A lost connection on a list page is sent once more through send_retrying, after the site's wait, with
    the shared message; the page's jobs are kept."""
    import discovery.base as base
    waits, calls = [], []
    monkeypatch.setattr(base.time, "sleep", waits.append)

    def fake_get(url, params=None, **kwargs):
        calls.append(params["p"])
        if len(calls) == 1:
            raise hw.requests.exceptions.ConnectionError("Connection aborted.")
        return Resp(["1"]) if params["p"] == 1 else Resp()

    monkeypatch.setattr(hw.requests, "get", fake_get)
    source = HelloWorkSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 3},
                                            "limits": {"max_pages_per_source": 20}}))
    recs = source.fetch({"keywords": ["Product Ops"]})
    assert calls == [1, 1, 2]
    assert [r["external_id"] for r in recs] == ["1"]
    assert waits and waits[0] == pytest.approx(3, abs=0.1)
    assert "lost the connection to www.hellowork.com" in capsys.readouterr().out
    assert not source.searches_not_fetched
