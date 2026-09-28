# E27 — Run sources in parallel, each in its own process, with a time limit that really kills

## Goal

Make a full run of `scripts/run_jobs.py` faster by running several sources at the same time, and
make the per-source time limit actually stop a source. Today `run_jobs.py` runs the profile's
sources one after another (`for position, (mod, cls) in enumerate(all_plugins, ...)`), so a run
takes the sum of every source's time. Each source runs in a daemon thread (`_run_with_timeout`);
on timeout the thread is abandoned but keeps running — with its browser — and can still write its
cache file later.

Change: each source runs in **its own process**, up to `network.max_concurrent` processes at once
(default 5 — the key is documented in root `CLAUDE.md` rule 10 but no script reads it yet). A
source that reaches `network.max_seconds_per_source` has its process — and every child process,
including Chromium — killed. The main process stays the only one that writes today's file, the
run-status file and the database.

This session replaces E20 "Left to do" item 1.

Not in scope: fixing slow sources themselves (dynamite_jobs, wellfound, reed — E20), keyword
coverage (E21), scheduling (E26), `daily.py` changes beyond what the new flag needs.

## Setup steps

- Read root `CLAUDE.md`, `scripts/CLAUDE.md`, `src/discovery/CLAUDE.md`, `docs/update-checklist.md`.
- Read all of `scripts/run_jobs.py` and `src/discovery/base.py` before proposing anything.
- Work on `main`. Never stage the user's `data/raw_jobs/<profile>/` files.

## Exact behaviour

1. **Plan first.** Show the user the design (how a source process is started, how its jobs come
   back, how it is killed on Windows, what the log looks like) and wait for OK before editing code.
2. **One process per source.** The main process starts a worker for one source (for example
   `python scripts/run_jobs.py --profile X --worker <source> --result-file <tmp>`, or
   `subprocess` with `sys.executable`; the user's laptops are Windows, so `multiprocessing` uses
   spawn — plugins are auto-loaded from files, check they load in a fresh process). The worker:
   builds the source with the same `config` the main process uses (incl. `cache_dir`,
   `known_jobs_files`, `profile_name`, `since_date`), calls `source.run(profile)`, and writes to the
   result file: the jobs, `fetch_completed`, `spend_events`, and an error message if it failed.
3. **Parallel.** At most `network.max_concurrent` workers run at once; when one finishes the next
   source starts. Browser sources (`NEEDS_BROWSER=True`) count toward the same limit; if Chromium
   memory is a problem, propose a separate lower limit for them.
4. **Time limit that kills.** A worker still running after `network.max_seconds_per_source` is
   killed with its whole process tree (on Windows `taskkill /T /F /PID <pid>`, or `psutil` if it is
   already installed — do not add a dependency without asking). Reported `TIMEOUT` as today. Its
   jobs are not saved and it must not be able to write a cache file afterwards.
5. **The main process does all shared writes**, one source at a time, as each worker finishes:
   `scope_hash` + dedup against `seen_hashes`, `write_today()`, `_record_status()`,
   `_record_run_outcome()` (from the worker's `fetch_completed` / `spend_events`), and the Adzuna
   quota row (`adzuna_from_cache` checked before the worker starts, as today). No worker writes
   today's file, the run-status file or `data/scout.db`.
6. **Log.** Every line a worker prints is shown live, prefixed with its source name, so parallel
   output stays readable. `START`, `OK` / `SUSPECT` / `ERR` / `TIMEOUT`, `saved: N jobs` stay as
   today. The end summary is unchanged, plus the number of sources run in parallel.
7. **`--source <name>`** still runs one source (one worker). Add `--sequential` (or
   `max_concurrent: 1`) so the old one-at-a-time order is still available.
8. **Same host, not at the same time.** Before enabling parallel runs, list which sources call the
   same host (for example several ATS plugins, `indeed_es` / `indeed_fr` via JobSpy). Sources on
   the same host never run at the same time; `network.scraper_delay_seconds` stays per source.

## Rules

- Propose the plan and wait for the user's OK before editing code (root rule 5).
- Never write test data to the real `data/scout.db` — set `SCOUT_DB_PATH` to a copy for any test
  that runs `run_jobs.py` (it records Adzuna quota rows) (rule 16).
- Smallest test first (see Test). No full run without the user's yes: it calls every real site,
  uses ~50 of Adzuna's 250 daily calls, and InfoJobs may spend Apify credit.
- A killed source must leave no orphan process: check with Task Manager / `tasklist` after a test.
- Every error is printed; a worker that crashes is `ERR`, never silent (rule 12).

## Reference data

- Slowest sources in the SGManager full run (seconds, run one by one): reed ~840, dailyremote ~410
  (cold), fourday_week ~400, findwork ~390, usajobs ~370, jobup_ch ~230, tecnoempleo ~230,
  ageelink ~200; dynamite_jobs and wellfound never finished a cold run.
- `network.max_seconds_per_source` default 900; `network.max_concurrent` default 5 (to add to
  `config.example.yaml` if missing).
- The run-status file: `cache/passive/run_status_<date>_<profile>.json`.

## Output format

Same job records, same today's file, same run-status file, same summary — no new fields.

## What NOT to build

- No change to any plugin, to `BaseSource`, or to the keep filter.
- No async rewrite, no new dependency without asking.
- No change to `daily.py` except passing through `--sequential` if the user wants it.

## Test

1. `pytest tests/` — add tests with **stub plugins, no network**: one fast source, one that sleeps
   past a 2-second limit (must end `TIMEOUT` and its process must be gone), one that raises (`ERR`),
   one that returns 0 jobs (`SUSPECT`); check today's file gets only the fast source's jobs and the
   run-status file has all four.
2. Small live test: a git-ignored test profile (name ending `_test`) with one keyword and a
   `sources:` list of 4 quick sources (e.g. remoteok, himalayas, jobicy, working_nomads) plus
   `max_pages_per_source: 2`, with `SCOUT_DB_PATH` on a copy. Compare wall-clock time with
   `--sequential` on the same profile.
3. Kill test: the same test profile with `max_seconds_per_source` set very low (e.g. 5) and one
   browser source (e.g. collective_work) — it must end `TIMEOUT` with no Chromium left running.
4. Full run only after the user says yes; report total time vs the one-by-one run.

## Output tracker

| Step | Result |
|---|---|
| Plan agreed | |
| Stub tests pass | |
| Small live test (parallel vs sequential time) | |
| Kill test (no orphan processes) | |
| Full run (user's yes) | |

## Standing rules

- Update `scripts/CLAUDE.md` (run_jobs.py section), root `CLAUDE.md` (rule 10 wording if the key
  changes, "Technical constraints" → Concurrency and time limit, "Known gaps"),
  `config/config.example.yaml` + `config/CLAUDE.md` (`network.max_concurrent`), and the session
  prompts index. Current facts only — no dates or history in the docs.
- Run `python scripts/check_docs.py` and `pytest tests/` before reporting done.
- Commit only after the user confirms, staging files by name. Do not push.

## Reference

```
python scripts/run_jobs.py --profile SG                    # full run (user's yes first)
python scripts/run_jobs.py --profile SG --source remoteok  # one source
```
