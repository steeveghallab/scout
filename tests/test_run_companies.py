import importlib.util
from pathlib import Path

import pytest

from conftest import with_settings

_SPEC = importlib.util.spec_from_file_location("run_companies", Path(__file__).parent.parent / "scripts/run_companies.py")
run_companies = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(run_companies)


@pytest.mark.parametrize("section, key", [("reuse_saved", "company_lists_days"), ("waits", "website_seconds")])
def test_a_missing_setting_stops_the_companies_run(section, key, tmp_path, monkeypatch, capsys):
    """The run stops with the setting's name before a saved list is deleted or a source is asked."""
    config = with_settings()
    del config[section][key]
    saved = tmp_path / "cache" / "licorne_society.json"
    saved.parent.mkdir()
    saved.write_text("[]", encoding="utf-8")
    loaded = []
    monkeypatch.setattr(run_companies, "load_config", lambda: config)
    monkeypatch.setattr(run_companies, "use_own_certificates", lambda: None)
    monkeypatch.setattr(run_companies, "CACHE_DIR", saved.parent)
    monkeypatch.setattr(run_companies, "raw_companies_dir", lambda profile: tmp_path / "companies")
    monkeypatch.setattr(run_companies, "load_plugins", lambda: loaded.append(1) or [])
    monkeypatch.setattr("sys.argv", ["run_companies.py", "--profile", "SG_test", "--refresh"])
    with pytest.raises(SystemExit) as stopped:
        run_companies.main()
    assert stopped.value.code == 1
    assert f"config/settings.yaml has no {section}.{key}" in capsys.readouterr().out
    assert saved.exists() and loaded == []
