"""V4.9: himalayas, remotive and weworkremotely stop at the profile's `max_jobs_per_source` kept jobs.
Fake site of 3 pages, 3 kept jobs each; no network."""
import pytest

from discovery.sources.passive import himalayas, remotive, weworkremotely


class _Response:
    def __init__(self, data=None, content=b""):
        self._data, self.content = data, content

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


def _himalayas_page(n):
    """A full page (100 jobs, so the plugin asks for the next one), 3 of them kept."""
    return _Response({"jobs": [{"guid": f"https://himalayas.app/{n}/{i}", "title": f"{'keep' if i < 3 else 'drop'} {n}.{i}"}
                               for i in range(100)]})


def _remotive_page(n):
    return _Response({"jobs": [{"id": f"{n}.{i}", "title": f"keep {n}.{i}"} for i in range(3)]})


def _weworkremotely_page(n):
    items = "".join(f"<item><title>Acme: keep {n}.{i}</title><link>https://weworkremotely.com/{n}/{i}</link></item>"
                    for i in range(3))
    return _Response(content=f'<?xml version="1.0"?><rss version="2.0"><channel>{items}</channel></rss>'.encode())


SOURCES = {
    # module, source class, its page list to fake (3 values), the fake page of request n
    "himalayas": (himalayas, himalayas.HimalayasSource, None, _himalayas_page),
    "remotive": (remotive, remotive.RemotiveSource, "_CATEGORIES", _remotive_page),
    "weworkremotely": (weworkremotely, weworkremotely.WeworkremotelySource, "_FEEDS", _weworkremotely_page),
}


def run(name, profile, monkeypatch, tmp_path):
    module, cls, pages_attr, page = SOURCES[name]
    requests_made = []

    def fake_get(url, params=None, **kwargs):
        requests_made.append(url)
        return page(len(requests_made))

    monkeypatch.setattr(module.requests, "get", fake_get)
    if pages_attr:
        monkeypatch.setattr(module, pages_attr, ["https://site.com/1", "https://site.com/2", "https://site.com/3"])
    monkeypatch.setattr(cls, "_matches_profile", lambda self, job, profile: "keep" in job["title"])
    source = cls({"cache_dir": str(tmp_path), "limits": {"max_pages_per_source": 3}})
    return requests_made, source.run(profile)


# himalayas: 1 keyword of 3 pages; remotive: 3 categories; weworkremotely: 3 feeds.
PROFILE = {"_name": "SG_test", "keywords": ["Product Ops"]}


@pytest.mark.parametrize("name", SOURCES)
def test_a_source_stops_after_the_page_that_reaches_max_jobs_per_source(name, monkeypatch, tmp_path):
    requests_made, jobs = run(name, {**PROFILE, "max_jobs_per_source": 5}, monkeypatch, tmp_path)
    assert len(requests_made) == 2
    assert len(jobs) == 5


@pytest.mark.parametrize("name", SOURCES)
def test_without_the_key_a_source_reads_every_page(name, monkeypatch, tmp_path):
    requests_made, jobs = run(name, PROFILE, monkeypatch, tmp_path)
    assert len(requests_made) == 3
    assert len(jobs) == 9
