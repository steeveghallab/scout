"""
src/db.py — the tables of the Turso database (`SCHEMA`) and the functions that read and write them,
each taking a connection (src/turso_db.py).
"""

import json
import re
import sqlite3
from datetime import datetime, timezone

STAGES = ["Saved", "Applied", "Interview", "Offer", "Rejected"]

JOB_FIELDS = [
    "dedup_hash", "profile", "source", "external_id", "title", "company_name",
    "company_domain", "url", "location", "remote", "salary_min", "salary_max",
    "salary_currency", "posting_language", "date_posted", "date_found",
    "tags", "description", "apply_url", "contact_email", "contact_name",
    "contact_phone",
]
# raw_data is deliberately NOT stored here — it's already preserved in full in
# data/raw_jobs/<profile>/jobs_master.json (git-tracked); look it up there by
# dedup_hash if you ever need the original payload.

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dedup_hash TEXT UNIQUE NOT NULL,
    profile TEXT,
    source TEXT,
    external_id TEXT,
    title TEXT,
    company_name TEXT,
    company_domain TEXT,
    url TEXT,
    location TEXT,
    remote INTEGER,
    salary_min INTEGER,
    salary_max INTEGER,
    salary_currency TEXT,
    posting_language TEXT,
    date_posted TEXT,
    date_found TEXT,
    tags TEXT,
    description TEXT,
    apply_url TEXT,
    contact_email TEXT,
    contact_name TEXT,
    contact_phone TEXT,
    has_description INTEGER,
    work_modes TEXT,
    stage TEXT NOT NULL DEFAULT 'Saved',
    stage_updated_at TEXT,
    notes TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);

-- One profile's jobs and its newest last_seen_at (jobsFor of site/lib/jobs.ts), without reading other profiles
CREATE INDEX IF NOT EXISTS jobs_profile_last_seen_idx ON jobs (profile, last_seen_at);

CREATE TABLE IF NOT EXISTS pipeline_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES jobs(id),
    from_stage TEXT,
    to_stage TEXT NOT NULL,
    changed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_quota_usage (
    source TEXT NOT NULL,
    period_type TEXT NOT NULL,
    period_key TEXT NOT NULL,
    calls_used INTEGER NOT NULL DEFAULT 0,
    quota_limit INTEGER,
    last_updated TEXT NOT NULL,
    PRIMARY KEY (source, period_type, period_key)
);

CREATE TABLE IF NOT EXISTS source_runs (
    profile TEXT NOT NULL,
    source TEXT NOT NULL,
    last_complete_date TEXT NOT NULL,
    last_updated TEXT NOT NULL,
    PRIMARY KEY (profile, source)
);

-- Each source's result of each run of run_jobs.py (status OK, PARTIAL, ERR, SUSPECT or SKIPPED), read by the
-- last-run panel (lastRuns of site/lib/runs.ts)
CREATE TABLE IF NOT EXISTS run_results (
    profile TEXT NOT NULL,
    run_started_at TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    jobs INTEGER NOT NULL,
    note TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    PRIMARY KEY (profile, run_started_at, source)
);

CREATE TABLE IF NOT EXISTS test_rotation (
    source TEXT PRIMARY KEY,
    last_passed TEXT NOT NULL,
    passes INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS spend_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile TEXT NOT NULL,
    service TEXT NOT NULL,
    run_date TEXT NOT NULL,
    jobs INTEGER,
    cost_usd REAL NOT NULL,
    cost_kind TEXT NOT NULL,
    account_month_usd REAL,
    account_limit_usd REAL,
    cycle_end TEXT,
    recorded_at TEXT NOT NULL
);

-- Logins of the site (site/lib/auth.ts), as Better Auth's getMigrations writes them.
CREATE TABLE IF NOT EXISTS "user" (
    "id" text not null primary key, "name" text not null, "email" text not null unique,
    "emailVerified" integer not null, "image" text, "createdAt" date not null, "updatedAt" date not null,
    "role" text, "banned" integer, "banReason" text, "banExpires" date, "profile" text not null
);

CREATE TABLE IF NOT EXISTS "session" (
    "id" text not null primary key, "expiresAt" date not null, "token" text not null unique,
    "createdAt" date not null, "updatedAt" date not null, "ipAddress" text, "userAgent" text,
    "userId" text not null references "user" ("id") on delete cascade, "impersonatedBy" text
);

CREATE TABLE IF NOT EXISTS "account" (
    "id" text not null primary key, "accountId" text not null, "providerId" text not null,
    "userId" text not null references "user" ("id") on delete cascade, "accessToken" text,
    "refreshToken" text, "idToken" text, "accessTokenExpiresAt" date, "refreshTokenExpiresAt" date,
    "scope" text, "password" text, "createdAt" date not null, "updatedAt" date not null
);

CREATE TABLE IF NOT EXISTS "verification" (
    "id" text not null primary key, "identifier" text not null, "value" text not null,
    "expiresAt" date not null, "createdAt" date not null, "updatedAt" date not null
);

CREATE INDEX IF NOT EXISTS "session_userId_idx" ON "session" ("userId");
CREATE INDEX IF NOT EXISTS "account_userId_idx" ON "account" ("userId");
CREATE INDEX IF NOT EXISTS "verification_identifier_idx" ON "verification" ("identifier");
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# The jobs page's description button and work modes (jobsFor of site/lib/jobs.ts), worked out on save:
# "remote" is the source's remote flag; "hybrid" and "onsite" only when the title, location or description
# says so. A job can have several; one with none is "unknown" (the source didn't say).
LISTING_FIELDS = ["has_description", "work_modes"]
_HYBRID_RE = re.compile(r"\b(hybrid|hybride|h[ií]brido)\b", re.I)
_ONSITE_RE = re.compile(r"\b(on-?site|in[- ]office|presencial|sur site|pr[eé]sentiel)\b", re.I)


def listing_values(job: dict) -> list:
    """The LISTING_FIELDS of job: has_description as 0/1, work_modes as JSON text."""
    text = f"{job.get('title') or ''} {job.get('location') or ''} {job.get('description') or ''}"
    modes = [mode for mode, said in (("remote", job.get("remote")), ("hybrid", _HYBRID_RE.search(text)),
                                     ("onsite", _ONSITE_RE.search(text))) if said]
    return [1 if job.get("description") else 0, json.dumps(modes or ["unknown"])]


def fill_listing_fields(conn: sqlite3.Connection, per_request: int) -> int:
    """Set the LISTING_FIELDS of each job whose work_modes is empty, per_request jobs per request; return
    their number."""
    rows = conn.execute("SELECT id, title, location, remote, description FROM jobs WHERE work_modes IS NULL"
                        ).fetchall()
    for start in range(0, len(rows), per_request):
        pack = [[r[0]] + listing_values(dict(zip(("title", "location", "remote", "description"), r[1:])))
                for r in rows[start:start + per_request]]
        conn.execute(
            f"UPDATE jobs SET has_description = v.column2, work_modes = v.column3 "
            f"FROM (VALUES {', '.join(['(?, ?, ?)'] * len(pack))}) AS v WHERE jobs.id = v.column1",
            [v for values in pack for v in values],
        )
    return len(rows)


def _job_values(job: dict) -> list:
    """The JOB_FIELDS of job as stored: remote as 0/1, tags as JSON text; then its LISTING_FIELDS."""
    if not job.get("dedup_hash"):
        raise ValueError("job record has no dedup_hash — cannot upsert")
    values = {k: job.get(k) for k in JOB_FIELDS}
    values["remote"] = 1 if job.get("remote") else 0
    for json_field in ("tags",):
        v = values.get(json_field)
        if v is not None and not isinstance(v, str):
            values[json_field] = json.dumps(v, ensure_ascii=False, default=str)
    return [values[k] for k in JOB_FIELDS] + listing_values(job)


def upsert_jobs(conn: sqlite3.Connection, jobs: list[dict], per_request: int) -> dict:
    """Insert each new job (stage='Saved') or refresh an existing one's descriptive
    fields and last_seen_at — never touches stage/stage_updated_at/notes/first_seen_at
    on an existing row. Sends two statements per pack of `per_request` jobs; a
    dedup_hash met earlier in `jobs` counts as updated. Returns {'inserted': n, 'updated': n}.
    """
    now = _now()
    cols = JOB_FIELDS + LISTING_FIELDS + ["stage", "stage_updated_at", "first_seen_at", "last_seen_at"]
    row = f"({', '.join('?' * len(cols))})"
    update = ", ".join(f"{k} = excluded.{k}" for k in JOB_FIELDS + LISTING_FIELDS + ["last_seen_at"])
    counts = {"inserted": 0, "updated": 0}
    seen = set()
    for start in range(0, len(jobs), per_request):
        pack = [_job_values(j) + ["Saved", now, now, now] for j in jobs[start:start + per_request]]
        hashes = [v[0] for v in pack]
        seen |= {r[0] for r in conn.execute(
            f"SELECT dedup_hash FROM jobs WHERE dedup_hash IN ({', '.join('?' * len(hashes))})",
            hashes).fetchall()}
        for h in hashes:
            counts["updated" if h in seen else "inserted"] += 1
            seen.add(h)
        conn.execute(
            f"INSERT INTO jobs ({', '.join(cols)}) VALUES {', '.join([row] * len(pack))} "
            f"ON CONFLICT(dedup_hash) DO UPDATE SET {update}",
            [v for values in pack for v in values],
        )
    return counts


def upsert_job(conn: sqlite3.Connection, job: dict) -> str:
    """upsert_jobs of one job; returns 'inserted' or 'updated'."""
    return "inserted" if upsert_jobs(conn, [job], 1)["inserted"] else "updated"


def set_job_stage(conn: sqlite3.Connection, job_id: int, new_stage: str) -> dict:
    if new_stage not in STAGES:
        raise ValueError(f"'{new_stage}' is not a valid stage — use one of {STAGES}")

    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise ValueError(f"No job with id {job_id}")

    old_stage = row["stage"]
    now = _now()
    conn.execute(
        "UPDATE jobs SET stage = ?, stage_updated_at = ? WHERE id = ?",
        (new_stage, now, job_id),
    )
    conn.execute(
        "INSERT INTO pipeline_history (job_id, from_stage, to_stage, changed_at) "
        "VALUES (?, ?, ?, ?)",
        (job_id, old_stage, new_stage, now),
    )
    conn.commit()
    return {"id": job_id, "title": row["title"], "company_name": row["company_name"],
            "from_stage": old_stage, "to_stage": new_stage}


def record_api_call(conn: sqlite3.Connection, source: str, period_type: str,
                     period_key: str, calls: int, quota_limit: int | None = None) -> None:
    """Increment a source's call counter for the given period. Best-effort estimate
    based on each source's documented request pattern — not exact request-level
    metering (would need instrumenting every plugin's HTTP calls individually)."""
    now = _now()
    existing = conn.execute(
        "SELECT calls_used FROM api_quota_usage WHERE source = ? AND period_type = ? AND period_key = ?",
        (source, period_type, period_key),
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE api_quota_usage SET calls_used = calls_used + ?, last_updated = ?, "
            "quota_limit = COALESCE(?, quota_limit) "
            "WHERE source = ? AND period_type = ? AND period_key = ?",
            (calls, now, quota_limit, source, period_type, period_key),
        )
    else:
        conn.execute(
            "INSERT INTO api_quota_usage (source, period_type, period_key, calls_used, "
            "quota_limit, last_updated) VALUES (?, ?, ?, ?, ?, ?)",
            (source, period_type, period_key, calls, quota_limit, now),
        )
    conn.commit()


def get_last_complete_date(conn: sqlite3.Connection, profile: str, source: str) -> str | None:
    """Local calendar day (YYYY-MM-DD) of the last complete fetch of `source` for `profile`."""
    row = conn.execute(
        "SELECT last_complete_date FROM source_runs WHERE profile = ? AND source = ?",
        (profile, source),
    ).fetchone()
    return row[0] if row else None


def set_last_complete_date(conn: sqlite3.Connection, profile: str, source: str, day: str) -> None:
    conn.execute(
        "INSERT INTO source_runs (profile, source, last_complete_date, last_updated) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(profile, source) DO UPDATE SET last_complete_date = excluded.last_complete_date, "
        "last_updated = excluded.last_updated",
        (profile, source, day, _now()),
    )
    conn.commit()


def record_run_result(conn: sqlite3.Connection, profile: str, run_started_at: str, source: str, status: str,
                      jobs: int, note: str) -> None:
    """One source's result of the run of `profile` started at `run_started_at`; finished now."""
    conn.execute(
        "INSERT INTO run_results (profile, run_started_at, source, status, jobs, note, finished_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (profile, run_started_at, source, status, jobs, note, _now()),
    )
    conn.commit()


def get_test_passes(conn: sqlite3.Connection) -> dict[str, str]:
    """Each source's day (YYYY-MM-DD) of last test pass (run_jobs.py test rotation)."""
    return {row[0]: row[1] for row in conn.execute("SELECT source, last_passed FROM test_rotation").fetchall()}


def record_test_pass(conn: sqlite3.Connection, source: str, day: str) -> None:
    """One test run of `source` returned a job: its day of last pass, and one pass more."""
    conn.execute(
        "INSERT INTO test_rotation (source, last_passed, passes) VALUES (?, ?, 1) "
        "ON CONFLICT(source) DO UPDATE SET last_passed = excluded.last_passed, passes = passes + 1",
        (source, day),
    )
    conn.commit()


def record_spend(conn: sqlite3.Connection, profile: str, service: str, run_date: str, jobs: int | None,
                 cost_usd: float, cost_kind: str, account_month_usd: float | None = None,
                 account_limit_usd: float | None = None, cycle_end: str | None = None) -> None:
    """One paid call. `cost_kind` is 'measured' (difference of the service's own usage counter
    before and after the call) or 'estimate' (price list x jobs, used when the counter is unreadable)."""
    conn.execute(
        "INSERT INTO spend_log (profile, service, run_date, jobs, cost_usd, cost_kind, "
        "account_month_usd, account_limit_usd, cycle_end, recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (profile, service, run_date, jobs, cost_usd, cost_kind, account_month_usd, account_limit_usd,
         cycle_end, _now()),
    )
    conn.commit()

