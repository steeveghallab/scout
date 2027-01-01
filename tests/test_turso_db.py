"""The Turso database every run uses: `turso.database` of config/settings.yaml names it (V13)."""

import pytest

from storage import turso_db

class Conn:
    row_factory = None


SECRETS = {"test_url": "libsql://scout-test.turso.io", "test_token": "t",
           "prod_url": "libsql://scout.turso.io", "prod_token": "p"}


def test_the_settings_name_the_database(monkeypatch):
    opened = []
    monkeypatch.setattr(turso_db.turso_serverless, "connect",
                        lambda url, auth_token: opened.append((url, auth_token)) or Conn())
    conn = turso_db.connect({"turso": {"database": "test", **SECRETS}})
    turso_db.connect({"turso": {"database": "prod", **SECRETS}})
    assert conn.row_factory is turso_db.turso_serverless.Row        # rows read by column name
    assert opened == [("libsql://scout-test.turso.io", "t"), ("libsql://scout.turso.io", "p")]


def test_a_target_overrides_the_settings(monkeypatch):
    opened = []
    monkeypatch.setattr(turso_db.turso_serverless, "connect",
                        lambda url, auth_token: opened.append(url) or Conn())
    turso_db.connect({"turso": {"database": "test", **SECRETS}}, target="prod")
    assert opened == ["libsql://scout.turso.io"]


@pytest.mark.parametrize("value", [None, "", "real", "Test"])
def test_any_other_database_value_stops(value):
    with pytest.raises(SystemExit, match="turso.database"):
        turso_db.connect({"turso": {"database": value, **SECRETS}})


def test_an_empty_url_or_token_stops():
    with pytest.raises(SystemExit, match="turso.test_token"):
        turso_db.connect({"turso": {"database": "test", **SECRETS, "test_token": ""}})


@pytest.mark.parametrize("settings, env, url", [("test", "prod", "libsql://scout.turso.io"),
                                                ("prod", "test", "libsql://scout-test.turso.io")])
def test_scout_turso_database_names_the_database_whatever_the_settings_say(monkeypatch, settings, env, url):
    opened = []
    monkeypatch.setattr(turso_db.turso_serverless, "connect",
                        lambda url, auth_token: opened.append(url) or Conn())
    monkeypatch.setenv("SCOUT_TURSO_DATABASE", env)
    turso_db.connect({"turso": {"database": settings, **SECRETS}})
    assert opened == [url]
