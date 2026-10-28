"""P160 (R10): a token that answers an error (404, 403, 429, 5xx) is printed and listed as not fetched, the
other tokens are read, nothing is cached. Fake answer, no network."""
from conftest import with_settings
import discovery.base as base
from discovery.sources.passive import lever

TOKENS = {"a": "A", "b": "B", "c": "C"}


class Resp:
    def __init__(self, status_code=200, jobs=()):
        self.status_code, self._jobs = status_code, list(jobs)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise lever.requests.exceptions.HTTPError(f"{self.status_code} Client Error")

    def json(self):
        return self._jobs


def _site(monkeypatch, codes=None):
    """Tokens a, b, c: each answers its code in `codes` (default 200) with one job; every url asked is recorded."""
    asked = []

    def get(url, **kwargs):
        asked.append(url)
        token = url.rsplit("/", 1)[-1].split("?")[0]
        return Resp((codes or {}).get(token, 200), [{"id": token, "text": "Product Ops"}])

    monkeypatch.setattr(lever, "DEFAULT_TOKENS", TOKENS)
    monkeypatch.setattr(lever.requests, "get", get)
    return asked


def _make(tmp_path, **config):
    return lever.LeverSource(with_settings({"cache_dir": str(tmp_path),
                                             "waits": {"pause_between_requests_seconds": 0}, **config}))


def test_a_token_that_fails_is_reported(monkeypatch, tmp_path, capsys):
    """P160 (R10): a token that answers 404 or 500 is printed and listed as not fetched; the other tokens are
    read; the partial result is not cached."""
    _site(monkeypatch, {"b": 404, "c": 500})
    source = _make(tmp_path)
    records = source.fetch({})
    assert [r["_token"] for r in records] == ["a"]
    assert [(s["search"], s["reason"]) for s in source.searches_not_fetched] == [
        ("token b", "error: 404 Client Error"), ("token c", "error: 500 Client Error")]
    out = capsys.readouterr().out
    assert "search token b failed" in out and "search token c failed" in out
    assert not list(tmp_path.glob("lever*.json"))


def test_the_fetch_is_complete_only_when_every_token_was_read(monkeypatch, tmp_path):
    """P160 (R10): every token read: the fetch is complete; a token failed: not complete."""
    _site(monkeypatch)
    source = _make(tmp_path)
    source.fetch({})
    assert source.fetch_completed is True

    _site(monkeypatch, {"c": 429})
    source = _make(tmp_path / "failed")
    source.fetch({})
    assert source.fetch_completed is False
