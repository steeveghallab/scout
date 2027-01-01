"""A profile's Apify budget is its account's, shared by every source that goes through Apify (S62)."""
import sqlite3
from pathlib import Path

import yaml

from storage import db
from fetch import apify

ROOT = Path(__file__).parent.parent

HALVES = {"apify": {"daily_usd": 0.10, "shares": {"infojobs_api": 0.5, "linkedin": 0.5}}}


def test_two_apify_sources_never_spend_more_than_the_account_day_together():
    """S62: before, the daily budget was InfoJobs's alone; a second Apify source had its own, both over $5 a month."""
    profile = {"_name": "SG"}
    assert apify.budget_left(profile, HALVES, "infojobs_api", 0.0, 0.0) == 0.05     # its half of $0.10
    assert apify.budget_left(profile, HALVES, "infojobs_api", 0.05, 0.05) == 0.0     # its half is spent
    assert round(apify.budget_left(profile, HALVES, "linkedin", 0.05, 0.0), 6) == 0.05   # the other half is linkedin's
    assert round(apify.budget_left(profile, HALVES, "linkedin", 0.08, 0.0), 6) == 0.02   # never over the day's total
    assert apify.budget_left(profile, HALVES, "other", 0.0, 0.0) == 0.0             # no share: nothing to spend
    assert apify.budget_left({**profile, "apify_daily_usd": 0.04}, HALVES, "linkedin", 0.0, 0.0) == 0.02


def test_spend_is_read_for_the_whole_account_and_for_one_source(tmp_path):
    conn = sqlite3.connect(tmp_path / "t.db")
    conn.executescript(db.SCHEMA)
    db.record_spend(conn, "SG", "apify", "2026-12-14", 10, 0.03, "measured")                       # no source named
    db.record_spend(conn, "SG", "apify", "2026-12-14", 10, 0.02, "measured", source="infojobs_api")
    db.record_spend(conn, "SG", "apify", "2026-12-14", 10, 0.01, "measured", source="linkedin")
    db.record_spend(conn, "SG", "apify", "2026-12-13", 10, 0.50, "measured", source="linkedin")    # another day
    db.record_spend(conn, "other", "apify", "2026-12-14", 10, 0.50, "measured", source="linkedin")  # another profile
    assert round(db.get_spend(conn, "SG", "apify", "2026-12-14"), 6) == 0.06
    assert db.get_spend(conn, "SG", "apify", "2026-12-14", "infojobs_api") == 0.02
    assert db.get_spend(conn, "SG", "apify", "2026-12-14", "linkedin") == 0.01


def test_the_apify_shares_add_up_to_the_whole_day_at_most():
    shares = yaml.safe_load((ROOT / "config/settings.yaml").read_text(encoding="utf-8"))["apify"]["shares"]
    assert all(value > 0 for value in shares.values())
    assert sum(shares.values()) <= 1
