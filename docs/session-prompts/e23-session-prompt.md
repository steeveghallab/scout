# E23 — Know which jobs are still posted

## Goal

Record when each job was first and last seen in a collection run, and mark jobs that haven't been
seen for a while as probably no longer posted, so the user doesn't spend time applying to dead ads.
Nothing is deleted.

Not in scope: incremental fetching (E24), relevance scoring (E19).

## Setup steps

- Read root `CLAUDE.md`, `scripts/CLAUDE.md`, `src/db.py`, `scripts/consolidate_jobs.py`,
  `scripts/build_jobs_db.py`.
- DB and consolidate changes on `main`; viewer changes on `dev/job-viewer` after
  `git rebase main` (that branch stays unmerged until the user approves). Never stage the user's
  uncommitted `data/raw_jobs/` files; stash them if a rebase refuses.

## Exact behaviour

1. **`consolidate_jobs.py`** merges daily files into the existing master and then moves them into
   `data/raw_jobs/archived/<date>/`, so later merges only see new files. Add `first_seen` and
   `last_seen` to master records: when a merged daily record's key is already in the master, update
   its `last_seen` to that file's date (keep the earliest record's other fields as today). Backfill
   both dates once from the archive folders (`--rebuild` already reads them all);
   `archived/jobs_master_baseline.json` jobs have no daily file — leave their dates empty and say so.
2. **Database** — today `db.upsert_job()` sets `last_seen_at` to "now" for every job on every
   build, so it only says when the build ran. Store the data-derived `first_seen` / `last_seen`
   instead (guarded `ALTER TABLE` if new columns are needed).
3. **Active flag** — a job is "still posted" if `last_seen` is within 14 days of the **newest daily
   file's date** (not today's date — a pause in running must not expire everything). Make 14 a
   named constant.
4. **Viewer** (`dev/job-viewer`): hide not-recently-seen jobs by default with a toggle to show
   them; show "last seen N days ago" and "posted N days ago".

## Rules

- Propose the plan and wait for the user's OK before editing code (root CLAUDE.md rule 5).
- Never write to the real `data/scout.db` while testing — use a copy (root CLAUDE.md rule 16).
- Tell the user this limitation plainly: sources that cap pages may not re-list an old job every
  day, so "not seen for 14 days" is an estimate, not proof the job is gone. Company ATS boards
  (Greenhouse, Lever, Ashby…) list everything each run and are reliable.

## Reference data

- Daily files: `data/raw_jobs/jobs_YYYY-MM-DD.json` (9 files from 2026-09-07 to 2026-09-23 as of
  2026-09-24; runs have been irregular).

## Output format

`jobs_master.json` records gain `first_seen`, `last_seen` (ISO dates). DB gains matching columns.

## What NOT to build

- No deletion of old jobs; no checking job URLs live (too many requests).

## Test

- Unit test for the first/last-seen logic with three small fake daily files.
- On a DB copy: run consolidate + build; report counts active vs not-recently-seen.
- `pytest tests/`.

## Standing rules

- Update: `scripts/CLAUDE.md`, root `CLAUDE.md` ("Database", "Known gaps"), `README.md`; add this
  session to `docs/session-prompts/README.md`'s index.
- Run `python scripts/check_docs.py` and `pytest tests/` before reporting done.
- Commit only after the user confirms, staging files by name. Do not push.

## Reference

```
python scripts/consolidate_jobs.py
python scripts/build_jobs_db.py
python scripts/generate_viewer.py      # dev/job-viewer branch only
```
