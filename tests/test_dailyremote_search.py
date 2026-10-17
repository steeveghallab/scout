from conftest import with_settings
import discovery.sources.passive.dailyremote as dr
from discovery.sources.passive.dailyremote import DailyremoteSource


def make(tmp_path, max_pages=20):
    return DailyremoteSource(with_settings({"cache_dir": str(tmp_path), "waits": {"pause_between_requests_seconds": 0},
                                            "limits": {"max_pages_per_source": max_pages}}))


class Resp:
    def __init__(self, ids=(), status_code=200, html=None):
        self.ids, self.status_code, self.html = ids, status_code, html

    @property
    def text(self):
        return self.html if self.html is not None else "".join(f'<article class="lst-card" data-id="{i}"><h2 class="lst-card__title">'
                       f'<a href="/remote-job/job-{i}">Job {i}</a></h2></article>' for i in self.ids)

    def raise_for_status(self):
        pass


def test_dailyremote_searches_every_profile_keyword(tmp_path, monkeypatch):
    """One search per profile keyword, sent as the site's search box sends it, on the list of all remote
    jobs; no category list; a job found by two keywords is kept once."""
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append((url, dict(params or {})))
        if params["page"] > 1:   # past the last page the site sends back to page 1
            return Resp(status_code=302)
        return Resp(["1", params["search"]])

    monkeypatch.setattr(dr.requests, "get", fake_get)
    recs = make(tmp_path).fetch({"keywords": ["Jira Administrator", "Product Ops", "Atlassian Consultant"]})
    first_pages = [(url, p["search"]) for url, p in asked if p["page"] == 1]
    assert first_pages == [("https://dailyremote.com/remote-jobs", "Jira Administrator"),
                           ("https://dailyremote.com/remote-jobs", "Product Ops"),
                           ("https://dailyremote.com/remote-jobs", "Atlassian Consultant")]
    assert not any("remote-product-jobs" in url for url, _ in asked)
    assert [r["external_id"] for r in recs] == ["1", "Jira Administrator", "Product Ops", "Atlassian Consultant"]


def paged_site(monkeypatch, pages):
    """A fake site serving `pages` (lists of ids) for any keyword; past the last page it redirects to page 1,
    as the site does. Returns the pages asked."""
    asked = []

    def fake_get(url, params=None, **kwargs):
        asked.append(params["page"])
        n = params["page"] - 1
        return Resp(pages[n]) if n < len(pages) else Resp(status_code=302)

    monkeypatch.setattr(dr.requests, "get", fake_get)
    return asked


def test_dailyremote_reads_every_page_until_the_site_sends_back_to_page_1(tmp_path, monkeypatch, capsys):
    """Each next page is asked until the site redirects; the jobs of every page are kept, and the page
    limit is not reported."""
    asked = paged_site(monkeypatch, [["1", "2"], ["3", "4"], ["5"]])
    source = make(tmp_path)
    recs = source.fetch({"keywords": ["Product Ops"]})
    assert asked == [1, 2, 3, 4]
    assert [r["external_id"] for r in recs] == ["1", "2", "3", "4", "5"]
    assert not source.page_limit_reached
    assert "page limit" not in capsys.readouterr().out


def test_dailyremote_says_so_when_the_page_limit_stops_a_search(tmp_path, monkeypatch, capsys):
    """A search still going at limits.max_pages_per_source stops there and the run says so."""
    asked = paged_site(monkeypatch, [["1"], ["2"], ["3"]])
    source = make(tmp_path, max_pages=2)
    recs = source.fetch({"keywords": ["Product Ops"]})
    assert asked == [1, 2]
    assert [r["external_id"] for r in recs] == ["1", "2"]
    assert source.page_limit_reached
    assert "page limit" in capsys.readouterr().out


def test_dailyremote_saves_the_card_summary_as_the_description(tmp_path, monkeypatch):
    """The summary a job card shows is kept in the raw record and saved as the job's description; a card
    with no summary gives no description."""
    card = ('<article class="lst-card" data-id="{id}"><h2 class="lst-card__title"><a href="/remote-job/job-{id}">'
            'Job {id}</a></h2>{summary}</article>')
    page = (card.format(id="1", summary='<p class="lst-card__summary"> Facilitate Agile ceremonies\n and coach teams. </p>')
            + card.format(id="2", summary=""))

    def fake_get(url, params=None, **kwargs):
        return Resp(status_code=302) if params["page"] > 1 else Resp(html=page)

    monkeypatch.setattr(dr.requests, "get", fake_get)
    source = make(tmp_path)
    source._defer_details = True   # no job page loaded
    one, two = source.fetch({"keywords": ["Scrum Master"]})
    assert one["summary"] == "Facilitate Agile ceremonies and coach teams."
    assert source.normalize(one)["description"] == "Facilitate Agile ceremonies and coach teams."
    assert source.normalize(two)["description"] is None
