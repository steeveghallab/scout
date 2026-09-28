# E26 — Run Scout on a schedule, twice a day, without the laptop

## Goal

Run the daily routine (`python scripts/daily.py --profile <name>`) automatically **twice a day** for
each profile (`SG`, `colombiana`), even when the user's laptop is off, and get the results back into
the repository like a manual run does: the profile's folders under `data/raw_jobs/<profile>/` and
`data/raw_companies/<profile>/`, and `data/scout_dump.sql`. The user then pulls on a laptop and
opens the profile's HTML viewer. Nothing is lost when a run is missed: the last-run day per profile
and source (`source_runs`) already makes the next run cover the gap.

Preferred route: **GitHub Actions** (scheduled workflow). Fallback, if GitHub cannot do it or costs
too much: **Windows Task Scheduler** on a laptop that is not always on, with catch-up.

Not in scope: new sources, source fixes (E20), the viewer, per-profile keywords, a web server, any
paid runner, notifications.

## Verified facts (GitHub docs, checked 2026-09-26 — re-check before building, they change)

- Scheduled workflows use **UTC** by default; a time zone can be given as an IANA string
  (for example `Europe/Madrid`). Shortest interval: 5 minutes. A scheduled run can be **delayed**
  under high load (the start of every hour is busy). It runs on the **default branch** only, on its
  latest commit. In **public** repositories it is disabled after 60 days without repository activity.
  (docs.github.com → "Events that trigger workflows" → `schedule`)
- **GitHub Free, private repository: 2,000 minutes per month** and 500 MB of artifact storage.
  Standard runners are free in public repositories. Linux is the cheapest runner (Windows and macOS
  minutes cost more). (docs.github.com → "About billing for GitHub Actions")
- A job can run up to **6 hours**; the Free plan allows 20 concurrent jobs.
  (docs.github.com → "Actions limits")
- **Standard runners' IP addresses change**; GitHub publishes the ranges (`GET /meta`, key
  `actions`, updated weekly) and advises against using them as an allowlist. **Static IPs exist only
  on larger runners, which need the Team or Enterprise Cloud plan** (paid).
  (docs.github.com → "GitHub-hosted runners")
- The repository is private (root `CLAUDE.md`); confirm it, because the minutes budget depends on it.

## What must be solved (read the code, do not trust this list)

1. **The 2,000-minute budget is the main risk.** Twice a day × 2 profiles × 30 days = 120 runs per
   month, so each run must average **under about 16 minutes** to stay inside 2,000. A full `SG` run
   (55 sources) was much longer than that on 2026-09-25 (several sources ran 5 to 100 minutes). First
   measure a real run of each profile, then decide: fewer runs, a shorter source list for the
   scheduled run, a killable per-source timeout (E20's open item), or a public repository (free
   minutes, but everything committed would be public — the user must decide, never assume).
2. **`config/config.yaml` is never committed.** The workflow must build it at run time from GitHub
   Secrets: the API keys (Adzuna, Careerjet, the global Apify key) and each profile's own
   `apify_api_key`, plus the profiles themselves. Secrets must never be printed in a log or written
   into a committed file. Propose the exact secret names and the config template; the user creates
   the secrets.
3. **The database is not in git**, only its text dump. The workflow restores it from
   `data/scout_dump.sql` first (`scripts/db_restore.py`) and dumps it after (`scripts/db_dump.py`).
   Respect `db.sync_status()`: if both the dump and a laptop database changed, **stop and report**,
   never `--force`.
4. **Careerjet needs a whitelisted IP** (`docs/api-registrations.md` §4), and a standard runner's IP
   changes on every run, so Careerjet answers 403. Options to put to the user: leave Careerjet out of
   the scheduled run (for example an environment variable `SCOUT_SKIP_SOURCES`, honoured by
   `run_jobs.py`, listed in the log) and run it from a laptop; or a paid larger runner with a static
   IP. Do not whitelist GitHub's IP ranges.
5. **Browsers.** Sources with `NEEDS_BROWSER=True` need Chromium (`playwright install chromium`, extra
   minutes on every run). Decide with the user: install it (cost) or skip those sources in the
   scheduled run and list them in the log.
6. **Two profiles.** One job (or a matrix entry) per profile, each running `daily.py --profile X`.
   Two runs must never write at the same time: use a `concurrency` group. Each profile only writes
   its own folders (E25 architecture), so their commits do not overlap, but they share
   `data/scout_dump.sql` — commit and push one after the other, with `git pull --rebase`, and stop on
   any conflict.
7. **Committing back.** `daily.py` commits but never pushes. The workflow pushes to the default
   branch (a scheduled workflow only runs there). Decide the commit author, and make sure a workflow
   push does not trigger a second run. Scheduled runs on the same day as a manual laptop run: the
   day's file merges as it does today (`merge_with_today`), and `--refresh` is not used.
8. **Times.** The user is in Spain. Propose two times in `Europe/Madrid` (the docs allow an IANA time
   zone), away from the top of the hour to limit delays, and say plainly that GitHub may start the
   run late.
9. **Fallback: Windows Task Scheduler** on a laptop that is not always on: two daily triggers, the
   option to run a missed task as soon as possible, and a command per profile. Verify the exact
   setting names in Microsoft's documentation before writing them down.
10. **Failure visibility.** A run that fails must be visible without opening logs: at minimum the
    workflow turns red (GitHub emails the repository owner on a failed workflow by default — verify
    in the docs), and the log lists per source `OK / SUSPECT / ERR / TIMEOUT / SKIPPED`.

## Setup steps

- Read root `CLAUDE.md` (especially rules 0, 8, 15, 17, 18), `scripts/CLAUDE.md`,
  `docs/api-registrations.md`, `config/CLAUDE.md`, `README.md`, and the "Profile system" section.
- Work on `main`. Never stage `config/config.yaml` or another profile's files.
- **Ask the user before any code, in one message:**
  1. Is the repository private, and may it stay private (minutes budget)? Is a public repository
     ever acceptable?
  2. How many runs per day and at what times (proposal: two, 07:30 and 19:30 Europe/Madrid)?
  3. Which profiles run on the schedule (proposal: `SG` and `colombiana`)?
  4. Careerjet, browser sources: left out of the scheduled run, or paid for?
  5. Who creates the GitHub Secrets (the user does; list what is needed)?
- Measure one real run per profile (seconds per source, total minutes) **before** proposing the
  schedule; put the numbers in the tracker below.

## Exact behaviour

1. **`.github/workflows/scout-daily.yml`**: `schedule` (times in the agreed zone) plus
   `workflow_dispatch` so the user can run it by hand from the GitHub page. Linux runner, Python 3.11+,
   `pip install -r requirements.txt`, Chromium only if the user chose to pay for browser sources.
2. **Steps per profile:** build `config/config.yaml` from Secrets → `db_restore.py` (only when the dump
   is newer, as `daily.py` does) → `python scripts/daily.py --profile <name>` → `git pull --rebase` →
   `git push`. Steps stop at the first failure and say which.
3. **Secrets are safe:** no `echo` of a secret, no debug mode, config file deleted at the end, and
   `block_secrets` keeps `config/config.yaml` out of every commit.
4. **A source list for the run:** `SCOUT_SKIP_SOURCES` (comma-separated `SOURCE_NAME`s) skipped and
   printed by `run_jobs.py`; the profile `sources` list still applies. Add tests.
5. **Time limit per run:** `timeout-minutes` on the job, set from the measured duration plus a margin,
   so a hung source cannot burn the monthly minutes.
6. **Document it:** a "Running on a schedule" section in `README.md`, `scripts/CLAUDE.md`, the root
   `CLAUDE.md` (Current implementation status), `config/CLAUDE.md` (the secret names), and the Task
   Scheduler fallback with its exact commands.

## Rules

- Propose the plan and wait for the user's OK before creating the workflow (root rule 5). Creating
  secrets, changing repository settings, or making the repository public is the user's action.
- Test the workflow with `workflow_dispatch` on ONE profile and ONE cheap source first (for example
  `--source jobfluent`) before any full run; report minutes used.
- Never `--force` the database dump, never `push --force`, never commit `config/config.yaml`.
- Say what was verified live and what was not (rule 18). A scheduled trigger cannot be tested by
  waiting: use `workflow_dispatch` for the test and state that the timer itself was not observed.
- Do not bypass any site's protection to make a scheduled run pass.

## Output tracker

| Profile | Full run minutes (measured) | Sources skipped in the scheduled run | Runs per day | Minutes per month | Inside 2,000? |
|---|---|---|---|---|---|

## Test

- `pytest tests/` including the `SCOUT_SKIP_SOURCES` tests.
- One `workflow_dispatch` run for one profile and one source: the workflow is green, the profile's
  folder gets its commit, another profile's folder is untouched, the dump is restored and re-dumped
  without a conflict, and the run's minutes are recorded.

## Standing rules

- Update: root `CLAUDE.md`, `scripts/CLAUDE.md`, `config/CLAUDE.md`, `README.md`,
  `config/config.example.yaml` (if a key is added), `docs/session-prompts/README.md`; update memory.
- Run `python scripts/check_docs.py` and `pytest tests/` before reporting done.
- Commit only after the user confirms, staging files by name; run `scripts/db_dump.py` first.

## Reference

```
python scripts/daily.py --profile SG --dry-run
python scripts/db_restore.py
python scripts/db_dump.py
```
