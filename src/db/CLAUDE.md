# src/db — Database Layer

## Files

| File | Role |
|---|---|
| `models.py` | SQLAlchemy ORM models — 6 tables |
| `session.py` | Session factory + `init_db()` |

## Schema rules

- **6 tables:** `companies`, `jobs`, `active_targets`, `pipeline_history`, `contacts`, `outreach_log`
- Every table has a `raw_data JSON` column — stores the complete source payload verbatim. Never trimmed, never optional. Includes `active_targets` and `outreach_log`.
- `companies` and `contacts` have no `profile_id` — they are global across all profiles.
- `jobs` and `active_targets` have `profile_id`.
- `companies.last_contact_lookup DATE` — updated after every successful contact lookup run for that company. Used to skip re-lookup at company level.
- `companies.signal_last_calculated DATE` — updated after every `scout search` run. Tracks when hiring signal was last recalculated for this company.

## Alembic — mandatory

- Never use `Base.metadata.create_all()` after the first `scout init`.
- Every column or table change = a new Alembic migration in `migrations/versions/`.
- Migration naming: `<seq>_<short_description>.py` (e.g. `0002_add_raw_data_to_contacts.py`)
- If a new API field appears in `raw_data` that needs a named column → write a migration, then re-process from cache (no API call needed).

## Key constraints

- `jobs.dedup_hash TEXT UNIQUE NOT NULL` — enforced at DB level, not just in code.
- `pipeline_history`: CHECK that exactly one of `job_id` or `active_target_id` is non-null.
- `pipeline_history` is never deleted — permanent audit log.
- `contacts.job_id` → ON DELETE SET NULL (contact survives if linked job is deleted).
- `pipeline_history.job_id` / `active_target_id` → ON DELETE CASCADE.

## session.py rules

- Session is created per CLI command invocation, not shared globally.
- Always close session in a `finally` block or use context manager.
- `init_db()` is called only by `scout init` — not on every startup.
