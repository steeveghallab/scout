import json
import re

from conftest import with_settings
import discovery.sources.passive.wellfound as wf
from discovery.sources.passive.wellfound import WellfoundSource


def page_html(ids, role=None):
    """A Wellfound page: the remote jobs of `role`, or (role None) the list of all remote jobs, where the site
    sends a role it does not have."""
    data = {f"JobListingSearchResult:{i}": {"id": i, "title": f"Job {i}"} for i in ids}
    next_data = {"page": "/seoLanding/roleRemoteSearch" if role else "/seoLanding/remoteSearch",
                 "query": {"role": role} if role else {},
                 "props": {"pageProps": {"apolloState": {"data": data}}}}
    return f'<script id="__NEXT_DATA__">{json.dumps(next_data)}</script>'


def test_wellfound_searches_every_profile_keyword(tmp_path, monkeypatch, capsys):
    """One role page per profile keyword, no role written in the code; a keyword the site has no role for is
    reported and the jobs of the page it lands on are not kept; a job found by two keywords is kept once."""
    roles = {"scrum-master": ["1", "11"], "agile-coach": ["1", "12"]}
    asked = []

    def fake_fetch_rendered(url, **kwargs):
        asked.append(url)
        role, page = re.match(r"https://wellfound\.com/role/r/([^?]+)\?remote=true&page=(\d+)$", url).groups()
        if role not in roles:
            return page_html(["99"])
        return page_html(roles[role] if page == "1" else [], role)

    monkeypatch.setattr(wf, "fetch_rendered", fake_fetch_rendered)
    source = WellfoundSource(with_settings({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 20}}))
    recs = source.fetch({"keywords": ["Scrum Master", "Product Ops", "Agile Coach"], "locations": ["Remote"]})
    assert [url for url in asked if url.endswith("page=1")] == [
        "https://wellfound.com/role/r/scrum-master?remote=true&page=1",
        "https://wellfound.com/role/r/product-ops?remote=true&page=1",
        "https://wellfound.com/role/r/agile-coach?remote=true&page=1"]
    assert not any("product-manager" in url for url in asked)
    assert [r["id"] for r in recs] == ["1", "11", "12"]
    assert "'Product Ops'" in capsys.readouterr().out


def place_page_html(ids, role=None, place=None):
    """A Wellfound role-and-place page; the site drops `role` (a role it does not have) or `place` (a place it
    does not have) from the page's query and shows another list."""
    data = {f"JobListingSearchResult:{i}": {"id": i, "title": f"Job {i}"} for i in ids}
    query = {k: v for k, v in (("role", role), ("location", place)) if v}
    next_data = {"page": "/seoLanding/roleLocationSearch", "query": query,
                 "props": {"pageProps": {"apolloState": {"data": data}}}}
    return f'<script id="__NEXT_DATA__">{json.dumps(next_data)}</script>'


def test_wellfound_searches_the_country_of_each_profile_city_and_remote_only_when_wanted(tmp_path, monkeypatch, capsys):
    """Per keyword: the role's page in the country of each profile city (its nearby towns are in it), then the
    role's remote page only when the profile's locations include Remote; a country the site has no page for
    is reported and the jobs of the page it lands on are not kept; a job found twice is kept once."""
    countries = {"spain": ["1", "2"], "united-states": ["3"]}
    remote = ["2", "4"]
    asked = []

    def fake_fetch_rendered(url, **kwargs):
        asked.append(url)
        m = re.match(r"https://wellfound\.com/role/l/product-manager/([^?]+)\?page=(\d+)$", url)
        if m:
            place, page = m.groups()
            if place not in countries:
                return place_page_html(["99"], role="product-manager")
            return place_page_html(countries[place] if page == "1" else [], "product-manager", place)
        page = re.match(r"https://wellfound\.com/role/r/product-manager\?remote=true&page=(\d+)$", url).group(1)
        return page_html(remote if page == "1" else [], "product-manager")

    monkeypatch.setattr(wf, "fetch_rendered", fake_fetch_rendered)
    settings = {"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 20}}
    recs = WellfoundSource(with_settings(settings)).fetch(
        {"keywords": ["Product Manager"],
         "locations": ["Barcelona, Spain", "Sitges, Spain", "Atlantis, Narnia", "San Diego, California, United States",
                       "Remote"]})
    assert [url for url in asked if url.endswith("page=1")] == [
        "https://wellfound.com/role/l/product-manager/spain?page=1",
        "https://wellfound.com/role/l/product-manager/narnia?page=1",
        "https://wellfound.com/role/l/product-manager/united-states?page=1",
        "https://wellfound.com/role/r/product-manager?remote=true&page=1"]
    assert [r["id"] for r in recs] == ["1", "2", "3", "4"]
    assert "'Product Manager' in Narnia" in capsys.readouterr().out

    asked.clear()
    WellfoundSource(with_settings({**settings, "cache_dir": str(tmp_path / "2")})).fetch(
        {"keywords": ["Product Manager"], "locations": ["Barcelona, Spain"]})
    assert [url for url in asked if url.endswith("page=1")] == ["https://wellfound.com/role/l/product-manager/spain?page=1"]
