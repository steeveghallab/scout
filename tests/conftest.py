import sys
from pathlib import Path

# This folder's src comes before the editable install, so a worktree tests its own code.
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import pytest  # noqa: E402

from discovery import places  # noqa: E402
from discovery.base import BaseSource  # noqa: E402


class DummySource(BaseSource):
    """Minimal concrete BaseSource so its pure helper methods can be exercised directly."""

    SOURCE_NAME = "dummy"

    def fetch(self, profile):
        return []

    def normalize(self, raw):
        return {}


@pytest.fixture
def source():
    return DummySource({})


@pytest.fixture(autouse=True, scope="session")
def place_data(tmp_path_factory):
    """The keep filter reads a small GeoNames sample (tests/data: every place named like the test cities,
    the real region and country lists), never the downloaded world data."""
    data = Path(__file__).parent / "data"
    db = tmp_path_factory.mktemp("places") / "places.sqlite"
    places.build_places(data / "geonames_sample.txt", data / "admin1CodesASCII.txt", data / "countryInfo.txt", db)
    places.PLACES_DB = db
    for cached in (places._db, places._candidates, places._resolve):
        cached.cache_clear()
