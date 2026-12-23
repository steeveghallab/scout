import pytest
import requests

from conftest import with_settings
from discovery import base
import discovery.sources.passive.kairosds as kd
from discovery.sources.passive.kairosds import KairosDsSource

def _card(href, title, category, location, when):
    """One job card as the site shows it: each field after its icon; a field may be missing."""
    fields = "".join(f'<p class="kt-widget4__text"><i class="la {icon}"></i> {text}</p>'
                     for icon, text in (("la-tag", category), ("la-map-marker", location), ("la-clock-o", when))
                     if text)
    return (f'<div class="kt-widget4__info"><a class="kt-widget4__username vb-job-title" href="{href}">'
            f'{title}</a><div style="display: flex">{fields}</div></div>')


_PAGE = ('<html><body><section id="jobs-1">'
         + _card("/administrativa-AbC123xy/", "Administrativa", "Administracion", "Barcelona", "hace 3 dias")
         + "</section></body></html>").encode()
PROFILE = {"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30}


class Resp:
    headers = {"Content-Type": "text/html; charset=utf-8"}

    def __init__(self, status=200, content=b""):
        self.status_code, self.content, self.text = status, content, content.decode()

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


def make(tmp_path):
    return KairosDsSource(with_settings({"cache_dir": str(tmp_path)}))


def test_a_fetch_that_read_the_page_is_marked_complete(tmp_path, monkeypatch):
    monkeypatch.setattr(kd.requests, "get", lambda *a, **k: Resp(200, _PAGE))
    src = make(tmp_path)
    records = src.fetch({})
    assert [r["title"] for r in records] == ["Administrativa"]
    assert src.fetch_completed is True


def test_a_timed_out_request_is_an_error_and_leaves_the_fetch_not_complete(tmp_path, monkeypatch):
    def timeout(*a, **k):
        raise requests.exceptions.Timeout("read timed out")
    monkeypatch.setattr(kd.requests, "get", timeout)
    src = make(tmp_path)
    with pytest.raises(RuntimeError, match="error: read timed out"):
        src.fetch({})
    assert src.fetch_completed is False


def test_a_list_over_its_time_limit_is_not_asked_for_and_ends_kairosds_in_error(monkeypatch, tmp_path, capsys):
    """P404 (R12, S18): the list page is kairosds' one search; past limits.stop_search_after_seconds before
    its request, no request is sent, the search is printed and listed as not fetched; kairosds, with no
    other search, ends in error and caches nothing."""
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = []

    def get(url, **kwargs):
        asked.append(url)
        return Resp(200, _PAGE)

    monkeypatch.setattr(kd.requests, "get", get)
    src = make(tmp_path)
    with pytest.raises(RuntimeError, match=r"stopped: time limit 300s"):
        src.fetch({})
    assert asked == []
    assert [s["search"] for s in src.searches_not_fetched] == ["job list"]
    assert "search job list stopped after 300s" in capsys.readouterr().out
    assert not list(tmp_path.glob("*.json"))
    assert src.fetch_completed is False


def test_fields_read_by_their_icon_and_work_mode_from_the_job(tmp_path, monkeypatch):
    """A card with no category keeps its place and date; "Madrid (Híbrido)" is hybrid and dropped for
    Barcelona; "Remoto" is remote and kept."""
    page = ('<html><body><section id="jobs-1">'
            + _card("/cloud-engineer-ai-AbC123xy/", "Cloud Engineer AI", "", "Remoto", "hace 8 horas")
            + _card("/scrum-master-DeF456zw/", "Scrum Master", "Agile", "Madrid (Híbrido)", "hace 8 días")
            + "</section></body></html>").encode()
    monkeypatch.setattr(kd.requests, "get", lambda *a, **k: Resp(200, page))
    src = make(tmp_path)
    src._fetch_description = lambda url, selector=None: "Proyecto para cliente del sector banca."
    remote, hybrid = [src.normalize(r) for r in src.fetch({})]

    assert (remote["location"], remote["remote"], remote["tags"]) == ("Remoto", True, ["remote"])
    assert remote["raw_data"]["date_raw"] == "hace 8 horas"
    assert src._matches_profile(remote, PROFILE)

    assert (hybrid["location"], hybrid["remote"], hybrid["tags"]) == ("Madrid (hybrid)", False, ["hybrid", "Agile"])
    assert not src._matches_profile(hybrid, PROFILE)


def test_the_list_and_job_pages_are_spaced_as_the_wait_list_says(monkeypatch, tmp_path):
    """P145 (R11, S8): the list, then each job page, on the same host: each request waits the source's
    wait_seconds."""
    now = [1000.0]
    monkeypatch.setattr(base.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(base.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    page = ('<html><body><section id="jobs-1">'
            + _card("/administrativa-AbC123xy/", "Administrativa", "Administracion", "Barcelona", "hace 3 dias")
            + _card("/scrum-master-DeF456zw/", "Scrum Master", "Agile", "Remoto", "hace 8 dias")
            + "</section></body></html>").encode()
    asked = []

    def get(url, **kwargs):
        asked.append(now[0])
        return Resp(200, page)

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(KairosDsSource, "_matches_profile", lambda self, job, profile: True)
    src = KairosDsSource(with_settings({"cache_dir": str(tmp_path), "sources": {"kairosds": {"wait_seconds": 3}}}))
    src.run({"_name": "SG_test", "languages": ["es"]})
    assert asked == [1000, 1003, 1006]


def _normalized(tmp_path, monkeypatch, location, when, description, job_page=None):
    """The one job of a list whose card has `location` and `when`, its job page giving `description` and the
    page's own data `job_page`."""
    page = ('<html><body><section id="jobs-1">'
            + _card("/tecnico-grc-vRceg8WjTxAm/", "Técnico GRC", "Data&IA", location, when)
            + "</section></body></html>").encode()
    monkeypatch.setattr(kd.requests, "get", lambda *a, **k: Resp(200, page))
    src = make(tmp_path)
    src._fetch_description = lambda url, selector=None: description
    if job_page is not None:
        src._job_pages[kd._BASE_URL + "/tecnico-grc-vRceg8WjTxAm/"] = job_page
    return src, src.normalize(src.fetch({})[0])


def test_a_hybrid_job_listed_as_remote_takes_the_town_its_ad_names(tmp_path, monkeypatch):
    """P528 (§3): the card says "Remoto", the ad says where the hybrid job is: that town is its place, so a
    hybrid job in Madrid is dropped for Barcelona and one in Barcelona is kept; a remote job asking for an
    office visit once a month stays remote."""
    _, mallorca = _normalized(tmp_path, monkeypatch, "Remoto", "hace 12 días",
                              "Modelo de trabajo remoto. Residencia en  Mallorca  con disponibilidad para "
                              "modelo híbrido (1 día/semana en oficina).")
    assert (mallorca["location"], mallorca["remote"]) == ("Mallorca (hybrid)", False)

    src, madrid = _normalized(tmp_path, monkeypatch, "Remoto", "hace 12 días",
                              "Residencia en Madrid con disponibilidad para modelo híbrido (2 días/semana en "
                              "oficina).")
    assert madrid["location"] == "Madrid (hybrid)"
    assert not src._matches_profile(madrid, PROFILE)

    src, barcelona = _normalized(tmp_path, monkeypatch, "Remoto", "hace 12 días",
                                 "Residencia en Barcelona con disponibilidad para modelo híbrido (1 día/semana "
                                 "en oficina).")
    assert barcelona["location"] == "Barcelona (hybrid)"
    assert src._matches_profile(barcelona, PROFILE)

    src, remote = _normalized(tmp_path, monkeypatch, "Remoto", "hace 12 días",
                              "Modalidad remota con disponibilidad para asistir a oficinas de Pozuelo de "
                              "Alarcón una vez al mes.")
    assert (remote["location"], remote["remote"]) == ("Remoto", True)


def test_an_on_site_job_listed_as_remote_takes_the_town_its_ad_names(tmp_path, monkeypatch):
    """P642 (R9): the card says "Remoto", the ad says the job is at a client's site all week: it is on-site, in the
    town the ad names."""
    _, job = _normalized(tmp_path, monkeypatch, "Remoto", "hace 12 días",
                         "Residencia en Madrid. Trabajo en las instalaciones del cliente cinco días a la semana.")
    assert (job["location"], job["remote"]) == ("Madrid", False)


def test_the_date_is_the_job_pages_own_date_when_it_gives_one(tmp_path, monkeypatch):
    """P529: "hace 12 días" is rounded; the job page's JobPosting datePosted is the job's date. With no
    page date, the list's relative date."""
    _, job = _normalized(tmp_path, monkeypatch, "Remoto", "hace 12 días", "Modelo de trabajo 100% remoto.",
                         {"@type": "JobPosting", "datePosted": "2026-11-06"})
    assert job["date_posted"] == "2026-11-06"

    _, job = _normalized(tmp_path, monkeypatch, "Remoto", "hace 12 días", "Modelo de trabajo 100% remoto.")
    assert job["date_posted"] == kd.relative_date("hace 12 días")


def test_a_list_page_with_no_job_says_which_kind_of_answer_it_was(tmp_path, monkeypatch, capsys):
    """P582 (R10, S54): a list page with the site's own "No se han encontrado ofertas" is named the site's own
    "no results"; a page with no job card and no such text is named a page with no job list, and the site's
    check page ("Just a moment...", sent with a 403) a check or refusal page, each search not fetched; a page with
    jobs is named nothing."""
    pages = iter([b"<html><body><section id='jobs-1'><p>No se han encontrado ofertas</p></section></body></html>",
                  b"<html><body><p>Mantenimiento</p></body></html>"])
    monkeypatch.setattr(kd.requests, "get", lambda *a, **k: Resp(200, next(pages)))

    no_results = make(tmp_path / "a")
    assert no_results.fetch({}) == []
    assert no_results.empty_answers == [{"search": "job list", "kind": base.SITE_NO_RESULTS}]
    assert 'job list: no job, the site\'s own "no results"' in capsys.readouterr().out

    no_list = make(tmp_path / "b")
    with pytest.raises(RuntimeError, match=base.NO_JOB_LIST):
        no_list.fetch({})
    assert no_list.empty_answers == [{"search": "job list", "kind": base.NO_JOB_LIST}]
    assert [s["search"] for s in no_list.searches_not_fetched] == ["job list"]
    assert no_list.fetch_completed is False

    refused = make(tmp_path / "d")
    monkeypatch.setattr(kd.requests, "get", lambda *a, **k: Resp(
        403, b"<!DOCTYPE html><html><head><title>Just a moment...</title></head></html>"))
    with pytest.raises(RuntimeError, match="HTTP 403, check or refusal page"):
        refused.fetch({})
    assert refused.empty_answers == [{"search": "job list", "kind": base.REFUSAL_PAGE}]
    assert refused.fetch_completed is False

    monkeypatch.setattr(kd.requests, "get", lambda *a, **k: Resp(200, _PAGE))
    with_jobs = make(tmp_path / "c")
    assert [r["title"] for r in with_jobs.fetch({})] == ["Administrativa"]
    assert with_jobs.empty_answers == []
