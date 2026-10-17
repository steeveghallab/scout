from conftest import with_settings
from discovery.sources.passive.workable import WorkableSource


def test_the_city_is_searched_without_its_country(tmp_path, monkeypatch):
    """P332: "Madrid, Spain" is searched as "Madrid"."""
    source = WorkableSource(with_settings({"cache_dir": str(tmp_path)}))
    searches = []
    monkeypatch.setattr(source, "_get", lambda params: searches.append(params) or {"jobs": []})
    source._fetch_search({"keywords": ["scrum"], "locations": ["Madrid, Spain", "Remote"]})
    assert [s.get("location") for s in searches] == [None, "Madrid"]
