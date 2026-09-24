# E24 — Only load detail pages for new jobs

## Goal

Stop re-loading a job's detail page when that job was already collected on an earlier day. Every
**new** job still gets its full description — nothing is filtered by title. This makes daily runs
faster and less likely to get blocked. It adds no new jobs by itself.

Not in scope: which sources run (E20), keyword coverage (E21), relevance (E19).

## Setup steps

- Read root `CLAUDE.md`, `src/discovery/CLAUDE.md` (the `description` rule: every record, every
  source), `src/discovery/base.py`, `scripts/run_jobs.py`.
- Work on `main`. Never stage the user's uncommitted `data/raw_jobs/` files.
- This touches ~33 plugins. If the session runs long, split it: first half of the tracker in one
  session, the rest in the next.

## Exact behaviour

1. **Known jobs.** `run_jobs.py` loads `data/raw_jobs/jobs_master.json` once per run into a map
   `{(source, external_id): description}` and passes it to each source (e.g. a `known` attribute
   on `BaseSource`).
2. **Helper** on `BaseSource`, e.g. `_description_for(external_id, url, selector=None)`: returns
   the stored description when the job is known, otherwise calls `_fetch_description()`. It counts
   fetched vs reused per source for the run summary.
3. **Per plugin:** make `normalize()` compute `external_id` from the listing data **before** any
   detail fetch, then use the helper instead of fetching directly. Where the listing already has
   the location, apply the existing keep filter (remote or profile location) **before** the detail
   fetch — today `BaseSource.run()` loads the detail page first and filters after.
4. Run summary prints per source: detail pages fetched / reused.

## Rules

- Propose the plan and wait for the user's OK before editing code (root CLAUDE.md rule 5).
- Never filter by title or keyword at any point.
- The `description` field must still be filled for every record (reused or fetched).
- Test each changed plugin with `--source` before the next; a broken plugin is recorded and
  discussed, not silently patched (rule 13).
- Known limitation to state to the user: an employer editing a posting's text after first
  collection won't be picked up.

## Reference data

- Measured 2026-09-24 across 9 daily files: 41% of records were jobs already seen on an earlier
  day. For detail-page sources, 70 of 940 records were re-seen — expected to grow with daily runs,
  since a posting stays listed for weeks.
- Plugins that load a detail page per job (from the code, 2026-09-24): apec_fr, careerjet,
  collective_work, dailyremote, dynamite_jobs, findwork, fourday_week, france_travail,
  germantechjobs_de, glassdoor, hellowork, indeed_es, indeed_fr, jobfluent, jobgether, jobs_ch,
  jobspresso, jobup_ch, kairosds, lennys_jobs, linkedin, manfred, nodesk, paradigma_digital, reed,
  remote_es_list, remotefr, swissdevjobs_ch, talent_com_fr, tecnoempleo, usajobs, wellfound,
  workable. Confirm each by reading it — some may not.

## Output format

Same record schema as `normalize()` today — no new fields.

## What NOT to build

- No change to listing fetches or caching; no title/keyword filtering.

## Test

- Unit test for the helper (known → reused, unknown → fetched).
- For each plugin: run `--source <name>` twice on consecutive days (or with a hand-made known map)
  and show detail pages fetched drop to ~0 for known jobs.
- `pytest tests/`.

## Output tracker

| Plugin | Detail fetch confirmed | external_id before fetch | Keep filter before fetch | Fetched / reused (2nd run) | Status |
|---|---|---|---|---|---|

## Standing rules

- Update: `src/discovery/CLAUDE.md` (base interface), root `CLAUDE.md` ("Known gaps"),
  `scripts/CLAUDE.md`; add this session to `docs/session-prompts/README.md`'s index.
- Run `python scripts/check_docs.py` and `pytest tests/` before reporting done.
- Commit only after the user confirms, staging files by name. Do not push.

## Reference

```
python scripts/run_jobs.py --source dailyremote
```
