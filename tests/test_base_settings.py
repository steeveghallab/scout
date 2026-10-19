"""A setting the shared plugin code reads, missing from config/settings.yaml, stops the run with its name."""
import re
from pathlib import Path

import pytest
import requests

from conftest import DummySource, with_settings
from discovery.base import BASE_SETTINGS, check_settings

ROOT = Path(__file__).parent.parent


@pytest.mark.parametrize("name", BASE_SETTINGS)
def test_missing_setting_stops_the_run(name, tmp_path):
    config = with_settings({"cache_dir": str(tmp_path)})
    *sections, key = name.split(".")
    where = config
    for section in sections:
        where = where[section]
    del where[key]
    with pytest.raises(ValueError, match=f"config/settings.yaml has no {name}"):
        check_settings(config)
    with pytest.raises(ValueError, match=f"config/settings.yaml has no {name}"):
        DummySource(config)


@pytest.mark.parametrize("value", ["1e-07", True])
@pytest.mark.parametrize("name", [n for n in BASE_SETTINGS if n != "identify_as"])
def test_a_setting_that_is_not_a_number_stops_the_run(name, value, tmp_path):
    """YAML reads `1e-07` as text: the run stops naming the key and its value, before any source starts."""
    config = with_settings({"cache_dir": str(tmp_path)})
    *sections, key = name.split(".")
    where = config
    for section in sections:
        where = where[section]
    where[key] = value
    message = f"config/settings.yaml: {name} is not a number: {value!r}"
    with pytest.raises(ValueError, match=re.escape(message)):
        check_settings(config)
    with pytest.raises(ValueError, match=re.escape(message)):
        DummySource(config)


def test_the_settings_file_has_every_setting(tmp_path):
    check_settings(with_settings())
    DummySource(with_settings({"cache_dir": str(tmp_path)}))


def test_every_website_is_sent_the_identify_as_setting(tmp_path, monkeypatch):
    """No code holds the name Scout gives itself; the shared job-page loader sends `identify_as`."""
    code = {p: p.read_text(encoding="utf-8") for d in ("src", "scripts") for p in (ROOT / d).rglob("*.py")}
    assert [str(p.relative_to(ROOT)) for p, text in code.items() if "scout-job-tool" in text] == []

    class Page:
        status_code, headers, content, text, encoding = 200, {}, b"", "", None

        def raise_for_status(self):
            pass

    sent = []
    monkeypatch.setattr(requests, "get", lambda url, headers=None, **kw: sent.append(headers) or Page())
    src = DummySource(with_settings({"cache_dir": str(tmp_path), "identify_as": "Mozilla/5.0 test",
                                     "waits": {"pause_between_requests_seconds": 0}}))
    src._load_job_page("https://dummy.example/job/1")
    assert sent[0]["User-Agent"] == "Mozilla/5.0 test"
