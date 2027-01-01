import sqlite3

from storage import db

# The queries of jobsFor (site/lib/jobs.ts): the recent jobs of one profile, and all of them (withOld).
RECENT = (
    'SELECT id, title FROM jobs WHERE profile = ? AND julianday(last_seen_at) >= ('
    ' SELECT julianday(MAX(last_seen_at)) - 14 FROM jobs WHERE profile = ?) ORDER BY date_found DESC'
)
ALL = "SELECT id, title FROM jobs WHERE profile = ? ORDER BY date_found DESC"


def plan(sql: str, *params) -> list[str]:
    conn = sqlite3.connect(":memory:")
    conn.executescript(db.SCHEMA)
    details = [row[3] for row in conn.execute(f"EXPLAIN QUERY PLAN {sql}", params)]
    conn.close()
    return details


def test_reading_one_profiles_jobs_uses_the_profile_index():
    for sql, params in ((RECENT, ("SG", "SG")), (ALL, ("SG",))):
        details = plan(sql, *params)
        assert not any(d.startswith("SCAN jobs") for d in details), details
        assert all("jobs_profile_last_seen_idx" in d for d in details if "jobs" in d and "TEMP" not in d), details
