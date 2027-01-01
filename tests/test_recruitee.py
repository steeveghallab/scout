"""P193: a company whose list is not read (HTTP error, a careers page with no list of offers) is printed and listed
as not fetched; the other companies are kept; nothing is cached.
P302: every company read marks the fetch complete; a failed company or a stop at max_jobs_per_source does not.
P413: a company search past its time limit is stopped and printed.
P192: the ad's words decide the work mode first; when they say nothing, the site's work models do.
P513: every place of an offer is in its location; it is near when one of them is.
P503: the jobs are read from the company's careers site (no token); the date from each job's page.
P516: a salary not per year is a tag.
P592 (R10, S54): a company's answer with no job says which kind it was. Fake site, no network."""
import html
import json

from conftest import with_settings
from storage import db
from fetch import base
from discovery.sources.passive import recruitee


SG = {"locations": ["Barcelona, Spain", "Remote"], "nearby_km": 30}


class Resp:
    def __init__(self, text="", status_code=200, url=""):
        self.text, self.status_code, self.url = text, status_code, url
        self.content, self.headers = text.encode("utf-8"), {"Content-Type": "text/html; charset=utf-8"}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise recruitee.requests.exceptions.HTTPError(f"{self.status_code} Client Error")


def offer(i, title, lang="en", **fields):
    """One offer as a careers page lists it: its texts per language, its places by id."""
    texts = {"title": title, "descriptionHtml": "<p>Join our team.</p>", "country": "Spain"}
    return {"id": 9000 + i, "externalId": i, "slug": f"job-{i}", "guid": f"g{i}", "primaryLangCode": lang,
            "translations": {lang: texts}, **fields}


def careers_page(token, offers, locations=(), departments=()):
    props = {"appConfig": {"site": {"host": f"{token}.recruitee.com", "subdomain": token, "primaryLangCode": "en"},
                           "offers": offers, "locations": list(locations), "departments": list(departments)}}
    return Resp(f'<div data-component="PublicApp" data-props="{html.escape(json.dumps(props))}"></div>')


def job_page(posted):
    ld = json.dumps({"@context": "https://schema.org", "@type": "JobPosting", "datePosted": posted})
    return Resp(f'<script type="application/ld+json">{ld}</script><main>An ad long enough to be read as one.</main>')


def site(monkeypatch, answers=None, posted="2026-10-06"):
    """A fake service: companies a, b and c, each listing two offers; `answers` {token: Resp} replaces a company's
    careers page. Every job page gives `posted` as its date."""
    monkeypatch.setattr(recruitee, "DEFAULT_TOKENS", {"a": "A", "b": "B", "c": "C"})
    asked = []

    def fake_get(url, **kwargs):
        token = url.split("//")[1].split(".")[0]
        if "/o/" in url:
            return job_page(posted)
        asked.append(token)
        return (answers or {}).get(token) or careers_page(token, [offer(i, f"Job {token}.{i}") for i in range(2)])

    monkeypatch.setattr(recruitee.requests, "get", fake_get)
    return asked


def make(tmp_path, config=None):
    return recruitee.RecruiteeSource(with_settings({"cache_dir": str(tmp_path),
                                                     "waits": {"pause_between_requests_seconds": 0},
                                                     **(config or {})}))


def read(tmp_path, monkeypatch, *offers, locations=()):
    """The jobs of company a's careers page listing `offers`, normalized with their job pages loaded."""
    site(monkeypatch, {"a": careers_page("a", list(offers), locations)})
    monkeypatch.setattr(recruitee, "DEFAULT_TOKENS", {"a": "A"})
    source = make(tmp_path)
    return source, [source.normalize(raw) for raw in source.fetch({})]


def test_a_failed_company_is_reported_and_not_saved(tmp_path, monkeypatch, capsys):
    site(monkeypatch, {"a": Resp(status_code=404), "b": Resp("<html>No such careers site</html>")})
    source = make(tmp_path)
    recs = source.fetch({})
    assert [r["_token"] for r in recs] == ["c", "c"]
    assert [s["search"] for s in source.searches_not_fetched] == ["company a", "company b"]
    assert "404" in source.searches_not_fetched[0]["reason"]
    assert source.searches_not_fetched[1]["reason"] == f"error: {base.NO_JOB_LIST}"
    out = capsys.readouterr().out
    assert "search company a failed" in out and "search company b failed" in out
    assert make(tmp_path)._load_cache() is None


def test_a_fetch_that_read_every_company_is_marked_complete(tmp_path, monkeypatch):
    site(monkeypatch)
    source = make(tmp_path)
    assert len(source.fetch({})) == 6
    assert source.fetch_completed is True
    assert len(make(tmp_path)._load_cache()) == 6

    site(monkeypatch, {"b": Resp(status_code=500)})
    failed = make(tmp_path / "failed")
    failed.fetch({})
    assert failed.fetch_completed is False

    site(monkeypatch)
    capped = make(tmp_path / "capped")
    capped.enough_jobs = lambda records: len(records) >= 2
    assert len(capped.fetch({})) == 2
    assert capped.fetch_completed is False


def test_recruitee_stops_a_search_over_its_time_limit(tmp_path, monkeypatch, capsys):
    clock = iter(range(0, 10**6, 1000))
    monkeypatch.setattr(base.time, "monotonic", lambda: float(next(clock)))
    asked = site(monkeypatch)
    source = make(tmp_path, {"limits": {"stop_search_after_seconds": 300}})
    assert source.fetch({}) == []
    assert asked == []
    assert [s["search"] for s in source.searches_not_fetched] == ["company a", "company b", "company c"]
    assert "search company a stopped after 300s" in capsys.readouterr().out
    assert source.fetch_completed is False
    assert make(tmp_path)._load_cache() is None


def test_the_jobs_are_read_from_the_companys_careers_site(tmp_path, monkeypatch):
    barcelona = {"id": 7, "translations": {"en": {"city": "Barcelona", "country": "Spain"}}}
    ops = offer(1, "Product Ops Manager", locationIds=[7], hybrid=True, departmentId=3, tags=["JR1"],
                employmentType="fulltime_permanent", experience="mid_level", category="internet",
                salary={"min": 50000.0, "max": 60000.0, "currency": "EUR", "period": "year"})
    ops["translations"]["en"]["requirementsHtml"] = "<ul><li>Jira</li></ul>"
    ops["translations"]["de"] = {"title": "Product Ops Manager (m/w/d)", "descriptionHtml": "<p>Komm zu uns.</p>"}
    site(monkeypatch, {"a": careers_page("a", [ops], [barcelona],
                                         [{"id": 3, "translations": {"en": {"name": "Operations"}}}])})
    monkeypatch.setattr(recruitee, "DEFAULT_TOKENS", {"a": "A"})
    source = make(tmp_path)
    [raw] = source.fetch({})
    job = source.normalize(raw)
    assert job["external_id"] == "1"                              # the offer's id, as the feed gave it
    assert job["title"] == "Product Ops Manager"                  # the site's language when the offer has it
    assert job["description"] == "Join our team.\n\nJira"
    assert (job["location"], job["remote"]) == ("Barcelona, Spain (hybrid)", False)
    assert job["url"] == "https://a.recruitee.com/o/job-1"
    assert job["apply_url"] == "https://a.recruitee.com/o/job-1/c/new"
    assert job["contact_email"] == "job.g1@a.recruitee.com"
    assert (job["salary_min"], job["salary_max"], job["salary_currency"]) == (50000.0, 60000.0, "EUR")
    assert job["tags"] == ["JR1", "Operations", "fulltime_permanent", "mid_level", "internet", "hybrid"]
    assert job["date_posted"] == "2026-10-06"                     # from the job page
    assert job["raw_data"] == {**raw, "job_page": {"@context": "https://schema.org", "@type": "JobPosting",
                                                   "datePosted": "2026-10-06"}}   # the offer whole, its page's JSON-LD

    only_spanish = offer(2, "Ejecutivo de ventas", lang="es")    # the offer's own language otherwise
    _, [job] = read(tmp_path / "es", monkeypatch, only_spanish)
    assert (job["title"], job["location"]) == ("Ejecutivo de ventas", "Spain")


def test_the_ads_words_and_the_sites_work_model_decide_the_work_mode(tmp_path, monkeypatch):
    runs = iter(range(10))

    def job(city, country, ad, **models):
        o = offer(1, "Product Ops Manager", locationIds=[7], **models)
        o["translations"]["en"]["descriptionHtml"] = ad
        place = {"id": 7, "translations": {"en": {"city": city, "country": country}}}
        source, [normalized] = read(tmp_path / str(next(runs)), monkeypatch, o, locations=[place])
        return source, normalized

    source, hybrid_ad = job("Madrid", "Spain", "Hybrid work: two days a week in our Madrid office.", remote=True)
    assert (hybrid_ad["remote"], hybrid_ad["location"]) == (False, "Madrid, Spain (hybrid)")
    assert "hybrid" in hybrid_ad["tags"]
    assert source._matches_profile(hybrid_ad, SG) is False      # marked remote, the ad says hybrid, far away

    source, hybrid = job("Barcelona", "Spain", "Join our team.", hybrid=True)
    assert (hybrid["remote"], hybrid["location"]) == (False, "Barcelona, Spain (hybrid)")
    assert source._matches_profile(hybrid, SG) is True

    source, either = job("Madrid", "Spain", "Join our team.", remote=True, hybrid=True)   # several models: remote
    assert (either["remote"], "hybrid" in either["tags"]) == (True, False)
    assert source._matches_profile(either, SG) is True

    source, remote_ad = job("Berlin", "Germany", "This is a 100% remote position.", onSite=True)
    assert remote_ad["remote"] is True
    assert source._matches_profile(remote_ad, SG) is False      # remote in Germany only

    source, on_site = job("Barcelona", "Spain", "Join our team.", onSite=True)
    assert (on_site["remote"], on_site["location"], on_site["tags"]) == (False, "Barcelona, Spain", [])


def test_every_place_of_an_offer_is_in_its_location(tmp_path, monkeypatch):
    def place(i, city, country):
        return {"id": i, "translations": {"en": {"city": city, "country": country}}}

    places = [place(1, "Madrid", "Spain"), place(2, "Barcelona", "Spain"), place(3, "Barcelona", "Spain"),
              place(4, "Berlin", "Germany")]
    source, [near, far] = read(tmp_path, monkeypatch,
                               offer(1, "Product Ops Manager", hybrid=True, locationIds=[1, 2, 3]),
                               offer(2, "Product Ops Manager", hybrid=True, locationIds=[1, 4]),
                               locations=places)
    assert near["location"] == "Madrid, Spain; Barcelona, Spain (hybrid)"
    assert source._matches_profile(near, SG) is True
    assert source._matches_profile(far, SG) is False
    _, [own] = read(tmp_path / "own", monkeypatch, offer(3, "Job", city="Barcelona"))
    assert own["location"] == "Barcelona, Spain"                 # no list of places: the offer's own


def test_a_salary_not_per_year_is_a_tag(tmp_path, monkeypatch):
    _, [yearly, monthly] = read(tmp_path, monkeypatch,
                                offer(1, "Job", salary={"min": 50000.0, "max": 60000.0, "currency": "EUR",
                                                        "period": "year"}),
                                offer(2, "Job", salary={"min": 5500.0, "max": 9000.0, "currency": "EUR",
                                                        "period": "month"}))
    assert (yearly["salary_min"], yearly["salary_max"], yearly["salary_currency"]) == (50000.0, 60000.0, "EUR")
    assert (monthly["salary_min"], monthly["salary_max"], monthly["salary_currency"]) == (None, None, None)
    assert "EUR 5500–9000 per month" in monthly["tags"]


def test_a_loose_remote_flag_is_tagged(tmp_path, monkeypatch):
    """V37.3: remote offered with hybrid or on-site is loose; remote as the only work model is clear."""
    _, [either] = read(tmp_path / "1", monkeypatch, offer(1, "Product Ops Manager", remote=True, hybrid=True))
    _, [only] = read(tmp_path / "2", monkeypatch, offer(2, "Product Ops Manager", remote=True))
    assert (either["remote"], "loose_remote" in either["tags"], db.listing_values(either)[1]) == (
        True, True, '["unknown"]')
    assert (only["remote"], "loose_remote" in only["tags"], db.listing_values(only)[1]) == (True, False, '["remote"]')


def test_a_company_with_no_job_says_which_kind_of_answer_it_was(tmp_path, monkeypatch, capsys):
    """P592 (R10, S54): a careers page whose list of offers is empty (the live companies sandbox, demo2) is read and
    named an empty data list; a page with no list of offers (an unknown company: Recruitee's homepage) is named so
    and listed as not fetched; a company with jobs is named nothing."""
    site(monkeypatch, {"b": careers_page("b", []), "c": Resp("<title>Tellent Recruitee</title>")})
    source = make(tmp_path)
    assert [r["_token"] for r in source.fetch({})] == ["a", "a"]
    assert source.empty_answers == [{"search": "company b", "kind": base.EMPTY_DATA_LIST},
                                    {"search": "company c", "kind": base.NO_JOB_LIST}]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("company c", f"error: {base.NO_JOB_LIST}")]
    assert "company b: no job, empty data list" in capsys.readouterr().out
