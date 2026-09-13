# src/db — Database Layer

> **STATUS: NOT BUILT.** No `models.py`, no `session.py`, no `scout.db`, no Alembic migrations
> exist yet — this is spec only. Everything works today through the DB-free JSON pipeline
> (`scripts/run_jobs.py` + `scripts/consolidate_jobs.py`), not this module. Do not implement
> against this spec without re-confirming the approach first.

Full schema rules, Alembic migration rules, key constraints, concurrency/writer-thread rules,
and `session.py` rules → `docs/full-tool-spec.md` § "src/db — Database Layer".
