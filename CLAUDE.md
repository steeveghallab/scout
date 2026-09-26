# Scout — Claude Instructions

## Project overview

Personal Python tool for the user's job search.

**Goal:** a script run once a day that fetches every source and keeps every job relevant to the
active profile (Barcelona or remote; English, French or Spanish postings). A job is never dropped
because of its title. The user filters jobs themselves, in the viewer or with database queries.

Raw collection is flat JSON files, checked into git so they sync between the user's two laptops. A SQLite database (`data/scout.db`, not committed) sits on
top of the passive track for pipeline-stage tracking and API quota counters — see "Database"
below. Two tracks (passive jobs + active companies) run via dedicated, independent scripts:

| Track | What it does | Output |
|---|---|---|
| **Passive** | Finds job postings from job boards | `data/raw_jobs/<profile>/jobs_master.json` → `data/scout.db` |
| **Active** | Discovers companies to target directly | `data/raw_companies/<profile>/companies_master.json` |

Each track's script is a separate, standalone run — there is no unified orchestrator. Pipeline-stage
tracking (Saved → Applied → Interview → Offer → Rejected) exists for the passive track via the
database; the active track has no equivalent yet (Target → Outreach → Meeting, etc.).

---

## Current implementation status

**Daily routine — one command:** `python scripts/daily.py --profile <name>` runs, in order: sync check (restores
the database if the other laptop's dump is newer) → `run_jobs.py` → `consolidate_jobs.py` →
`build_jobs_db.py` → `run_companies.py` → `generate_viewer.py` (where it exists) → `db_dump.py` →
`git commit` of that profile's folders (`data/raw_jobs/<profile>/`, `data/raw_companies/<profile>/`) and
`data/scout_dump.sql` only. It stops at the first failing step and never pushes. `--no-commit` skips the commit; `--dry-run` prints the steps.

**Passive track:** `scripts/run_jobs.py` + `scripts/consolidate_jobs.py`. Runs every working
passive plugin, dedupes within a run (`dedup_hash`) and across days (`source` + `external_id`),
and writes `data/raw_jobs/<profile>/jobs_master.json`. See `scripts/CLAUDE.md`.

**Active track:** `scripts/run_companies.py`. Runs `licorne_society.py` and `frenchtech120.py`
(`src/discovery/sources/active/`), deduped by domain/name, writing
`data/raw_companies/<profile>/companies_master.json`. See `src/discovery/sources/active/CLAUDE.md` and
`docs/dead-sources.md` § "Resolved — passive dead ends that led to a built ACTIVE-track source".

**Database (passive track only):** `data/scout.db`, schema in `src/db.py`. `scripts/build_jobs_db.py`
loads a profile's `jobs_master.json` into it (inserts new jobs as stage `Saved`, refreshes existing jobs'
fields without ever touching their stage). `scripts/query_jobs.py` browses/filters,
`scripts/set_job_stage.py <id> <stage>` moves a job through the pipeline, `scripts/quota_status.py`
shows recorded API usage. Full detail → "Database" section below.

**Viewer:** one searchable HTML page per profile (`scripts/generate_viewer.py --profile X`, `viewer/`),
merged into `main` on 2026-09-26. Each file holds only that profile's jobs.

`src/config.py` loads `config/config.yaml` and is used by `run_jobs.py`. There is no CLI —
every script above is run directly.

**Known gaps** (fixes planned as session prompts E20–E24, see `docs/session-prompts/README.md`):
- Full run of 2026-09-25 (profile `SGManager`, keyword "Manager", per-source results in
  `cache/passive/run_status_2026-09-25.json`): 35 sources OK (arbeitnow and hellowork after fixes the same day), 8 returned 0 records (apec_fr,
  careerjet, france_travail, paradigma_digital, talent_com_fr, workable, swissdevjobs_ch,
  licorne_society), 9 hit the 300 s limit
  (dailyremote, dynamite_jobs, findwork, fourday_week, jobup_ch, reed, tecnoempleo, usajobs,
  wellfound) and jobs_ch ran 1 h 52 min until killed. Causes → `docs/session-prompts/e20-session-prompt.md`.
  2 fetch nothing today: ageelink (its 6 listed jobs are all hybrid/on-site in France, re-checked
  2026-09-25) and licorne_society (jobs site does not resolve). working_nomads was rebuilt
  on 2026-09-25 on its public JSON API (58 remote jobs).
- Most keyword-based sources only search the first 1–5 profile keywords.
- Jobs without a description (most from greenhouse, dailyremote, jobgether, arbeitnow, findwork)
  can only be found by their title.
- Every run re-loads the detail page of jobs already collected on earlier days.
- No tracking of jobs that are no longer posted.
- LinkedIn, Careerjet and InfoJobs have no jobs in `jobs_master.json`.

If contact or outreach features are ever built: only send where it's legal to do so; prefer a
contact already present in a job posting's own description over any contact-enrichment tool; if no
contact is present, the job's URL alone is a sufficient record.

---

## Standing rules for Claude

**After every task: run through `docs/update-checklist.md` before reporting done.** A pre-commit
hook (`scripts/check_docs.py`, see `docs/update-checklist.md`) automatically catches stale counts
and dangling cross-references on every commit — but it can't judge whether prose is still
accurate, so the manual checklist still matters.

0. **My code is not perfect — suspect it first.** When something is not returning correctly (0 results, truncated, wrong, blocked), check my own code before blaming the source or the API: print the exact request sent, read the full response, compare with the official docs and with a real example, and test the edge cases (the last page, empty values, other locales). Only when my side is ruled out, with evidence, say it is the other side. Check every new result for wrong values (dates, descriptions, counts) even when the run reports "OK".
1. **Always update this CLAUDE.md** when architecture, CLI commands, or decisions change
2. **Always update the relevant sub-CLAUDE.md** when implementation rules change in a module
3. **Always update memory files** in `~/.claude/projects/.../memory/` when new decisions are made
4. **Always update `config/config.example.yaml`** when new config keys are added
5. **Never build a feature without confirming the approach first** — propose → confirm → implement
6. **Store everything** — `raw_data` on every externally-sourced record; cache every response before processing
7. **Dates matter** — timestamps stored UTC; date-only comparisons use the local calendar date
8. **Never commit:** `config/config.yaml`, `data/scout.db` (and any `data/scout.db.bak.*`), `cache/`, `data/source_reports/`, `data/exports/`, `data/analysis/`. **Exception, temporary:** `data/raw_jobs/`, `data/raw_companies/` (including their `*_master.json` files), and `data/scout_dump.sql` **are** committed, so state travels between the user's two laptops via git.
9. **Always test before a full run** — `--source <name>` to isolate a new or changed source before running everything
10. **Fetch in parallel where wired up** — `network.max_concurrent` from config
11. **Cache first** — check cache before any fetch; re-process from cache before re-fetching
12. **No silent failures** — every error printed clearly; soft-fail per source; 0 rows on an OK response = `SUSPECT`
13. **Errors are discussed, not auto-fixed** — show and stop; wait for instruction
14. **A full run runs every source** — nothing is excluded by tier. Sources with `NEEDS_BROWSER=True` run whenever Playwright can launch Chromium; the run lists any it had to skip for lack of a browser.
15. **Dump the database before every commit** — run `scripts/db_dump.py` before any `git commit`. The `db-dump` pre-commit hook enforces it, and `scripts/daily.py` does it before its own commit. Never commit `data/scout.db` itself. After `git pull` on the other laptop, run `scripts/db_restore.py` before changing anything (`daily.py` does it automatically when safe). If the dump refuses because both laptops changed the database, stop and let the user choose — never use `--force` on your own.
16. **Never test against the real `data/scout.db`** — copy it to a temp file and test on the copy (set `SCOUT_DB_PATH` to the copy's path). Before reporting done, confirm no test write reached the real database.
17. **Stage files by name** — never commit changes you didn't make (e.g. the user's in-progress `data/raw_jobs/` files).
18. **Aim for the best real solution, not the first result.** Before saying something is impossible, truncated or blocked, exhaust every legitimate route: read the full official documentation (not a summary of one page), test the real API or page, try the documented parameters, look for alternatives. Report what was verified live and what was only unit-tested with fake data — never call the second "done". Legitimate routes only: no defeating captchas or anti-bot checks, no accounts or keys the user has not approved.

---

## Sub-CLAUDE.md index

Detailed implementation rules live in module-level files. Load them when working in those folders.

| Folder | CLAUDE.md covers |
|---|---|
| `config/` | File safety rules, profile fields, API quota reference, how to add a key |
| `docs/` | Planning & research artefacts — career plan, profile source, source-research catalogue, BCN company seed |
| `scripts/` | Standalone repo utilities (not in the `scout` package) — e.g. the source feasibility prober |
| `src/discovery/` | Plugin pattern, fetcher interface, cache TTL, normalization, dedup_hash, per-source limits — **built, active** |
| `src/discovery/sources/active/` | **2 real sources built** (licorne_society, frenchtech120) |
| `src/source_finder/` | Source discovery agent — **DEFERRED, post-v1** (spec retained, not built) |

---

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| CLI | Click — group named `main` (not currently wired up) |
| Storage | Flat JSON files (raw collection, both tracks) + SQLite (passive-track pipeline state, `data/scout.db`, not committed) |
| HTML parsing | BeautifulSoup + lxml |
| RSS | feedparser (Working Nomads) |
| Browser (optional) | Playwright — remaining JS-rendered experimental sources only (wellfound, collective_work, apec_fr, dynamite_jobs, pagepersonnel_fr), `pip install scout[browser]` |
| Job scraping | python-jobspy — indeed_es, indeed_fr (JobSpy); glassdoor uses plain requests+BS4 |
| Scheduling | Manual, once a day |
| Version control | Git — daily branch strategy (day/YYYY-MM-DD → main) |

---

## Folder structure

```
scout/
├── CLAUDE.md                     # This file — project-level rules
├── README.md                     # Copy-paste setup and command reference
├── .gitignore
├── requirements.txt
├── setup.py                      # CLI entry point registration
│
├── config/
│   ├── CLAUDE.md
│   ├── config.yaml               # Real config — NOT in git
│   ├── config.example.yaml       # Template — in git
│   └── cv_versions/              # CV PDF files — in git (private repo)
│
├── data/
│   ├── source_reports/           # Output of `scout sources discover` (deferred) — NOT in git
│   ├── raw_jobs/<profile>/       # One folder per profile: today's daily JSON + jobs_master.json — IN git (temporary exception, see rule 8; `*_test` folders are ignored)
│   │   └── archived/             # Merged daily files, one folder per date, + jobs_master_baseline.json — IN git
│   ├── raw_companies/<profile>/  # companies_master.json from scripts/run_companies.py — IN git (temporary exception, see rule 8)
│   ├── scout.db                  # SQLite — passive-track pipeline state — NOT in git (binary, see rule 15)
│   ├── scout.db.sync             # This laptop's last-synced dump hash — NOT in git
│   ├── scout_dump.sql            # Text dump of scout.db, for cross-laptop sync — IN git
│   └── analysis/                 # Ad hoc analysis outputs (e.g. xlsx overviews) — NOT in git
│
├── cache/                        # NOT in git
│   ├── passive/                  # TTL 24h
│   └── active/                   # TTL 7 days
│
├── docs/                         # Planning & research artefacts — see docs/CLAUDE.md
│   ├── CLAUDE.md
│   ├── career-plan.md
│   └── source-research/          # incl. sources.csv (prober input) + feasibility.{md,csv}
│
├── scripts/                      # Standalone repo utilities — see scripts/CLAUDE.md
│   ├── CLAUDE.md
│   ├── daily.py                  # the whole daily routine in one command, then commit
│   ├── check_sources.py          # source feasibility prober
│   ├── run_jobs.py                # full passive run of a profile → data/raw_jobs/<profile>/jobs_YYYY-MM-DD.json
│   ├── consolidate_jobs.py        # adds a profile's daily files to its jobs_master.json, then archives them
│   ├── run_companies.py           # active-track run → data/raw_companies/<profile>/companies_master.json
│   ├── export_jobs_xlsx.py        # ad hoc: a profile's jobs_master.json → data/analysis/*.xlsx
│   ├── build_jobs_db.py           # a profile's jobs_master.json → data/scout.db (upsert, preserves stage)
│   ├── query_jobs.py              # browse/filter one profile's jobs in data/scout.db
│   ├── set_job_stage.py           # move a job to a new pipeline stage + log to pipeline_history
│   ├── quota_status.py            # show recorded API call usage vs quota
│   ├── db_dump.py                 # data/scout.db → data/scout_dump.sql (for cross-laptop sync)
│   ├── db_restore.py              # data/scout_dump.sql → data/scout.db (backs up existing file first)
│   └── generate_viewer.py         # a profile's jobs in data/scout.db → viewer/scout_viewer_<profile>.html
│
├── viewer/
│   ├── template.html             # Source — search/filter UI, data injected at __JOBS_DATA__
│   └── scout_viewer_<profile>.html  # Generated, one per profile — NOT in git (~10MB, regenerate any time)
│
├── tests/                       # pytest — pure-function tests only (normalize, dedup_hash…)
│
└── src/                         # every subpackage has an __init__.py (see Build notes)
    ├── config.py                # Config loader + profile resolver
    ├── db.py                    # SQLite schema + helpers (jobs, pipeline_history, api_quota_usage)
    ├── discovery/
    │   ├── CLAUDE.md
    │   ├── base.py               # Abstract base: fetch(), normalize(), compute_dedup_hash()
    │   ├── browser.py            # Playwright helper for JS-rendered sources (browser extra)
    │   └── sources/
    │       ├── passive/          # Plugin folder — one .py per source, auto-loaded
    │       └── active/           # Plugin folder — one .py per source, auto-loaded
    │           └── CLAUDE.md
    └── source_finder/            # DEFERRED (post-v1) — placeholder only, not wired up
        ├── CLAUDE.md
        └── discover.py
```

---

## Cache principle

```
fetch → save raw file to cache/ immediately → parse → normalize → write to *_master.json
```

Cache-first on every run: if the write to the master JSON fails, re-process from the raw cache
file — zero extra API calls. If a new API field appears, it's preserved in the raw cache file
even before any script extracts it.

Full cache rules → `src/discovery/CLAUDE.md`

---

## Database

`data/scout.db` (SQLite, `src/db.py` has the schema). Tables are created with `CREATE TABLE IF NOT
EXISTS` on every connection. Covers the passive track only.

**Tables:**
- `jobs` — one row per job, keyed on `dedup_hash`. Loaded from a profile's `jobs_master.json` by
  `build_jobs_db.py --profile X` (a job without a `profile` field is loaded as X's), which never
  overwrites `stage`/`stage_updated_at`/`notes` on a job that's already in the database. `raw_data` is
  not stored here; it stays in `jobs_master.json`.
- `pipeline_history` — one row per stage change, written by `set_job_stage.py`.
- `api_quota_usage` — per-source call counters (`source`, `period_type`, `period_key` →
  `calls_used`, `quota_limit`). `run_jobs.py` records Adzuna's estimated call count against its
  daily (250), weekly (1,000, ISO week) and monthly (2,500) limits whenever a run actually hits
  the API — a same-day rerun served from the cache file isn't counted. The estimate is the
  worst-case formula (keywords × countries × page_cap), a safe upper bound, since Adzuna's own
  pagination can exit early. Adzuna's 25/minute limit isn't tracked or enforced. Other
  quota-capped sources (Careerjet, InfoJobs via Apify) aren't wired up; add them the same way.

- `source_runs` — one row per (profile, source): the local day of that profile's last **complete**
  fetch of the source. `run_jobs.py` reads it before a source runs (`source.since_date`) and moves
  it to today only when the source sets `fetch_completed`. Today only `infojobs_api` (Apify route)
  uses it: it keeps jobs published from that day on, that day included, so nothing published since
  the last run is missed; a failed or skipped run leaves the day where it was.
- `spend_log` — one row per paid call (Apify): profile, date, jobs billed, dollars, `measured`
  (difference of the account's own usage counter before and after the run) or `estimate` (price
  list × jobs, when the counter cannot be read), plus the account's month total, limit and cycle end.
  `scripts/quota_status.py` prints it per profile with what is left of the monthly credit.

**Stages:** Saved → Applied → Interview → Offer → Rejected (any transition allowed, not just
forward).

**Test database:** the environment variable `SCOUT_DB_PATH` points every script at another
database file (e.g. a copy for testing, rule 16). Its dump and sync record then sit next to that
file (`<name>_dump.sql`, `<name>.db.sync`), so nothing run against a copy can write the real
`data/scout_dump.sql`.

**Viewer:** `scripts/generate_viewer.py --profile X` reads that profile's rows of the `jobs` table and
embeds them as JSON directly in `viewer/scout_viewer_X.html` — open the file in a browser, no server
needed, nothing leaves the machine. The file contains nothing of any other profile (jobs, stages, notes),
so it can be given to its owner. It shows every job, newest first; every column header sorts. Search by keyword,
filter by location/date-found/stage/profile/work mode. Read-only —
stage changes still go through `set_job_stage.py`. The generated file is gitignored (~10MB,
regenerate on demand); `viewer/template.html` is the tracked source.

**Sync between the user's two laptops:** `data/scout.db` is never committed — it's binary, git
can't merge two divergent copies. `db_dump.py` exports it to `data/scout_dump.sql` (plain text,
git-tracked); `db_restore.py` rebuilds the local `.db` from that dump (backs up any existing local
`.db` to `data/scout.db.bak.<timestamp>` first, never silently overwrites). The dump runs before
every commit (rule 15). Both laptops can write.

Each laptop records in `data/scout.db.sync` (gitignored) the hash of the dump it last wrote or
restored. `db.sync_status()` compares the database, the dump on disk and that record:
`in_sync` / `local_changes` (safe to dump) / `remote_newer` (restore first — `daily.py` does it
automatically) / `conflict` or `unknown` (both changed — `db_dump.py` refuses; the user chooses
`db_restore.py` or `db_dump.py --force`). Hashes ignore CRLF/LF so git's line-ending conversion
doesn't matter.

---

## Profile system

All personal data lives in `config.yaml` under `profiles:`. **Nothing personal is hardcoded in CLAUDE.md.**

Each profile is a fully self-contained search configuration for one person or one search strategy:
- `keywords`, `languages`, `locations` — what to search for and where (`locations` includes `"Remote"`).
  **Keyword order matters:** most keyword-based sources only use the first 3–5 (Indeed uses only
  the first), and only 17 of 55 sources search by keyword at all — the rest fetch everything and
  rely on the location/remote keep filter.
- `salary_min_employee`, `salary_min_independent`, `salary_currency` — salary floor

- `sources` (optional) — the only sources the profile runs; absent = every source.

`--profile <name>` is **required** on `scripts/run_jobs.py` and `scripts/daily.py` — a run never guesses whose search it is. `default_profile:` in `config.yaml` no longer picks a profile to run; it only names the profile that keeps the plain job key (see below).

**Profiles stay apart** (each person has their own results). Every step takes `--profile X` and only
touches that profile's own places:

| What | Where |
|---|---|
| Daily files, master file, archive | `data/raw_jobs/<profile>/` (path helper: `src/paths.py`) |
| Company list (active track) | `data/raw_companies/<profile>/` — a profile can switch it off with `companies: false` |
| Source cache / run record | `cache/passive/<source>_<profile>_<date>.json`, `run_status_<date>_<profile>.json` |
| Last-run day, Apify spend | database tables `source_runs`, `spend_log` (per profile) |
| HTML viewer | `viewer/scout_viewer_<profile>.html` — only that profile's jobs |
| Database | one shared `data/scout.db`; `jobs.profile` tells whose job a row is |

A profile other than `default_profile` gets its own job key (`scope_hash` in `run_jobs.py`), so the same
posting found by two profiles is two database rows with separate pipeline stages. The default profile keeps
the plain key, so its existing rows stay valid — changing `default_profile` changes which profile that is.
The API quota table is shared on purpose: quotas belong to your API keys, not to a profile. A profile whose
name ends in `_test` is a temporary test profile: its folders are git-ignored and `daily.py` never commits
it. To run two profiles in one day, run `daily.py --profile X` once per profile.
CVs stored in `config/cv_versions/` — one file per version.

Full field reference → `config/CLAUDE.md`. Draft `SG` values (keywords, salary, industries) → `docs/CLAUDE.md`

---

## Data sources

55 passive source plugins on disk (31 confirmed-dead plugins deleted — see `docs/dead-sources.md`), all
run in every full run. Each has a reliability label (`SOURCE_TIER`): **core** stable APIs ·
**best_effort** scrapers/RSS · **experimental** fragile or anti-bot. The label doesn't change
whether a source runs.
Active-track sources (company discovery): 2 real ones built (`licorne_society.py`,
`frenchtech120.py`, ~289 companies collected) — see `src/discovery/sources/active/CLAUDE.md`.

Full source list, tiers, limits, credentials, and per-source rules → `src/discovery/CLAUDE.md`.
Candidate catalogue (~130 sources) + BCN company seed → `docs/CLAUDE.md`.

**Finding new sources** (`scout sources discover`) is **deferred to post-v1** — see `src/source_finder/CLAUDE.md`.
Until then, add a source by hand: one plugin file per source in `src/discovery/sources/{passive,active}/`.

---

## Technical constraints

- **Timeouts:** 10s API / 15s scrapers — from config, never hardcoded
- **Concurrency:** fetch in parallel where wired up (`network.max_concurrent`, default 5)
- **Retries:** APIs — 1 retry, exponential backoff, on timeout/5xx only. Scrapers — no retry; `network.scraper_delay_seconds` (default 2) between requests to the same domain
- **Pages:** paginating sources fetch until a page comes back empty, up to a safety ceiling of `network.max_pages_per_source` (default 20). The ceiling stops sites that ignore the page number from looping forever. Adzuna stays at 2 pages per keyword and country to fit its quota.
- **Detail pages:** `_fetch_description()` never loads the same URL twice in one run, reuses the description of a job already saved in `jobs_master.json` or today's file (`--refresh` turns that off), and only loads it for jobs that pass the keep filter (`BaseSource.run()` normalizes twice: once without detail pages to decide keep/drop, then again for kept jobs)
- **Keep filter:** at normalization, discard a job unless `remote` is true **or** its location matches a profile `locations` entry (e.g. "Barcelona"). Scanning many countries' boards is for their remote listings — on-site roles far from Barcelona are dropped here, not by disabling sources
- **Scraper failure:** soft — warn per source, continue the run
- **Cache write:** HTTP 2xx **and** a body that parses to ≥1 record — never cache errors, empty, or partial responses
- **Silent-breakage:** a source returning 0 records on an OK response is logged `SUSPECT` (≠ `OK: 0 new`); a persisted per-source consecutive-SUSPECT counter prints `⚠ <source> may be broken` after 3 runs
- **Dedup hash:** SHA256 of normalized title + a company key (domain, else normalized name, plus source id when available). Exact formula → `src/discovery/CLAUDE.md`
- **Dedup action on hit:** skip silently + increment counter; print total at end of run
- **Dates:** timestamps stored in UTC; every date-only comparison (TTLs, `date_found`) uses the **local calendar date**
- **raw_data:** on every externally-sourced record — complete payload, never trimmed

---

## Testing strategy

**`tests/`** — a `pytest` suite over the pure functions currently built:
`BaseSource._norm`, `_detect_language`, `_matches_profile`, `_parse_salary_range`,
`compute_dedup_hash` (`src/discovery/base.py`), `config.get_profile`, the database sync check,
the merge/archive/rebuild
behaviour of `scripts/consolidate_jobs.py` (on temp folders), the per-profile folders, database loader
and `daily.py` plan. Run with
`pip install -r requirements-dev.txt` then `pytest tests/`.
Integration = run `scripts/run_jobs.py` or `scripts/run_companies.py`, verify output manually.

| What | How |
|---|---|
| Pure functions — `normalize()`, `compute_dedup_hash()`, salary parsing, `posting_language` detection | `pytest tests/` — fast, no network |
| New or changed source | `python scripts/run_jobs.py --source <name>` (or `run_companies.py --source <name>`) — isolate it before a full run |
| Full run | `python scripts/run_jobs.py --profile <name>`, then `python scripts/consolidate_jobs.py --profile <name>` |
| Scrapers | Spot-check 5–10 results from a single-source run per source |

**Rule:** Never run a new source in a full run without isolating it with `--source` first. Wrong output → stop, discuss, do not auto-fix.

---

## Build notes

**Done:** `setup.py` entry point, `__init__.py` on all code folders, `beautifulsoup4`/`lxml`/`feedparser`/`browser`-extra requirements, `.pre-commit-config.yaml` (blocks committing `config/config.yaml`, runs `scripts/check_docs.py --strict` on every commit — **run `pip install pre-commit && pre-commit install` once per clone/laptop to activate**), `requirements.txt` pinned to exact versions, `tests/` (`requirements-dev.txt` adds `pytest`).
