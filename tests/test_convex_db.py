"""Python client for the Convex dev deployment (V4.1)."""

import pytest

from convex_db import dev_client


def test_missing_url_stops():
    with pytest.raises(SystemExit, match="convex.dev_url"):
        dev_client({"convex": {"dev_url": "", "dev_key": "key"}})


def test_missing_key_stops():
    with pytest.raises(SystemExit, match="convex.dev_key"):
        dev_client({"convex": {"dev_url": "https://example.convex.cloud", "dev_key": ""}})
