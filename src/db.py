"""
src/db.py — the tables of the Turso database (`SCHEMA`) and the functions that read and write them,
each taking a connection (src/turso_db.py).
"""

import json
import sqlite3
from datetime import datetime, timezone

from discovery.broken_text import repair_texts
from discovery.offers import company, hash_made_again, latest_date, norm, records_of, same_offers
from discovery.work_mode import HYBRID_PLACE, ONSITE, saved_label, saved_work_mode, shown_work_mode

# Results of a check (job_checks) that this file reads; the others: src/discovery/place_check.py
TOO_FAR, TO_ASK_AGAIN = "Too far", "To ask again"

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
    -- each source's link to the job, as a JSON list of {"source", "url"}, the first finder's first
    links TEXT,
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

-- Each doubtful job (doubts of src/discovery/place_check.py), one row per subject ("place", "work mode", "search"): its
-- reasons as a JSON list, and when it was first picked. Then what the check found (scripts/check_places.py), empty when never asked:
-- result (place: Too far or Fine, work mode: Remote, Hybrid, On-site, Not clear or Not said, search: Outside the search or
-- Fine, each: Unsure or To ask again),
-- the town that decides and its distance, every town the ad gives (JSON list of [name, country]), the ad's words that say
-- them, the work mode or what the job is, the AI service that answered, when it was asked, and the profile's keywords it was
-- asked with (search, JSON list)
CREATE TABLE IF NOT EXISTS job_checks (
    job_id INTEGER NOT NULL REFERENCES jobs(id),
    subject TEXT NOT NULL,
    reasons TEXT NOT NULL,
    picked_at TEXT NOT NULL,
    result TEXT,
    town TEXT,
    km REAL,
    towns TEXT,
    words TEXT,
    service TEXT,
    checked_at TEXT,
    keywords TEXT,
    PRIMARY KEY (job_id, subject)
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

-- Each source's result of each run of run_jobs.py (status OK, PARTIAL, ERR, EMPTY or NOT RUN), read by the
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

-- Day each keyword of a profile was last searched on a source with a daily call budget (Adzuna)
CREATE TABLE IF NOT EXISTS keyword_searches (
    profile TEXT NOT NULL,
    source TEXT NOT NULL,
    keyword TEXT NOT NULL,
    last_searched TEXT NOT NULL,
    PRIMARY KEY (profile, source, keyword)
);

CREATE TABLE IF NOT EXISTS test_rotation (
    source TEXT PRIMARY KEY,
    last_passed TEXT NOT NULL,
    passes INTEGER NOT NULL
);

-- Each write of run_jobs.py that adds to a count (write_once), by its key
CREATE TABLE IF NOT EXISTS writes_done (
    key TEXT PRIMARY KEY,
    done_at TEXT NOT NULL
);

-- The search of a profile (keywords, locations and languages as JSON lists), read by run_jobs.py and the jobs page
-- (profileSearch of site/lib/profiles.ts) in place of config/profiles.yaml's. not_found: the locations the last run
-- did not find (JSON list), written by run_jobs.py, emptied by saveProfileSearch
CREATE TABLE IF NOT EXISTS profile_search (
    profile TEXT PRIMARY KEY,
    keywords TEXT NOT NULL,
    locations TEXT NOT NULL,
    nearby_km INTEGER,
    languages TEXT NOT NULL,
    not_found TEXT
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
    recorded_at TEXT NOT NULL,
    source TEXT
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


# The jobs page's description button and work mode (jobsFor of site/lib/jobs.ts), worked out on save: one
# work mode per job, the fetch's (`shown_work_mode` of src/discovery/work_mode.py).
LISTING_FIELDS = ["has_description", "work_modes"]


def _tags(tags) -> list:
    """The tags of a job, given as a list or as stored JSON text."""
    return json.loads(tags or "[]") if isinstance(tags, str) else list(tags or [])


def listing_values(job: dict) -> list:
    """The LISTING_FIELDS of job: has_description as 0/1, work_modes as JSON text."""
    mode = shown_work_mode(job.get("title"), job.get("location"), job.get("description"),
                           bool(job.get("remote")), _tags(job.get("tags")), _first_source(job.get("source")))
    return [1 if job.get("description") else 0, json.dumps([mode])]


def fill_listing_fields(conn: sqlite3.Connection, per_request: int) -> int:
    """Work out the LISTING_FIELDS of every job and write those of each job whose values change,
    per_request jobs per request; return their number."""
    rows = conn.execute("SELECT id, title, location, remote, description, tags, source, has_description, "
                        "work_modes FROM jobs").fetchall()
    changed = [[r[0]] + values for r in rows
               if (values := listing_values(dict(zip(("title", "location", "remote", "description", "tags",
                                                         "source"), r[1:7]))))
               != list(r[7:])]
    for start in range(0, len(changed), per_request):
        pack = changed[start:start + per_request]
        conn.execute(
            f"UPDATE jobs SET has_description = v.column2, work_modes = v.column3 "
            f"FROM (VALUES {', '.join(['(?, ?, ?)'] * len(pack))}) AS v WHERE jobs.id = v.column1",
            [v for values in pack for v in values],
        )
    return len(changed)


# The columns relabel_jobs may write
_RELABELED = ["dedup_hash", "title", "company_name", "description", "location", "remote", "tags", *LISTING_FIELDS]


def _relabeled(row: dict) -> dict:
    """The _RELABELED values of a saved row read again: its text repaired (repair_texts), its work mode
    (saved_work_mode) in remote, tags and location, its LISTING_FIELDS."""
    new = {k: row[k] for k in _RELABELED}
    texts = ("title", "company_name", "description")
    for k, repaired in zip(texts, repair_texts(*(row[k] or "" for k in texts))):
        if repaired != (row[k] or ""):
            new[k] = repaired
    tags = _tags(row["tags"])
    saved = saved_label(bool(row["remote"]), tags)
    mode = saved_work_mode(_first_source(row["source"]), new["title"], row["location"],
                           new["description"], bool(row["remote"]), tags)
    if mode != saved and (mode, saved) != ("onsite", None):
        tags = [t for t in tags if t not in ("remote", "hybrid", ONSITE)] + [mode] * (mode in ("hybrid", ONSITE))
        place = (row["location"] or "").removesuffix(HYBRID_PLACE)
        new["location"] = place + HYBRID_PLACE if place and mode == "hybrid" else place
        new["remote"], new["tags"] = int(mode == "remote"), json.dumps(tags, ensure_ascii=False)
    new.update(zip(LISTING_FIELDS, listing_values({**new, "source": row["source"]})))
    return new


def relabel_jobs(conn: sqlite3.Connection, per_request: int, apply: bool = True) -> list[dict]:
    """Every saved job read again with the current rules (_relabeled); those that change are written, per_request jobs
    per request; its stage, notes and dates stay. A job whose title or company name is repaired gets the dedup_hash a
    new fetch gives it, unless another row has it or the old one is not made as expected (hash_kept says why).
    `apply` False: nothing is written. Returns each change as {"row": row as read, "values": its new values,
    "hash_kept": reason or None}. The caller commits."""
    columns = ["id", "profile", "source", "external_id", "company_domain", "url", "stage", *_RELABELED]
    rows = [dict(zip(columns, r)) for r in conn.execute(f"SELECT {', '.join(columns)} FROM jobs ORDER BY id").fetchall()]
    hashes = {r["dedup_hash"] for r in rows}
    changes = []
    for row in rows:
        new, kept = _relabeled(row), None
        if (new["title"], new["company_name"]) != (row["title"], row["company_name"]):
            again = hash_made_again(row, new)
            if again is None:
                kept = "not made as expected"
            elif again != row["dedup_hash"] and again in hashes:
                kept = "the repaired job is saved in another row"
            else:
                new["dedup_hash"] = again
                hashes.add(again)
        if any(new[k] != row[k] for k in _RELABELED):
            changes.append({"row": row, "values": new, "hash_kept": kept})
    if apply:
        marks = f"({', '.join('?' * (len(_RELABELED) + 1))})"
        sets = ", ".join(f"{k} = v.column{i}" for i, k in enumerate(_RELABELED, 2))
        for start in range(0, len(changes), per_request):
            pack = changes[start:start + per_request]
            conn.execute(f"UPDATE jobs SET {sets} FROM (VALUES {', '.join([marks] * len(pack))}) AS v "
                         "WHERE jobs.id = v.column1",
                         [v for c in pack for v in (c["row"]["id"], *c["values"].values())])
    return changes


def _sources(text: str | None) -> list[str]:
    """The sources a stored source names ("arbeitnow, ashby")."""
    return [s for s in (text or "").split(", ") if s]


def _first_source(text: str | None) -> str:
    """The first source a stored source names; empty when it names none."""
    return next(iter(_sources(text)), "")


def _links(text: str | None) -> list[dict]:
    """The links stored as JSON text."""
    return json.loads(text) if text else []


def _joined_links(*lists: list[dict]) -> list[dict]:
    """The links of `lists`, in order, each url once (its first)."""
    by_url = {}
    for links in lists:
        for link in links:
            by_url.setdefault(link["url"], link)
    return list(by_url.values())


def _job_values(job: dict) -> list:
    """The JOB_FIELDS of job as stored: source as every source that found it ("arbeitnow, ashby"), remote as 0/1,
    tags as JSON text; then its links (one per record of the job with a url, records_of) as JSON text; then its
    LISTING_FIELDS."""
    if not job.get("dedup_hash"):
        raise ValueError("job record has no dedup_hash — cannot upsert")
    values = {k: job.get(k) for k in JOB_FIELDS}
    if job.get("sources"):
        values["source"] = ", ".join(job["sources"])
    values["remote"] = 1 if job.get("remote") else 0
    if values["tags"] is not None and not isinstance(values["tags"], str):
        values["tags"] = json.dumps(values["tags"], ensure_ascii=False, default=str)
    links = _joined_links([{"source": r.get("source"), "url": r["url"]} for r in records_of(job) if r.get("url")])
    return [values[k] for k in JOB_FIELDS] + [json.dumps(links)] + listing_values(job)


def upsert_jobs(conn: sqlite3.Connection, jobs: list[dict], per_request: int) -> dict:
    """Insert each new job (stage='Saved') or refresh an existing one's descriptive
    fields and last_seen_at — never touches stage/stage_updated_at/notes/first_seen_at
    on an existing row; an existing row keeps its sources and links (merge_same_offers), the job's added.
    Sends two statements per pack of `per_request` jobs; a
    dedup_hash met earlier in `jobs` counts as updated. Returns {'inserted': n, 'updated': n}.
    """
    now = _now()
    stored = JOB_FIELDS + ["links"] + LISTING_FIELDS
    cols = stored + ["stage", "stage_updated_at", "first_seen_at", "last_seen_at"]
    source, links = JOB_FIELDS.index("source"), len(JOB_FIELDS)
    row = f"({', '.join('?' * len(cols))})"
    update = ", ".join(f"{k} = excluded.{k}" for k in stored + ["last_seen_at"])
    counts = {"inserted": 0, "updated": 0}
    seen = set()
    for start in range(0, len(jobs), per_request):
        pack = [_job_values(j) + ["Saved", now, now, now] for j in jobs[start:start + per_request]]
        hashes = [v[0] for v in pack]
        existing = {r[0]: r for r in conn.execute(
            f"SELECT dedup_hash, source, links FROM jobs WHERE dedup_hash IN ({', '.join('?' * len(hashes))})",
            hashes).fetchall()}
        for values in pack:
            if values[0] in existing:
                _, had_source, had_links = existing[values[0]]
                values[source] = ", ".join(dict.fromkeys(_sources(had_source) + _sources(values[source])))
                values[links] = json.dumps(_joined_links(_links(had_links), _links(values[links])))
        seen |= set(existing)
        for h in hashes:
            counts["updated" if h in seen else "inserted"] += 1
            seen.add(h)
        conn.execute(
            f"INSERT INTO jobs ({', '.join(cols)}) VALUES {', '.join([row] * len(pack))} "
            f"ON CONFLICT(dedup_hash) DO UPDATE SET {update}",
            [v for values in pack for v in values],
        )
    return counts


# The columns of a row merge_same_offers reads; title, company_name, location, description and source are compared as
# the records of jobs_master.json are (same_offers of src/discovery/offers.py)
_MERGE_COLUMNS = ["id", "dedup_hash", "source", "links", "url", "title", "company_name", "location", "description",
                  "date_posted", "stage", "stage_updated_at", "notes", "first_seen_at", "last_seen_at"]


def _merged(kept: dict, others: list[dict]) -> dict:
    """The values of kept's row once the rows `others` of the same offer are merged into it: every source and link (a
    row saved with no links: its url, of its first source),
    the latest date_posted, the stage furthest along (STAGES) with its stage_updated_at, every note, the earliest
    first_seen_at and the latest last_seen_at."""
    every = [kept, *others]
    furthest = max(every, key=lambda r: STAGES.index(r["stage"]) if r["stage"] in STAGES else -1)
    return {
        "source": ", ".join(dict.fromkeys(s for r in every for s in _sources(r["source"]))),
        "links": json.dumps(_joined_links(*(
            _links(r["links"]) or [{"source": _sources(r["source"])[0], "url": r["url"]}] for r in every))),
        "date_posted": latest_date(r["date_posted"] for r in every),
        "stage": furthest["stage"],
        "stage_updated_at": furthest["stage_updated_at"],
        "notes": "\n\n".join(dict.fromkeys(r["notes"].strip() for r in every if (r["notes"] or "").strip())) or None,
        "first_seen_at": min(r["first_seen_at"] for r in every),
        "last_seen_at": max(r["last_seen_at"] for r in every),
    }


def merge_same_offers(conn: sqlite3.Connection, profile: str, per_request: int, apply: bool = True) -> list[dict]:
    """The rows of `profile` that are one offer (same_offers), whatever the day each was saved, merged into the row
    seen first (first_seen_at, then id): its values become _merged's, the pipeline_history of the others moves to it,
    the others are deleted with their job_checks, kept's check losing its result unless each row was TOO_FAR; rows read
    per_request at a time. `apply` False: nothing is written. Returns each merge as {"kept": row, "merged": [rows],
    "values": kept's new values}, the rows as read before. The caller commits."""
    titles: dict[tuple, list[int]] = {}
    for row_id, title, name in conn.execute(
            "SELECT id, title, company_name FROM jobs WHERE profile = ?", (profile,)).fetchall():
        if company(name):
            titles.setdefault((norm(title), company(name)), []).append(row_id)
    ids = [i for group in titles.values() if len(group) > 1 for i in group]
    rows = []
    for start in range(0, len(ids), per_request):
        pack = ids[start:start + per_request]
        rows += [dict(zip(_MERGE_COLUMNS, r)) for r in conn.execute(
            f"SELECT {', '.join(_MERGE_COLUMNS)} FROM jobs WHERE id IN ({', '.join('?' * len(pack))})", pack).fetchall()]
    merges = []
    for offer in same_offers(rows):
        kept, *others = sorted(offer, key=lambda r: (r["first_seen_at"], r["id"]))
        merges.append({"kept": kept, "merged": others, "values": _merged(kept, others)})
    if apply:
        for m in merges:
            values, other_ids = m["values"], [r["id"] for r in m["merged"]]
            marks = ", ".join("?" * len(other_ids))
            conn.execute(f"UPDATE jobs SET {', '.join(f'{k} = ?' for k in values)} WHERE id = ?",
                         [*values.values(), m["kept"]["id"]])
            conn.execute(f"UPDATE pipeline_history SET job_id = ? WHERE job_id IN ({marks})",
                         [m["kept"]["id"], *other_ids])
            conn.execute(
                f"UPDATE job_checks SET {', '.join(f'{k} = NULL' for k in RESULT_COLUMNS)} WHERE job_id = ? AND "
                f"(SELECT COUNT(*) FROM job_checks o WHERE o.subject = job_checks.subject AND o.result = ? "
                f"AND o.job_id IN (?, {marks})) <= ?",
                [m["kept"]["id"], TOO_FAR, m["kept"]["id"], *other_ids, len(other_ids)])
            conn.execute(f"DELETE FROM job_checks WHERE job_id IN ({marks})", other_ids)
            conn.execute(f"DELETE FROM jobs WHERE id IN ({marks})", other_ids)
    return merges


# What doubts (src/discovery/place_check.py) reads of a job, and what is printed of it
_CHECKED_COLUMNS = ["id", "title", "company_name", "location", "remote", "description", "source", "work_modes"]
# What a check found, in job_checks
RESULT_COLUMNS = ["result", "town", "km", "towns", "words", "service", "checked_at", "keywords"]


def has_checks(conn: sqlite3.Connection, profile: str) -> bool:
    """True when a job of `profile` has a row in job_checks."""
    return conn.execute("SELECT 1 FROM job_checks JOIN jobs ON jobs.id = job_id WHERE profile = ? LIMIT 1",
                        (profile,)).fetchone() is not None


def jobs_to_check(conn: sqlite3.Connection, profile: str, seen_since: str = "", stage: str | None = None) -> list[dict]:
    """The _CHECKED_COLUMNS of each job of `profile` last seen at `seen_since` or later, at `stage`; every one by
    default."""
    return [dict(zip(_CHECKED_COLUMNS, r)) for r in conn.execute(
        f"SELECT {', '.join(_CHECKED_COLUMNS)} FROM jobs WHERE profile = ? AND last_seen_at >= ? "
        "AND stage = COALESCE(?, stage) ORDER BY id", (profile, seen_since, stage)).fetchall()]


def get_checks(conn: sqlite3.Connection, profile: str, subject: str) -> dict[int, dict]:
    """The RESULT_COLUMNS of each job of `profile` checked on `subject`, by job id; {} in a database that has no such
    columns yet (scripts/turso_init.py adds them)."""
    if "result" not in {r[1] for r in conn.execute("PRAGMA table_info(job_checks)").fetchall()}:
        return {}
    return {r[0]: dict(zip(RESULT_COLUMNS, r[1:])) for r in conn.execute(
        f"SELECT job_id, {', '.join(RESULT_COLUMNS)} FROM job_checks JOIN jobs ON jobs.id = job_id "
        "WHERE profile = ? AND subject = ?", (profile, subject)).fetchall()}


def save_result(conn: sqlite3.Connection, job_id: int, subject: str, found: dict) -> None:
    """Write `found` (some of RESULT_COLUMNS) in the job's row on `subject`. The caller commits."""
    conn.execute(f"UPDATE job_checks SET {', '.join(f'{k} = ?' for k in found)} WHERE job_id = ? AND subject = ?",
                 [*found.values(), job_id, subject])


def save_checks(conn: sqlite3.Connection, checked: dict[int, dict[str, list[str]]], per_request: int) -> None:
    """The reasons of each job checked, by job id then subject, per_request jobs per request: a row already there gets
    its reasons and keeps its picked_at; a job's row on a subject it has no reason for is deleted. The caller commits."""
    now, ids = _now(), list(checked)
    for start in range(0, len(ids), per_request):
        pack = ids[start:start + per_request]
        rows = [(i, subject, json.dumps(reasons, ensure_ascii=False), now)
                for i in pack for subject, reasons in checked[i].items()]
        saved = conn.execute(f"SELECT job_id, subject FROM job_checks WHERE job_id IN ({', '.join('?' * len(pack))})",
                             pack).fetchall()
        gone = [(r[0], r[1]) for r in saved if r[1] not in checked[r[0]]]
        if gone:
            conn.execute(f"DELETE FROM job_checks WHERE {' OR '.join(['(job_id = ? AND subject = ?)'] * len(gone))}",
                         [v for row in gone for v in row])
        if rows:
            conn.execute(
                f"INSERT INTO job_checks (job_id, subject, reasons, picked_at) VALUES "
                f"{', '.join(['(?, ?, ?, ?)'] * len(rows))} "
                "ON CONFLICT(job_id, subject) DO UPDATE SET reasons = excluded.reasons",
                [v for row in rows for v in row])


def delete_checks(conn: sqlite3.Connection, job_ids: list[int], subject: str, per_request: int) -> None:
    """Delete the row of each job on `subject`, per_request jobs per request. The caller commits."""
    for start in range(0, len(job_ids), per_request):
        pack = job_ids[start:start + per_request]
        conn.execute(f"DELETE FROM job_checks WHERE subject = ? AND job_id IN ({', '.join('?' * len(pack))})",
                     [subject, *pack])


def record_api_call(conn: sqlite3.Connection, source: str, period_type: str,
                     period_key: str, calls: int, quota_limit: int | None = None) -> None:
    """Increment a source's call counter for the given period; the caller commits. Best-effort estimate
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


def get_last_complete_date(conn: sqlite3.Connection, profile: str, source: str) -> str | None:
    """Local calendar day (YYYY-MM-DD) of the last complete fetch of `source` for `profile`."""
    row = conn.execute(
        "SELECT last_complete_date FROM source_runs WHERE profile = ? AND source = ?",
        (profile, source),
    ).fetchone()
    return row[0] if row else None


def set_last_complete_date(conn: sqlite3.Connection, profile: str, source: str, day: str) -> None:
    """The caller commits."""
    conn.execute(
        "INSERT INTO source_runs (profile, source, last_complete_date, last_updated) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(profile, source) DO UPDATE SET last_complete_date = excluded.last_complete_date, "
        "last_updated = excluded.last_updated",
        (profile, source, day, _now()),
    )


def record_run_result(conn: sqlite3.Connection, profile: str, run_started_at: str, source: str, status: str,
                      jobs: int, note: str) -> None:
    """One source's result of the run of `profile` started at `run_started_at`; finished now. Written again,
    it replaces the same source's result of that run."""
    conn.execute(
        "INSERT OR REPLACE INTO run_results (profile, run_started_at, source, status, jobs, note, finished_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (profile, run_started_at, source, status, jobs, note, _now()),
    )
    conn.commit()


def get_calls_used(conn: sqlite3.Connection, source: str, period_type: str, period_key: str) -> int:
    """A source's calls recorded for the given period; 0 when none."""
    row = conn.execute(
        "SELECT calls_used FROM api_quota_usage WHERE source = ? AND period_type = ? AND period_key = ?",
        (source, period_type, period_key),
    ).fetchone()
    return row[0] if row else 0


def get_keyword_searches(conn: sqlite3.Connection, profile: str, source: str) -> dict[str, str]:
    """Each keyword of `profile` searched on `source`: its day (YYYY-MM-DD) of last search."""
    return {row[0]: row[1] for row in conn.execute(
        "SELECT keyword, last_searched FROM keyword_searches WHERE profile = ? AND source = ?", (profile, source))}


def set_keywords_searched(conn: sqlite3.Connection, profile: str, source: str, keywords: list[str], day: str) -> None:
    """The caller commits."""
    conn.executemany(
        "INSERT INTO keyword_searches (profile, source, keyword, last_searched) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(profile, source, keyword) DO UPDATE SET last_searched = excluded.last_searched",
        [(profile, source, keyword, day) for keyword in keywords],
    )


def get_profile_search(conn: sqlite3.Connection, profile: str) -> dict | None:
    """The saved search of `profile` (keywords, locations, nearby_km, languages; nearby_km None when it has none);
    None when it has no row."""
    row = conn.execute("SELECT keywords, locations, nearby_km, languages FROM profile_search WHERE profile = ?",
                       (profile,)).fetchone()
    if row is None:
        return None
    return {"keywords": json.loads(row[0]), "locations": json.loads(row[1]), "nearby_km": row[2],
            "languages": json.loads(row[3])}


def set_not_found(conn: sqlite3.Connection, profile: str, locations: list[str]) -> None:
    """The locations of `profile`'s saved search the run did not find; nothing when it has no row. The caller
    commits."""
    conn.execute("UPDATE profile_search SET not_found = ? WHERE profile = ?", (json.dumps(locations), profile))


def get_test_passes(conn: sqlite3.Connection) -> dict[str, str]:
    """Each source's day (YYYY-MM-DD) of last test pass (run_jobs.py test rotation)."""
    return {row[0]: row[1] for row in conn.execute("SELECT source, last_passed FROM test_rotation").fetchall()}


def record_test_pass(conn: sqlite3.Connection, source: str, day: str) -> None:
    """One test run of `source` returned a job: its day of last pass, and one pass more; the caller commits."""
    conn.execute(
        "INSERT INTO test_rotation (source, last_passed, passes) VALUES (?, ?, 1) "
        "ON CONFLICT(source) DO UPDATE SET last_passed = excluded.last_passed, passes = passes + 1",
        (source, day),
    )


def get_spend(conn: sqlite3.Connection, profile: str, service: str, day: str, source: str | None = None) -> float:
    """Money `profile` spent through `service` on `day` (YYYY-MM-DD), by every source or by `source` only; 0 when
    none."""
    where, args = ("AND source = ?", (source,)) if source else ("", ())
    row = conn.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM spend_log WHERE profile = ? AND service = ? AND run_date = ? "
                       f"{where}", (profile, service, day, *args)).fetchone()
    return float(row[0])


def record_spend(conn: sqlite3.Connection, profile: str, service: str, run_date: str, jobs: int | None,
                 cost_usd: float, cost_kind: str, account_month_usd: float | None = None,
                 account_limit_usd: float | None = None, cycle_end: str | None = None,
                 source: str | None = None) -> None:
    """One paid call of `source`. `cost_kind` is 'measured' (difference of the service's own usage counter
    before and after the call) or 'estimate' (price list x jobs, used when the counter is unreadable).
    The caller commits."""
    conn.execute(
        "INSERT INTO spend_log (profile, service, run_date, jobs, cost_usd, cost_kind, "
        "account_month_usd, account_limit_usd, cycle_end, recorded_at, source) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (profile, service, run_date, jobs, cost_usd, cost_kind, account_month_usd, account_limit_usd,
         cycle_end, _now(), source),
    )


def write_once(conn: sqlite3.Connection, key: str, write) -> None:
    """`write(conn)` and `key` in writes_done, in the caller's transaction (the caller commits); nothing when
    `key` is already there: the same write reached the database before its connection was lost."""
    if conn.execute("INSERT OR IGNORE INTO writes_done (key, done_at) VALUES (?, ?)", (key, _now())).rowcount:
        write(conn)

