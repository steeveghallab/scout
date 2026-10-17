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
    recs = source.fetch({"keywords": ["Scrum Master", "Product Ops", "Agile Coach"]})
    assert [url for url in asked if url.endswith("page=1")] == [
        "https://wellfound.com/role/r/scrum-master?remote=true&page=1",
        "https://wellfound.com/role/r/product-ops?remote=true&page=1",
        "https://wellfound.com/role/r/agile-coach?remote=true&page=1"]
    assert not any("product-manager" in url for url in asked)
    assert [r["id"] for r in recs] == ["1", "11", "12"]
    assert "'Product Ops'" in capsys.readouterr().out
