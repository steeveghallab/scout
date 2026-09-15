import pytest

from discovery.base import BaseSource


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
