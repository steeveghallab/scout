# Scout — Claude Instructions

## Project overview

Personal Python tool for the user's job search, run once a day. It fetches every source and keeps
every job relevant to the active profile (its places, or remote). A job is never dropped because of
its title. The user filters jobs themselves, in the viewer or with database queries.

| Track | What it does | Output |
|---|---|---|
| **Passive** | Finds job postings from job boards | `data/raw_jobs/<profile>/jobs_master.json` → `data/scout.db` |
| **Active** | Discovers companies to target directly | `data/raw_companies/<profile>/companies_master.json` |

**Daily routine:** `python scripts/daily.py --profile <name>`: sync check → `run_jobs.py` →
`consolidate_jobs.py` → `build_jobs_db.py` → `run_companies.py` → `generate_viewer.py` →
`db_dump.py` → `git commit` of that profile's data folders and `data/scout_dump.sql`. Stops at the
first failing step, never pushes. `--no-commit`, `--dry-run`. Every script → `scripts/CLAUDE.md`.

If contact or outreach features are ever built: only send where it's legal to do so; prefer a
contact already present in a job posting's own description over any contact-enrichment tool; if no
contact is present, the job's URL alone is a sufficient record.

---

## Standing rules for Claude

**RULE NUMBER ONE — one source at a time, tested live before the next.** Never change several
sources at once. For each source: (1) check the live site to see where and how the value can be
captured; (2) change that one plugin; (3) run it live on ONE real job posting and compare what it
saved with what the site shows; (4) only then move to the next source. Report the live result per
source, not unit-test counts. Never report a fix as done before step 3 worked.

**After every task: run through `docs/update-checklist.md` before reporting done.**

0. **My code is not perfect — suspect it first.** When something is not returning correctly (0 results, truncated, wrong, blocked), check my own code before blaming the source or the API: print the exact request sent, read the full response, compare with the official docs and with a real example, and test the edge cases (the last page, empty values, other locales). Only when my side is ruled out, with evidence, say it is the other side. Check every new result for wrong values (dates, descriptions, counts) even when the run reports "OK".
1. **Keep this CLAUDE.md minimal** — change it only when a rule, command or constraint changes; no status, history, test lists or detail that a sub-CLAUDE.md, a docstring or the code already holds
2. **Always update the relevant sub-CLAUDE.md** when implementation rules change in a module
3. **Always update memory files** in `~/.claude/projects/.../memory/` when new decisions are made
4. **Always update `config/config.example.yaml`** when new config keys are added
5. **Never build a feature without confirming the approach first** — propose → confirm → implement
6. **Store everything** — `raw_data` on every externally-sourced record; cache every response before processing
7. **Dates matter** — timestamps stored UTC; date-only comparisons use the local calendar date
8. **Never commit:** `config/config.yaml`, `data/scout.db` (and any `data/scout.db.bak.*`), `cache/`, `data/source_reports/`, `data/exports/`, `data/analysis/`. **Exception, temporary:** `data/raw_jobs/`, `data/raw_companies/` and `data/scout_dump.sql` **are** committed, so state travels between the user's two laptops via git.
9. **Always test before a full run** — `--source <name>` to isolate a new or changed source before running everything
10. **Fetch in parallel where wired up** — `run_jobs.py` runs `network.max_concurrent` sources at once, each in its own process
11. **Cache first** — check cache before any fetch; re-process from cache before re-fetching
12. **No silent failures** — every error printed clearly; soft-fail per source; 0 rows on an OK response = `SUSPECT`
13. **Errors are discussed, not auto-fixed** — show and stop; wait for instruction
14. **A full run runs every source** — nothing is excluded by tier. Sources with `NEEDS_BROWSER=True` run whenever Playwright can launch Chromium; the run lists any it had to skip for lack of a browser.
15. **Dump the database before every commit** — run `scripts/db_dump.py` before any `git commit` (the `db-dump` pre-commit hook enforces it). Never commit `data/scout.db` itself. After `git pull` on the other laptop, run `scripts/db_restore.py` before changing anything. If the dump refuses because both laptops changed the database, stop and let the user choose — never use `--force` on your own.
16. **Never test against the real `data/scout.db`** — copy it to a temp file and test on the copy (set `SCOUT_DB_PATH` to the copy's path). Before reporting done, confirm no test write reached the real database.
17. **Stage files by name** — never commit changes you didn't make (e.g. the user's in-progress `data/raw_jobs/` files).
18. **Aim for the best real solution, not the first result.** Before saying something is impossible, truncated or blocked, exhaust every legitimate route: read the full official documentation (not a summary of one page), test the real API or page, try the documented parameters, look for alternatives. Report what was verified live and what was only unit-tested with fake data — never call the second "done". Legitimate routes only: no defeating captchas or anti-bot checks, no accounts or keys the user has not approved.

---

## Sub-CLAUDE.md index

| Folder | CLAUDE.md covers |
|---|---|
| `config/` | File safety rules, profile fields, API quota reference, how to add a key |
| `docs/` | Career plan, source-research catalogue and prober files, BCN company seed, dead sources |
| `scripts/` | Every standalone script: what it reads, writes and prints |
| `src/discovery/` | Plugin pattern, fetcher interface, cache, normalization, dedup_hash, rules for changing a source |
| `src/discovery/sources/active/` | The 2 active-track sources (licorne_society, frenchtech120) |
| `src/source_finder/` | Source discovery agent — **deferred**, spec only, not built |

Open work and per-source issue status → `docs/session-prompts/`.

---

## Database

`data/scout.db` (SQLite, schema in `src/db.py`), passive track only, never committed. Tables:
`jobs` (one row per job; `build_jobs_db.py` never overwrites `stage`/`notes`), `pipeline_history`,
`api_quota_usage`, `source_runs` (per profile and source: day of the last complete fetch, read by
`BaseSource.fetch_since()`), `spend_log` (Apify spend).
Stages: Saved → Applied → Interview → Offer → Rejected (any transition allowed), changed only with
`set_job_stage.py`.

**Sync between the two laptops:** `db_dump.py` writes `data/scout_dump.sql` (committed);
`db_restore.py` rebuilds the `.db` from it (backing up the old one first). `data/scout.db.sync`
records the last dump hash this laptop wrote or restored; `db.sync_status()` says `in_sync`,
`local_changes`, `remote_newer` or `conflict`/`unknown` (the user chooses).

---

## Profile system

All personal data lives in `config.yaml` under `profiles:`. **Nothing personal is hardcoded in CLAUDE.md.**
`--profile <name>` is **required** on every script that collects, merges, loads, exports or lists
jobs. Profiles stay apart: each has its own data folders, cache files, viewer and database rows. A
profile name ending in `_test` is never committed. `default_profile` only names the profile whose jobs
keep the plain job key (`scope_hash` in `run_jobs.py`); changing it changes those keys. Field
reference → `config/CLAUDE.md`.

---

## Data sources

54 passive source plugins on disk, all run in every full run (dead ones → `docs/dead-sources.md`).
Plugin rules → `src/discovery/CLAUDE.md`; what each source does → the plugin's own docstring.

---

## Technical constraints

- **Timeouts, pages, concurrency, time limit:** from `network.*` in config, never hardcoded
- **Retries:** APIs — 1 retry, exponential backoff, on timeout/5xx only. Scrapers — no retry; `network.scraper_delay_seconds` between requests to the same domain
- **Keep filter:** discard a job unless `remote` is true **or** its location matches a profile `locations` entry **or** names one of its `nearby_locations`
- **Cache write:** HTTP 2xx **and** a body that parses to ≥1 record — never cache errors, empty, or partial responses
- **Silent-breakage:** 0 records on an OK response is logged `SUSPECT` (≠ `OK: 0 new`)
- **Dates:** `date_posted` = the **latest** publication date seen for the job
- **raw_data:** on every externally-sourced record — complete payload, never trimmed

---

## Testing

`pytest tests/` (no network). A new or changed source: one keyword, 1–2 pages first, then
`python scripts/run_jobs.py --profile <name> --source <name>`. Wrong output → stop, discuss, do not auto-fix.
