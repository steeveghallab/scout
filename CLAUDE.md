# Scout — Claude Instructions

## Project overview

Personal Python tool for the user's job search.

**Goal:** a script run once a day that fetches every source and keeps every job relevant to the
active profile (Barcelona or remote; English, French or Spanish postings). A job is never dropped
because of its title. The user filters jobs themselves, in the viewer or with database queries.

Raw collection is flat JSON files, checked into git so they sync between the user's two laptops. A
SQLite database (`data/scout.db`, not committed) sits on top of the passive track for
pipeline-stage tracking and API quota counters — see "Database" below. Two tracks:

| Track | What it does | Output |
|---|---|---|
| **Passive** | Finds job postings from job boards | `data/raw_jobs/<profile>/jobs_master.json` → `data/scout.db` |
| **Active** | Discovers companies to target directly | `data/raw_companies/<profile>/companies_master.json` |

Pipeline-stage tracking (Saved → Applied → Interview → Offer → Rejected) exists for the passive
track only.

---

## Current implementation status

**Daily routine — one command:** `python scripts/daily.py --profile <name>` runs, in order: sync
check (restores the database if the other laptop's dump is newer) → `run_jobs.py` →
`consolidate_jobs.py` → `build_jobs_db.py` → `run_companies.py` → `generate_viewer.py` →
`db_dump.py` → `git commit` of that profile's folders (`data/raw_jobs/<profile>/`,
`data/raw_companies/<profile>/`) and `data/scout_dump.sql` only. It stops at the first failing
step and never pushes. `--no-commit` skips the commit; `--dry-run` prints the steps.

**Passive track:** `scripts/run_jobs.py` + `scripts/consolidate_jobs.py`. Runs the profile's
passive plugins, dedupes within a run (`dedup_hash`) and across days (`source` + `external_id`),
and writes `data/raw_jobs/<profile>/jobs_master.json`. See `scripts/CLAUDE.md`.
Every job carries its publication date (`date_posted`) wherever the site shows it — the list, the
job page or "N days ago" text — and **the latest date seen always wins**: when a saved job comes
back with a later date, the merge moves the date forward and tags the job `republished`. The
language (`posting_language`: en/es/fr/de/ca/pt) is detected from the ad's title + description.

**Active track:** `scripts/run_companies.py`. Runs `licorne_society.py` and `frenchtech120.py`
(`src/discovery/sources/active/`), deduped by domain/name, writing
`data/raw_companies/<profile>/companies_master.json`. See `src/discovery/sources/active/CLAUDE.md`.

**Database (passive track only):** `data/scout.db`, schema in `src/db.py`. `build_jobs_db.py`
loads a profile's `jobs_master.json` (new jobs as stage `Saved`, existing jobs' fields refreshed,
stage never touched). `query_jobs.py` browses/filters, `set_job_stage.py <id> <stage>` moves a
job, `quota_status.py` shows API usage and Apify spend. Detail → "Database" below.

**Viewer:** one searchable HTML page per profile (`scripts/generate_viewer.py --profile X`,
`viewer/`), holding only that profile's jobs.

`src/config.py` loads `config/config.yaml`. There is no CLI — every script is run directly.

**Known gaps** (open session prompts → `docs/session-prompts/README.md`):
- Sources returning 0 kept jobs: licorne_society (jobs site does not resolve), paradigma_digital (single Madrid
  office, no per-job remote signal), talent_com_fr (no remote filter on the site, `l=` only takes
  French cities). Detail → `src/discovery/CLAUDE.md`.
- findwork caches its list even when some detail pages failed; those jobs stay without a
  description until the cache expires (24 h).
- The in-process time limit (`network.max_seconds_per_source`) cannot stop a source that keeps
  running (E27).
- Most keyword-based sources only search the first 1–5 profile keywords.
- Jobs without a description (most from greenhouse, dailyremote, arbeitnow, findwork)
  can only be found by their title.
- No tracking of jobs that are no longer posted.
- SG's `jobs_master.json` has not been consolidated since 17 Sept: the daily files of 17, 18, 23
  and 27 Sept are not merged, so LinkedIn and InfoJobs have no jobs in it yet, and SG's saved jobs
  don't have the latest-date rule or the `republished` tag applied yet.
- `query_jobs.py` shows neither the publication date (`date_posted`) nor the tags; the viewer
  shows the publication date and the `republished` badge, not the other tags (`hybrid`, skills).
- Careerjet's `date` is the day Careerjet last refreshed an ad, not its first publication.
- Jobs saved before 2026-09-29 from dailyremote, glassdoor and jobgether have no publication date
  (it is only on the live site); a run that sees them again fills it.
- Archived daily files and `archived/jobs_master_baseline.json` keep the values of their day, so
  `consolidate_jobs.py --rebuild` would bring back old languages, dates and Careerjet ids.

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

**After every task: run through `docs/update-checklist.md` before reporting done.** A pre-commit
hook (`scripts/check_docs.py`) catches stale counts and dangling cross-references on every
commit — but it can't judge whether prose is still accurate, so the manual checklist still matters.

0. **My code is not perfect — suspect it first.** When something is not returning correctly (0 results, truncated, wrong, blocked), check my own code before blaming the source or the API: print the exact request sent, read the full response, compare with the official docs and with a real example, and test the edge cases (the last page, empty values, other locales). Only when my side is ruled out, with evidence, say it is the other side. Check every new result for wrong values (dates, descriptions, counts) even when the run reports "OK".
1. **Always update this CLAUDE.md** when architecture, commands, or decisions change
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
| `docs/` | Career plan, source-research catalogue and prober files, BCN company seed, dead sources |
| `scripts/` | Every standalone script: what it reads, writes and prints |
| `src/discovery/` | Plugin pattern, fetcher interface, cache, normalization, dedup_hash, per-source status |
| `src/discovery/sources/active/` | The 2 active-track sources (licorne_society, frenchtech120) |
| `src/source_finder/` | Source discovery agent — **deferred**, spec only, not built |

---

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| Storage | Flat JSON files (raw collection, both tracks) + SQLite (passive-track pipeline state, `data/scout.db`, not committed) |
| HTML parsing | BeautifulSoup + lxml |
| RSS | feedparser |
| Browser (optional) | Playwright, `pip install scout[browser]` — 9 sources: apec_fr, collective_work, dynamite_jobs, germantechjobs_de, lennys_jobs, licorne_society, pagepersonnel_fr, swissdevjobs_ch, wellfound |
| Job scraping | python-jobspy — indeed_es, indeed_fr; glassdoor uses plain requests+BS4 |
| Scheduling | Manual, once a day |
| Version control | Git — work on `main`; `daily.py` commits on the current branch and never pushes |

---

## Folder structure

```
scout/
├── CLAUDE.md                     # This file — project-level rules
├── README.md                     # Copy-paste setup and command reference
├── .gitignore
├── .pre-commit-config.yaml       # block config.yaml, check_docs.py --strict, db-dump
├── requirements.txt              # pinned; requirements-dev.txt adds pytest
├── setup.py                      # package setup (no entry points)
│
├── config/
│   ├── CLAUDE.md
│   ├── config.yaml               # Real config — NOT in git
│   ├── config.example.yaml       # Template — in git
│   └── cv_versions/              # CV PDF files — in git (private repo)
│
├── data/
│   ├── raw_jobs/<profile>/       # daily JSON + jobs_master.json — IN git (rule 8; `*_test` folders ignored)
│   │   └── archived/             # merged daily files, one folder per date, + jobs_master_baseline.json — IN git
│   ├── raw_companies/<profile>/  # companies_master.json — IN git (rule 8)
│   ├── scout.db                  # SQLite — NOT in git (rule 15)
│   ├── scout.db.sync             # this laptop's last-synced dump hash — NOT in git
│   ├── scout_dump.sql            # text dump of scout.db, for cross-laptop sync — IN git
│   └── analysis/                 # ad hoc outputs (xlsx overviews) — NOT in git
│
├── cache/                        # NOT in git
│   ├── passive/                  # TTL 24h, per source + profile + day; run_status_<date>_<profile>.json
│   └── active/                   # TTL 7 days
│
├── docs/                         # see docs/CLAUDE.md
│   ├── career-plan.md
│   ├── api-registrations.md
│   ├── dead-sources.md
│   ├── update-checklist.md
│   ├── session-prompts/          # open session prompts only
│   └── source-research/          # MASTER.md, sources.csv (prober input), feasibility.{md,csv}, bcn-500-companies.md
│
├── scripts/                      # see scripts/CLAUDE.md
│   ├── daily.py                  # the whole daily routine, then commit
│   ├── run_jobs.py               # passive run → data/raw_jobs/<profile>/jobs_YYYY-MM-DD.json
│   ├── consolidate_jobs.py       # daily files → jobs_master.json, then archive
│   ├── run_companies.py          # active run → data/raw_companies/<profile>/companies_master.json
│   ├── build_jobs_db.py          # jobs_master.json → data/scout.db (upsert, preserves stage)
│   ├── query_jobs.py             # browse/filter one profile's jobs
│   ├── set_job_stage.py          # move a job to a new stage + log to pipeline_history
│   ├── quota_status.py           # API call usage vs quota, Apify spend
│   ├── generate_viewer.py        # data/scout.db → viewer/scout_viewer_<profile>.html
│   ├── db_dump.py / db_restore.py  # cross-laptop sync of data/scout.db
│   ├── export_jobs_xlsx.py       # ad hoc: jobs_master.json → data/analysis/*.xlsx
│   ├── check_sources.py          # source feasibility prober
│   ├── check_docs.py             # doc consistency checker (pre-commit)
│   └── block_secrets.py          # pre-commit hook body
│
├── viewer/
│   ├── template.html             # source — data injected at __JOBS_DATA__
│   └── scout_viewer_<profile>.html  # generated — NOT in git
│
├── tests/                        # pytest
│
└── src/                          # every subpackage has an __init__.py
    ├── config.py                 # config loader + profile resolver
    ├── db.py                     # SQLite schema + helpers
    ├── paths.py                  # per-profile data paths
    ├── discovery/
    │   ├── CLAUDE.md
    │   ├── base.py               # BaseSource: fetch(), normalize(), compute_dedup_hash()
    │   ├── browser.py            # Playwright helper for JS-rendered sources
    │   ├── work_mode.py          # full remote vs hybrid from an ad's words; nearby places
    │   ├── dates.py              # publication dates: relative text, date formats, job-page JSON-LD
    │   ├── language.py           # posting language from the ad's words (en/es/fr/de/ca/pt)
    │   └── sources/
    │       ├── passive/          # one .py per source, auto-loaded
    │       └── active/           # one .py per source, auto-loaded (+ CLAUDE.md)
    └── source_finder/            # deferred — spec only (CLAUDE.md, discover.py placeholder)
```

---

## Cache principle

```
fetch → save raw file to cache/ immediately → parse → normalize → write to *_master.json
```

Cache-first on every run: if the write to the master JSON fails, re-process from the raw cache
file — zero extra API calls. A new API field is preserved in the raw cache file before any script
extracts it. Full cache rules → `src/discovery/CLAUDE.md`.

---

## Database

`data/scout.db` (SQLite, `src/db.py` has the schema). Tables are created with `CREATE TABLE IF NOT
EXISTS` on every connection. Covers the passive track only.

**Tables:**
- `jobs` — one row per job, keyed on `dedup_hash`. Loaded from a profile's `jobs_master.json` by
  `build_jobs_db.py --profile X` (a job without a `profile` field is loaded as X's), which never
  overwrites `stage`/`stage_updated_at`/`notes` on a job already in the database. `raw_data` is
  not stored here; it stays in `jobs_master.json`. `tags` (JSON list) holds the source's labels
  plus `hybrid` (partial home office) and `republished` (the publication date moved forward, or
  the site says the ad was put online again).
- `pipeline_history` — one row per stage change, written by `set_job_stage.py`.
- `api_quota_usage` — per-source call counters (`source`, `period_type`, `period_key` →
  `calls_used`, `quota_limit`). `run_jobs.py` records Adzuna's estimated call count against its
  daily (250), weekly (1,000, ISO week) and monthly (2,500) limits whenever a run hits the API — a
  same-day rerun served from cache isn't counted. The estimate is the worst case (keywords ×
  countries × page cap). Adzuna's 25/minute limit isn't tracked. Careerjet and InfoJobs aren't
  counted.
- `source_runs` — one row per (profile, source): the local day of that profile's last **complete**
  fetch of the source. `run_jobs.py` reads it before a source runs (`source.since_date`) and moves
  it to today only when the source sets `fetch_completed`. Only `infojobs_api` (Apify route) uses
  it: it keeps jobs published from that day on, so nothing published since the last run is missed.
- `spend_log` — one row per paid call (Apify): profile, date, jobs billed, dollars, `measured`
  (the account's usage counter before/after) or `estimate` (price list × jobs), plus the account's
  month total, limit and cycle end. `quota_status.py` prints it per profile with what is left.

**Stages:** Saved → Applied → Interview → Offer → Rejected (any transition allowed).

**Test database:** the environment variable `SCOUT_DB_PATH` points every script at another
database file (e.g. a copy for testing, rule 16). Its dump and sync record then sit next to that
file (`<name>_dump.sql`, `<name>.db.sync`), so nothing run against a copy can write the real
`data/scout_dump.sql`.

**Viewer:** `generate_viewer.py --profile X` reads that profile's rows of the `jobs` table and
embeds them as JSON in `viewer/scout_viewer_X.html` — open it in a browser, no server, nothing
leaves the machine, nothing of any other profile inside. Every job, newest first; every column
header sorts (empty values always last); a "Published" column shows the latest publication date,
with a "Republished" badge when the ad was published again; search by keyword, filter by
location/date-found/stage/profile/work mode. Read-only
— stage changes go through `set_job_stage.py`. `viewer/template.html` is the tracked source.
Page texts follow the profile's `viewer_language` (`en` default, `es`).

**Sync between the two laptops:** `data/scout.db` is never committed. `db_dump.py` exports it to
`data/scout_dump.sql` (text, git-tracked); `db_restore.py` rebuilds the local `.db` from that dump
(backing up any existing local `.db` to `data/scout.db.bak.<timestamp>` first). The dump runs
before every commit (rule 15). Both laptops can write.

Each laptop records in `data/scout.db.sync` (gitignored) the hash of the dump it last wrote or
restored. `db.sync_status()` compares the database, the dump on disk and that record:
`in_sync` / `local_changes` (safe to dump) / `remote_newer` (restore first — `daily.py` does it
automatically) / `conflict` or `unknown` (both changed — `db_dump.py` refuses; the user chooses
`db_restore.py` or `db_dump.py --force`). Hashes ignore CRLF/LF.

---

## Profile system

All personal data lives in `config.yaml` under `profiles:`. **Nothing personal is hardcoded in CLAUDE.md.**

Each profile is a self-contained search configuration for one person or one search strategy:
- `keywords`, `languages`, `locations` — what to search for and where (`locations` includes `"Remote"`).
  **Keyword order matters:** most keyword-based sources only use the first 3–5 (Indeed only the
  first); fewer than half of the sources search by keyword at all — the rest fetch everything and
  rely on the location/remote keep filter.
- `salary_min_employee`, `salary_min_independent`, `salary_currency` — salary floor
- `sources` (optional) — the only sources the profile runs; absent = every source.
- `nearby_locations` (optional) — towns around the profile's cities: on-site and hybrid jobs there
  are kept, hybrid jobs elsewhere dropped.
- `viewer_language` (optional, `en`/`es`) — language of the viewer's own texts.
- `companies: false` (optional) — no company list (active track) for this profile.

`--profile <name>` is **required** on every script that collects, merges, loads, exports or lists
jobs — a run never guesses whose search it is. `default_profile:` in `config.yaml` does not pick a
profile to run; it only names the profile that keeps the plain job key (see below).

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

A profile other than `default_profile` gets its own job key (`scope_hash` in `run_jobs.py`), so the
same posting found by two profiles is two database rows with separate pipeline stages. The default
profile keeps the plain key — changing `default_profile` changes which profile that is. The API
quota table is shared: quotas belong to the API keys, not to a profile. A profile whose name ends
in `_test` is a temporary test profile: its folders are git-ignored and `daily.py` never commits it.
To run two profiles in one day, run `daily.py --profile X` once per profile.
CVs are in `config/cv_versions/` — one file per version.

Full field reference → `config/CLAUDE.md`. Draft `SG` values (keywords, salary, industries) → `docs/career-plan.md`.

---

## Data sources

55 passive source plugins on disk (31 dead plugins deleted — see `docs/dead-sources.md`), all run
in every full run. Each has a reliability label (`SOURCE_TIER`): **core** stable APIs ·
**best_effort** scrapers/RSS · **experimental** fragile or anti-bot. The label doesn't change
whether a source runs.
Active-track sources (company discovery): `licorne_society.py`, `frenchtech120.py` (~290
companies) — see `src/discovery/sources/active/CLAUDE.md`.

Full source list, tiers, limits, credentials, and per-source rules → `src/discovery/CLAUDE.md`.
Candidate catalogue (~130 sources) + BCN company seed → `docs/CLAUDE.md`.

Automated source discovery (`src/source_finder/`) is deferred. Add a source by hand: one plugin
file per source in `src/discovery/sources/{passive,active}/`.

---

## Technical constraints

- **Timeouts:** 10s API / 15s scrapers — from config, never hardcoded
- **Time limit per source:** `network.max_seconds_per_source` (default 900) — `run_jobs.py` reports `TIMEOUT` and moves on
- **Concurrency:** `network.max_concurrent` is not read by any script
- **Retries:** APIs — 1 retry, exponential backoff, on timeout/5xx only. Scrapers — no retry; `network.scraper_delay_seconds` (default 2) between requests to the same domain
- **Pages:** paginating sources fetch until a page comes back empty, up to a safety ceiling of `network.max_pages_per_source` (default 20), which stops sites that ignore the page number from looping forever. Adzuna stays at 2 pages per keyword and country to fit its quota.
- **Detail pages:** `_fetch_description()` never loads the same URL twice in one run, reuses the description of a job already saved in `jobs_master.json` or today's file (`--refresh` turns that off), and only loads it for jobs that pass the keep filter (`BaseSource.run()` normalizes twice: once without detail pages to decide keep/drop, then again for kept jobs). Exception: a source whose publication date is only on the job page (`DATE_FROM_DETAIL`) loads it on every run, so a later date is seen. Every loaded page also gives its own date (JSON-LD `datePosted` / page data) and, for pages that build their text with JavaScript, its JSON-LD ad text
- **Keep filter:** at normalization, discard a job unless `remote` is true **or** its location matches a profile `locations` entry (e.g. "Barcelona") **or** names one of its `nearby_locations` (e.g. Sabadell, on-site or hybrid). Scanning many countries' boards is for their remote listings — on-site roles far from Barcelona are dropped here, not by disabling sources
- **Scraper failure:** soft — warn per source, continue the run
- **Cache write:** HTTP 2xx **and** a body that parses to ≥1 record — never cache errors, empty, or partial responses
- **Silent-breakage:** a source returning 0 records on an OK response is logged `SUSPECT` (≠ `OK: 0 new`); a persisted per-source consecutive-SUSPECT counter prints `⚠ <source> may be broken` after 3 runs
- **Dedup hash:** SHA256 of normalized title + a company key (domain, else normalized name, plus source id when available). Exact formula → `src/discovery/CLAUDE.md`
- **Dedup action on hit:** skip silently + increment counter; print total at end of run
- **Dates:** timestamps stored in UTC; every date-only comparison (TTLs, `date_found`) uses the **local calendar date**. `date_posted` = the **latest** publication date seen for the job ("15 hours ago" is counted back from the time the page was read)
- **raw_data:** on every externally-sourced record — complete payload, never trimmed

---

## Testing strategy

**`tests/`** — `pytest` over `BaseSource._norm`, `_detect_language` (real ads in en/es/ca/pt/de),
`_matches_profile` (incl. nearby places), `_parse_salary_range`, `compute_dedup_hash`,
`config.get_profile`, the database sync check, the merge/archive/rebuild behaviour of
`consolidate_jobs.py` (on temp folders; latest date + `republished` tag), relative dates and
job-page JSON-LD (`test_dates.py`), work mode, the job-page loader, remoteok text repair, the
careerjet stable id, the per-profile folders, the database loader and the `daily.py` plan. Run: `pip install -r requirements-dev.txt`,
then `pytest tests/`.

| What | How |
|---|---|
| Pure functions | `pytest tests/` — fast, no network |
| New or changed source | Smallest test first: one keyword, 1–2 pages (direct plugin call). Then `python scripts/run_jobs.py --profile <name> --source <name>` |
| Full run | `python scripts/run_jobs.py --profile <name>`, then `python scripts/consolidate_jobs.py --profile <name>` |
| Scrapers | Spot-check 5–10 results from a single-source run |

**Rule:** Never run a new source in a full run without isolating it with `--source` first. Wrong output → stop, discuss, do not auto-fix.

---

## Setup

`pip install -r requirements.txt` (pinned versions). Optional: `requirements-dev.txt` (pytest),
`pip install scout[browser]` + `playwright install chromium` for browser sources, and
`pip install pre-commit && pre-commit install` once per laptop to activate the hooks.
