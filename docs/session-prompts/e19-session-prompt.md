# E19 — Relevance score for every job + ranked viewer

## Goal

Give every collected job a relevance score computed from its **title and description** against the
active profile's keywords, and make the viewer sort by that score, so the relevant jobs among the
~4,100 collected come to the top. This **ranks, it never removes**: no job is filtered out or
deleted anywhere. Title-only filtering was explicitly rejected by the user — relevant roles often
have generic titles (e.g. "Operations Lead" for a Jira-heavy role).

Not in scope: changing what is fetched (E20, E21, E22), freshness (E23), incremental fetching
(E24), meaning-based/embedding matching (E25).

## Setup steps

- Read root `CLAUDE.md`, `config/CLAUDE.md`, `scripts/CLAUDE.md`, `docs/update-checklist.md`.
- Branches: `main` holds the database layer (`src/db.py`, `scripts/build_jobs_db.py`,
  `scripts/query_jobs.py`). The HTML viewer (`scripts/generate_viewer.py`, `viewer/template.html`)
  exists only on branch `dev/job-viewer`, which must stay unmerged until the user approves.
  Do steps 1–4 on `main` and commit; then `git checkout dev/job-viewer && git rebase main` and do
  step 5 there.
- The user has uncommitted changes in `data/raw_jobs/jobs_2026-09-17.json` and
  `data/raw_jobs/jobs_2026-09-23.json`. Never stage them. If a rebase refuses because of them:
  `git stash push -- <those two files>`, rebase, `git stash pop`.

## Exact behaviour

0. **Test-safe DB path.** In `src/db.py`, let an environment variable `SCOUT_DB_PATH` override
   `DB_PATH` (default stays `data/scout.db`). All testing in this session uses a copy via this
   variable.
1. **Config** — new optional block per profile in `config.yaml` / `config.example.yaml`:
   ```yaml
   relevance:
     synonyms:        # alias -> keyword it counts as
       "Product Ops": "Product Operations"
       "Jira Admin": "Jira Administrator"
     extra_terms: []  # French/Spanish equivalents, scored like keywords
     exclude: []      # a title containing one of these scores 0 (the job is still kept)
   ```
   Propose the `extra_terms` (FR + ES versions of each keyword) and a starter `exclude` list to
   the user and wait for approval before writing them. For `exclude`, look at a sample of Reed's
   "Delivery Manager" title matches first and show the user what non-target roles appear.
2. **Scoring module** `src/relevance.py` — pure functions, no I/O:
   - Case-insensitive, accent-insensitive, **word-boundary** matching ("RTE" must not match "shortest").
   - Per distinct keyword (after synonym mapping): +3 if in the title, +1 if only in the description.
   - Exclude word in the title → score 0.
   - Returns `(score, matched_keywords)`. Weights are named constants at the top of the module.
3. **Database** — add `relevance_score INTEGER` and `matched_keywords TEXT` (JSON list) to `jobs`,
   via `ALTER TABLE ... ADD COLUMN` guarded by `try/except sqlite3.OperationalError` in
   `init_schema()`. `build_jobs_db.py` recomputes the score for **every** row on every run
   (keywords may have changed). Use the job's `profile`; rows with no profile (collected before
   profiles were tagged) use `default_profile`.
4. **`query_jobs.py`** — add `--min-score N`; default sort becomes score descending, then date.
5. **Viewer** (on `dev/job-viewer`) — `generate_viewer.py` selects the two new columns. Template:
   default sort by score; a "Minimum relevance" control (default 1 = at least one keyword
   anywhere) with an option to show all; matched keywords shown as small labels under each title;
   a Score column.

## Rules

- Propose the plan and wait for the user's OK before editing code (root CLAUDE.md rule 5).
- Never write to the real `data/scout.db` while testing — copy it and set `SCOUT_DB_PATH`.
- Never delete or hide jobs by default outside the viewer's adjustable minimum-relevance control.
- Explain choices to the user in plain words — they are not a software engineer.

## Reference data

- SG profile keywords (17, in this order): Jira Administrator, Product Ops, Atlassian Consultant,
  Product Operations, Delivery Manager, Delivery Operations, Delivery Excellence, Scrum Master,
  Senior Scrum Master, Agile Coach, Agile Project Manager, Process Improvement, Continuous
  Improvement, Jira, SAFe, RTE, Release Train Engineer. Languages en/fr/es; locations Barcelona, Remote.
- Baseline on 2026-09-24 (word-boundary, case-insensitive, 4,111 jobs): keyword in title = 152;
  keyword in title or description = 455. Your result will differ because of synonyms and
  extra terms — explain the difference.

## Output format

`jobs` table gains exactly two columns: `relevance_score`, `matched_keywords`. No other schema change.

## What NOT to build

- No embeddings, ML, or new dependencies.
- No filtering at collection time; no change to plugins or `run_jobs.py`.
- Don't merge `dev/job-viewer` into `main`.

## Test

- `pytest tests/` with new unit tests for `src/relevance.py`: title vs description weight,
  synonyms, accents (é/e, ñ/n), word boundaries, exclude words.
- On a DB copy: run `build_jobs_db.py`, report how many jobs score ≥1 vs the 455 baseline, show the
  user the top 20 and 20 random score-0 jobs for a sanity check.
- Regenerate the viewer from the copy and open it.

## Standing rules

- Update: root `CLAUDE.md` ("Database", "Known gaps"), `config/CLAUDE.md` (profile fields),
  `scripts/CLAUDE.md`, `README.md`, `config/config.example.yaml`; add this session to
  `docs/session-prompts/README.md`'s index.
- Run `python scripts/check_docs.py` and `pytest tests/` before reporting done.
- Commit only after the user confirms, staging files by name. Do not push.

## Reference

```
python scripts/build_jobs_db.py
python scripts/query_jobs.py --min-score 3
python scripts/generate_viewer.py        # dev/job-viewer branch only
```
