import sys
from pathlib import Path

# This folder's src comes before the editable install, so a worktree tests its own code.
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import copy  # noqa: E402
import os  # noqa: E402

import pytest  # noqa: E402
import yaml  # noqa: E402

from config import _merge  # noqa: E402
from discovery import places  # noqa: E402
from discovery.base import BaseSource  # noqa: E402

_SETTINGS = yaml.safe_load((Path(__file__).parent.parent / "config/settings.yaml").read_text(encoding="utf-8"))


_ROOT = os.path.normcase(os.path.realpath(Path(__file__).parent.parent)) + os.sep
_unread: tuple[str, ...] = ()  # the paths the running test's reads_no marks name
_read: list[str] = []  # what it opens or lists in them


def _watch_reads(event, args):
    if not _unread or event not in ("open", "os.listdir", "os.scandir") or not isinstance(args[0], (str, os.PathLike)):
        return
    path = os.path.normcase(os.path.realpath(args[0]))  # Windows can name a folder two ways (STEEVE~1.GHA)
    if path.startswith(_ROOT):
        path = path[len(_ROOT):].replace(os.sep, "/")
        if any(path == p or path.startswith(p + "/") for p in _unread):
            _read.append(path)


sys.addaudithook(_watch_reads)


def pytest_configure(config):
    config.addinivalue_line("markers", "reads_no(path, ...): no test of the file reads these paths of the repository; "
                                       "a push that changes only them does not run it (scripts/pre_push_check.py)")


@pytest.fixture(autouse=True)
def reads_no(request):
    """Fails a test that opens or lists, in its own process, a path its reads_no marks name."""
    global _unread
    _read.clear()
    _unread = tuple(path for mark in request.node.iter_markers("reads_no") for path in mark.args)
    yield
    named, _unread = _unread, ()
    assert not _read, f"reads_no names {', '.join(named)}, and the test reads {', '.join(sorted(set(_read)))}"


def with_settings(config: dict | None = None) -> dict:
    """config/settings.yaml with `config`'s keys added over it: what a plugin is built with in a test.
    A new copy each time, so a test that changes it changes no other test's."""
    return _merge(copy.deepcopy(_SETTINGS), config or {})


class DummySource(BaseSource):
    """Minimal concrete BaseSource so its pure helper methods can be exercised directly."""

    SOURCE_NAME = "dummy"

    def fetch(self, profile):
        return []

    def normalize(self, raw):
        return {}


@pytest.fixture
def source(tmp_path):
    return DummySource(with_settings({"cache_dir": str(tmp_path)}))


@pytest.fixture(autouse=True, scope="session")
def place_data(tmp_path_factory):
    """The keep filter reads a small GeoNames sample (tests/data: every place named like the test cities,
    the real region and country lists, a few of their names in their own languages), never the downloaded
    world data."""
    data = Path(__file__).parent / "data"
    db = tmp_path_factory.mktemp("places") / "places.sqlite"
    places.build_places(data / "geonames_sample.txt", data / "admin1CodesASCII.txt", data / "countryInfo.txt",
                        data / "alternateNamesV2_sample.txt", db)
    places.PLACES_DB = db
    for cached in (places._db, places._candidates, places._resolve, places._area, places._towns):
        cached.cache_clear()
