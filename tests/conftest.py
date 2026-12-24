import sys
from pathlib import Path

# This folder's src comes before the editable install, so a worktree tests its own code.
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import copy  # noqa: E402

import pytest  # noqa: E402
import yaml  # noqa: E402

from config import _merge  # noqa: E402
from discovery import places  # noqa: E402
from discovery.base import BaseSource  # noqa: E402

_SETTINGS = yaml.safe_load((Path(__file__).parent.parent / "config/settings.yaml").read_text(encoding="utf-8"))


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
