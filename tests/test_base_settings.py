"""A setting the shared plugin code reads, missing from config/settings.yaml, stops the run with its name."""
import pytest

from conftest import DummySource, with_settings
from discovery.base import BASE_SETTINGS, check_settings


@pytest.mark.parametrize("section, key", BASE_SETTINGS)
def test_missing_setting_stops_the_run(section, key, tmp_path):
    config = with_settings({"cache_dir": str(tmp_path)})
    del config[section][key]
    with pytest.raises(ValueError, match=f"config/settings.yaml has no {section}.{key}"):
        check_settings(config)
    with pytest.raises(ValueError, match=f"config/settings.yaml has no {section}.{key}"):
        DummySource(config)


def test_the_settings_file_has_every_setting(tmp_path):
    check_settings(with_settings())
    DummySource(with_settings({"cache_dir": str(tmp_path)}))
