# src/db — Database Layer

## Files

| File | Role |
|---|---|
| `models.py` | SQLAlchemy ORM models — 6 tables |
| `session.py` | Session factory + `init_db()` |

## Schema rules

- **6 tables:** `companies`, `jobs`, `active_targets`, `pipeline_history`, `contacts`, `outreach_log`
- `raw_data JSON` on every table populated from an external source: `companies`, `jobs`,
  `contacts`, `outreach_log`. Complete payload verbatim, never trimmed, never optional.
  `active_targets.raw_data` = snapshot of the triggering job/company at promotion.
  `pipeline_history` has **no** `raw_data` — it is a pure internal audit log.
- `companies` and `contacts` have no `profile_id` — they are global across all profiles.
- `jobs` and `active_targets` have `profile_id`.
- `companies.last_contact_lookup DATE` — updated after every successful contact lookup run for that company. Used to skip re-lookup at company level.
- `companies.signal_last_calculated DATE` — updated after every `scout search` run. Tracks when hiring signal was last recalculated for this company.

## Alembic — the only schema mechanism

- **`Base.metadata.create_all()` is never used** — not even on first init.
- `migrations/versions/0001_initial.py` creates the full 6-table schema.
- `scout init` runs `alembic upgrade head` against a fresh DB file.
- Every later column or table change = a new numbered migration. Naming: `<seq>_<short_description>.py`
  (e.g. `0002_add_raw_data_to_contacts.py`).
- If a new API field appears in `raw_data` that needs a named column → write a migration, then
  re-process from cache (no API call needed).
- `migrations/env.py` must load `database.path` from `config.yaml`, set
  `sqlalchemy.url = sqlite:///<path>` at runtime, and point `target_metadata` at
  `db.models.Base.metadata`. `alembic.ini` carries no URL. (See root CLAUDE.md Build notes.)

## Key constraints

- `jobs.dedup_hash TEXT UNIQUE NOT NULL` — enforced at DB level, not just in code. Hash input
  handles null domains and stable source ids — see `src/discovery/CLAUDE.md`.
- `pipeline_history`: CHECK that exactly one of `job_id` or `active_target_id` is non-null.
- `pipeline_history` is never deleted — permanent audit log.
- `outreach_log.contact_id` NOT NULL. `job_id` and `active_target_id` are both optional and
  independent (an outreach may reference a job, an active target, both, or neither).
- `contacts.job_id` → ON DELETE SET NULL (contact survives if linked job is deleted).
- `pipeline_history.job_id` / `active_target_id` → ON DELETE CASCADE.

## Concurrency & writes

- Source fetchers run in parallel (`network.max_concurrent`), but **every INSERT/UPDATE runs on a
  single writer thread** — SQLite has no concurrent writers. Fetchers return normalized records;
  the main thread writes them.
- Open every connection with `PRAGMA journal_mode=WAL;` and `PRAGMA busy_timeout=5000;`.
- `PRAGMA foreign_keys=ON;` on every connection — SQLite defaults it off, so the FK/CASCADE rules
  above are inert without it.

## session.py rules

- Session is created per CLI command invocation, not shared globally.
- Always close session in a `finally` block or use context manager.
- `init_db()` (called only by `scout init`) runs `alembic upgrade head` — it does not build tables itself.
