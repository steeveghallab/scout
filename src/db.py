"""
src/db.py — SQLite layer for the passive (jobs) track.

Deliberately lightweight: no ORM, no Alembic. `init_schema()` uses
`CREATE TABLE IF NOT EXISTS`, safe to call on every run. If a column ever
needs to be added later, add an `ALTER TABLE ... ADD COLUMN` guarded by a
`try/except sqlite3.OperationalError` in `init_schema()` — proportionate to
a personal single-user tool, not a migrations framework.

The database file (`data/scout.db`) is NOT committed to git — it's binary
and git can't merge it. `scripts/db_dump.py` / `scripts/db_restore.py` are
the sync mechanism between the user's two laptops: dump to a text `.sql`
file (committed), restore from it on the other machine.
"""

import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
# SCOUT_DB_PATH points every script at another database file (e.g. a test copy). Its dump and
# sync record then live next to it, so a test can never write the real data/scout_dump.sql.
_TEST_DB = os.environ.get("SCOUT_DB_PATH")
DB_PATH = Path(_TEST_DB) if _TEST_DB else PROJECT_ROOT / "data" / "scout.db"
DUMP_PATH = DB_PATH.with_name(DB_PATH.stem + "_dump.sql") if _TEST_DB else PROJECT_ROOT / "data" / "scout_dump.sql"
# Per-laptop, gitignored: hash of the dump this laptop last wrote or restored.
SYNC_PATH = DB_PATH.with_name(DB_PATH.name + ".sync") if _TEST_DB else PROJECT_ROOT / "data" / "scout.db.sync"

STAGES = ["Saved", "Applied", "Interview", "Offer", "Rejected"]

JOB_FIELDS = [
    "dedup_hash", "profile", "source", "external_id", "title", "company_name",
    "company_domain", "url", "location", "remote", "salary_min", "salary_max",
    "salary_currency", "posting_language", "date_posted", "date_found",
    "tags", "description", "apply_url", "contact_email", "contact_name",
    "contact_phone",
]
# raw_data is deliberately NOT stored here — it's already preserved in full in
# data/raw_jobs/<profile>/jobs_master.json (git-tracked). Duplicating it would roughly
# double the size of every synced dump for no benefit; look it up there by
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
    stage TEXT NOT NULL DEFAULT 'Saved',
    stage_updated_at TEXT,
    notes TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);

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
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def upsert_job(conn: sqlite3.Connection, job: dict) -> str:
    """Insert a new job (stage='Saved') or refresh an existing one's descriptive
    fields — never touches stage/stage_updated_at/notes on an existing row.
    Returns 'inserted' or 'updated'.
    """
    dedup_hash = job.get("dedup_hash")
    if not dedup_hash:
        raise ValueError("job record has no dedup_hash — cannot upsert")

    now = _now()
    existing = conn.execute(
        "SELECT id FROM jobs WHERE dedup_hash = ?", (dedup_hash,)
    ).fetchone()

    values = {k: job.get(k) for k in JOB_FIELDS}
    values["remote"] = 1 if job.get("remote") else 0
    for json_field in ("tags",):
        v = values.get(json_field)
        if v is not None and not isinstance(v, str):
            values[json_field] = json.dumps(v, ensure_ascii=False, default=str)

    if existing:
        set_clause = ", ".join(f"{k} = :{k}" for k in JOB_FIELDS)
        conn.execute(
            f"UPDATE jobs SET {set_clause}, last_seen_at = :last_seen_at "
            "WHERE dedup_hash = :dedup_hash",
            {**values, "last_seen_at": now},
        )
        return "updated"
    else:
        cols = JOB_FIELDS + ["stage", "stage_updated_at", "first_seen_at", "last_seen_at"]
        placeholders = ", ".join(f":{c}" for c in cols)
        conn.execute(
            f"INSERT INTO jobs ({', '.join(cols)}) VALUES ({placeholders})",
            {**values, "stage": "Saved", "stage_updated_at": now,
             "first_seen_at": now, "last_seen_at": now},
        )
        return "inserted"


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


# ── Cross-laptop sync state ───────────────────────────────────────────────────
#
# The dump (data/scout_dump.sql) travels through git; the .db file doesn't. To never let one
# laptop's older database overwrite a newer dump from the other laptop, each laptop remembers
# (in SYNC_PATH) the hash of the dump it last wrote or restored — its "base". Comparing the
# current database, the dump on disk and that base tells us who changed what.

def dump_text(db_path: Path | None = None) -> str:
    conn = sqlite3.connect(db_path or DB_PATH)
    try:
        return "".join(f"{line}\n" for line in conn.iterdump())
    finally:
        conn.close()


def text_hash(text: str) -> str:
    # Hash newline-normalised text so git's CRLF/LF conversion between laptops doesn't matter.
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def read_sync_base(sync_path: Path | None = None) -> str | None:
    p = sync_path or SYNC_PATH
    return p.read_text(encoding="utf-8").strip() or None if p.exists() else None


def write_sync_base(hash_value: str, sync_path: Path | None = None) -> None:
    (sync_path or SYNC_PATH).write_text(hash_value, encoding="utf-8")


def sync_status(db_path: Path | None = None, dump_path: Path | None = None,
                sync_path: Path | None = None) -> str:
    """One of:
    no_db          — this laptop has no database yet
    no_dump        — no dump exists yet (safe to dump)
    in_sync        — the database and the dump hold the same data
    local_changes  — this laptop changed the database since its last dump/restore (safe to dump)
    remote_newer   — the dump changed (git pull) and this laptop didn't (restore it before working)
    conflict       — both changed since the last sync
    unknown        — they differ and this laptop has no sync record yet
    """
    db_path = db_path or DB_PATH
    dump_path = dump_path or DUMP_PATH
    if not db_path.exists():
        return "no_db"
    if not dump_path.exists():
        return "no_dump"
    fresh = text_hash(dump_text(db_path))
    on_disk = text_hash(dump_path.read_text(encoding="utf-8"))
    if fresh == on_disk:
        return "in_sync"
    base = read_sync_base(sync_path)
    if base is None:
        return "unknown"
    local_changed = fresh != base
    remote_changed = on_disk != base
    if local_changed and not remote_changed:
        return "local_changes"
    if remote_changed and not local_changed:
        return "remote_newer"
    return "conflict"
