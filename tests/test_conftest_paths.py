from pathlib import Path

import config
from storage import db
import discovery

SRC = Path(__file__).resolve().parent.parent / "src"


def test_imports_come_from_this_checkout():
    for module in (discovery, db, config):
        assert Path(module.__file__).resolve().is_relative_to(SRC), module.__file__
