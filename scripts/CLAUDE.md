# scripts — Standalone repo utilities (NOT part of the `scout` package)

**`data/analysis/` is gitignored; `data/raw_jobs/` and `data/raw_companies/` are committed**
so collected data syncs between the user's two laptops via git. See root `CLAUDE.md` rule 8.

## check_docs.py — deterministic documentation consistency checker

**Purpose:** catch mechanically-checkable doc drift — stale plugin counts, dangling `§`-heading
references to `docs/dead-sources.md`, retired plugins whose file still exists, module folders
missing a `CLAUDE.md`, plugins missing `SOURCE_NAME`/`SOURCE_TIER`, and `docs/update-checklist.md`
referencing a file that doesn't exist. Pure stdlib, no network. It cannot judge whether prose is
accurate (`/check-structure` does that).

- Run: `python scripts/check_docs.py` (prints findings, exits 0) or `--strict` (exits 1 on any
  finding — what the pre-commit hook uses)
- Wired into `.pre-commit-config.yaml`; active once `pip install pre-commit && pre-commit install`
  has been run on the laptop. Hooks use `language: system` and a bare `python` on PATH.

## block_secrets.py — pre-commit hook body

**Purpose:** the actual check run by the `block-secrets` pre-commit hook when `config/config.yaml`
is staged (via `git add -f`, since `.gitignore` already blocks a plain `git add`).
Always exits 1 when invoked — the hook's `files` pattern in `.pre-commit-config.yaml` is what
decides whether it runs at all. Not meant to be run standalone.

## run_jobs.py — full passive run

**Purpose:** run every passive plugin of a profile and save results to
`data/raw_jobs/<profile>/jobs_YYYY-MM-DD.json` (one file per day), ahead of `consolidate_jobs.py`. A later run the same day merges into that file
(`merge_with_today()`): a source's earlier jobs are replaced only if it returned jobs this run, so a
`--source` test run or a source that fails never wipes jobs collected earlier today. The file is
written to a temp file and swapped in; an unreadable existing file stops the run instead of being
overwritten. Tests: `tests/test_run_jobs_merge.py`, `tests/test_run_parallel.py`.

- **One process per source, several at once:** each source runs in its own process (`run_jobs.py
  --worker <source> --result-file <tmp>`), which writes its jobs, `fetch_completed`,
  `spend_events` and any error to that result file and nothing else. At most
  `network.max_concurrent` (default 3) run at once, in plugin order as slots free up; at most one
  `NEEDS_BROWSER` source at a time; sources on the same site (`SAME_SITE` in the script:
  indeed_es/indeed_fr, jobs_ch/jobup_ch) never at the same time. `--sequential` (or
  `max_concurrent: 1`) runs one at a time. Each process loads the code when it starts: a commit
  during a run (the pre-commit hook sets unstaged changes aside for a moment) can make a source
  start on the committed version.
- **Saved after every source:** only the main process writes. As each source finishes, today's file
  is merged and rewritten (not at the end), so a crash or a stop part-way keeps everything fetched
  so far. An unreadable file stops the run before any fetching starts. On Windows the swap is
  retried for up to 5 s while a source process is reading the file.
- **Log:** `[n/N] START <name> (HH:MM:SS)` prints when a source starts. When it finishes, its block
  prints at once: `[n/N] <name> (started HH:MM:SS, Ns)`, every line the source printed, then `OK` /
  `SUSPECT` / `ERR` / `TIMEOUT` with its seconds and `saved: N jobs in today's file`. A process that
  stops without a result file is `ERR` (exit code in the message).
- **Time limit:** a source still running after `network.max_seconds_per_source` (default 900) is
  killed with every process it started (Chromium included; `taskkill /T /F` on Windows), reported
  `TIMEOUT`, and its jobs are not saved. Ctrl+C or an error in the main process kills every source
  still running.
- **Last-run day and spend:** before a source runs, `source.since_date` is set from `source_runs`
  (this profile, this source); after it runs, the day moves to today only if `source.fetch_completed`
  is true, and the source's `spend_events` go to `spend_log`. A database error prints a warning and
  never stops the run.
- **Profile:** `--profile` (every script that collects, merges, loads, exports or lists jobs requires it; `config.add_profile_argument`) picks the profile. Missing or unknown, the script stops and prints the profiles that exist plus an example command. A profile has its own `sources` list: if it has a `sources` list only those sources run (`--source`
  overrides), an unknown name stops the run. The source cache, the run record and the job keys are per
  profile (root `CLAUDE.md`, "Profile system"), so two profiles can run on the same day.
- **Per-source record:** `cache/passive/run_status_YYYY-MM-DD_<profile>.json` gets one entry per source that
  ran (status, jobs, seconds, finish time, note), including sources that returned 0 jobs.
- Run: `python scripts/run_jobs.py --profile SG [--refresh] [--source <name>] [--sequential]` (`--profile` is required)
- A full run runs every source. `NEEDS_BROWSER` sources run when Playwright can launch Chromium;
  otherwise the summary lists them as skipped (no browser)
- Respects the cache TTL and page cap (`network.max_pages_per_source`) described in `src/discovery/CLAUDE.md`

## run_companies.py — active-track company collection

**Purpose:** run every active-track source plugin (`src/discovery/sources/active/*.py`) and
upsert results into `data/raw_companies/<profile>/companies_master.json`, deduped by domain (when known)
else normalized company name. See `src/discovery/sources/active/CLAUDE.md`.

- Run: `python scripts/run_companies.py --profile SG [--source <name>] [--refresh]` (`--profile` is required)
- No daily-file + consolidate step like `run_jobs.py` — active sources are slow-changing
  directories (7-day cache TTL), so writing straight to one master file per run is enough
- Prints: sources run/failed, new companies, updated-existing count, total in master

## consolidate_jobs.py — daily-file merger

**Purpose:** add a profile's daily `data/raw_jobs/<profile>/jobs_YYYY-MM-DD.json` files to its existing
`jobs_master.json` (dedup on `source + external_id`, earliest sighting kept except `date_posted`:
the latest publication date seen for a job wins — a re-published ad moves forward and gets the tag
`republished` (filling a missing date does not tag it); the run prints how many dates moved; sorted by
`date_found` descending), then move every merged daily file older than today into
`data/raw_jobs/<profile>/archived/<YYYY-MM-DD>/`. Today's file stays until the first merge after today.
It never touches another profile's folder.

- Run: `python scripts/consolidate_jobs.py --profile SG` (`--profile` is required)
- `--rebuild` recreates `jobs_master.json` from `archived/jobs_master_baseline.json` + every
  archived and current daily file. It refuses to write if the result would have fewer jobs than
  the current master.
- `archived/jobs_master_baseline.json` is written once, on the first merge: the master's jobs that
  no daily file contains. Never delete it — `--rebuild` depends on it.
- The master is written to a temp file and swapped in, so a crash never leaves it half-written.
- The archive never overwrites: an identical file is dropped, a different one is stored as
  `jobs_<date>_2.json`.
- Unreadable daily files are skipped with a warning and left in place, not archived.
- Prints: baseline notice (first run only), files merged, jobs before/after, duplicates, archived
  files, top 5 sources.
- Tests: `tests/test_consolidate.py`

## export_jobs_xlsx.py — ad hoc jobs overview

**Purpose:** one-off manual-inspection export. Reads a profile's `data/raw_jobs/<profile>/jobs_master.json`,
writes `data/analysis/jobs_master_overview_<profile>.xlsx` with two sheets: `Jobs` (flattened records, autofilter)
and `Summary` (per-field completeness %, jobs by source, remote/on-site split, posting language,
salary currency counts).

- Run: `python scripts/export_jobs_xlsx.py --profile SG` (`--profile` is required)
- Depends on `openpyxl` (not in `requirements.txt` — install ad hoc, this script is not part of
  the `scout` package's runtime)
- Overwrites the xlsx silently; not meant to be scheduled, just re-run when you want a fresh look

## build_jobs_db.py — load a profile's jobs_master.json into data/scout.db

**Purpose:** upsert every job of the profile's master into the `jobs` table (schema in `src/db.py`). New jobs are
inserted with `stage='Saved'`; existing jobs (matched on `dedup_hash`) have their descriptive
fields refreshed but `stage`/`stage_updated_at`/`notes` are never touched. `raw_data` is not
copied into the DB — see `src/db.py`'s module docstring.

- Run: `python scripts/build_jobs_db.py --profile SG` after `consolidate_jobs.py` (`--profile` is required).
  A job without a `profile` field (collected before profiles existed) is loaded as that profile's.
- Idempotent — safe to re-run any time

## query_jobs.py / set_job_stage.py / quota_status.py — DB browsing & pipeline updates

- `query_jobs.py --profile X [--stage X] [--search TEXT] [--limit N]` — list one profile's jobs (`--profile` is required)
- `set_job_stage.py <id> <stage>` — move a job to Saved/Applied/Interview/Offer/Rejected, logs to
  `pipeline_history`
- `quota_status.py` — print money spent per profile on Apify this cycle (with what is left and the reset day),
  then recorded API call usage vs quota per source/period

## generate_viewer.py — self-contained HTML job viewer

**Purpose:** read one profile's jobs from `data/scout.db` (`WHERE profile = ?`) and embed them as JSON
directly inside `viewer/scout_viewer_<profile>.html` (from `viewer/template.html`), so the file opens in any
browser with no server and no network access — job data never leaves the machine. Nothing of another
profile is in the file. A profile with no jobs in the database writes no file and says to run
`build_jobs_db.py --profile X`. Search by keyword
(title/description/company), filter by location, date-found range, stage, profile, and work mode.
Columns: title, company, location, salary, stage, **published** (the job's latest `date_posted`, plus a
"Republished" badge when its tags hold `republished`) and found; every header sorts, empty values last.
Read-only: stage changes still go through `set_job_stage.py`.

- Page texts (labels, filters, stage names, counter) are in the profile's `viewer_language`
  (`en`, `es`; default `en`, an unknown value prints a WARN and uses `en`). The texts live in the
  `TEXTS` table of `template.html`; job content is not translated and stage values stay English.
  The profile must exist in `config.yaml`.

- Work mode is worked out in the page from the data (no database column): **Remote** = the
  source's remote flag; **Hybrid** / **On-site** = the word appears in the title, location or
  description (hybrid/hybride/híbrido; on-site/in-office/presencial/sur site/présentiel);
  **Work mode not stated** = none of the three. A job can carry several labels (e.g. remote and
  hybrid), and each filter matches every job that has that label.
- Descriptions are shown in full ("show description" under the title).

- Default view: every job, newest `date_found` first — nothing is hidden. Clicking a column
  header sorts by it; clicking again reverses.

- Run: `python scripts/generate_viewer.py --profile SG` any time you want it to reflect the latest data
  (`--profile` is required; `daily.py` runs it for its profile)
- `viewer/scout_viewer_<profile>.html` is gitignored (regenerable, ~10MB, would bloat every commit) —
  `viewer/template.html` is the tracked source; edit that, not the generated file
- Escapes a literal `</script` in any job text before embedding it, so one bad record can't
  break the whole page

## db_dump.py / db_restore.py — cross-laptop sync for data/scout.db

**Purpose:** `data/scout.db` is gitignored (binary, can't merge). `db_dump.py` exports it to
`data/scout_dump.sql` (text, git-tracked) via `sqlite3.iterdump()`. `db_restore.py` rebuilds the
local `.db` from that dump, backing up any existing local file to `data/scout.db.bak.<timestamp>`
first — it never silently overwrites.

- `db_dump.py` runs before every commit: the `db-dump` pre-commit hook calls `db_dump.py --hook`
  (no database on this laptop → passes; dump changed → the commit stops once, `git add
  data/scout_dump.sql` and commit again). `daily.py` runs it before its own commit.
- `db_dump.py` refuses (exit 1, nothing written) when `db.sync_status()` is `remote_newer`,
  `conflict` or `unknown`, and prints the two ways out. `--force` writes anyway — only when the
  user chooses to keep this laptop's version.
- `db_restore.py` after `git pull` on the other laptop, before making changes. It records the
  restored dump's hash in `data/scout.db.sync`.
- Tests: `tests/test_db_sync.py`

## daily.py — the whole daily routine in one command

**Purpose:** run every step in order and commit the results. Order: sync check (auto-restore when
the dump in git is newer and this laptop has no local changes; stop on `conflict`/`unknown`) →
`run_jobs.py` → `consolidate_jobs.py` → `build_jobs_db.py` → `run_companies.py` (skipped when the profile
has `companies: false`) → `generate_viewer.py` (only if the script exists) → `db_dump.py` → commit. Every
step that knows a profile gets `--profile`.

- Run: `python scripts/daily.py --profile SG [--no-commit] [--dry-run]` (`--profile` is required)
- Stops at the first step that exits non-zero, names it, and commits nothing.
- Commits only the changed files under this profile's `data/raw_jobs/<profile>/` and
  `data/raw_companies/<profile>/` and `data/scout_dump.sql` (listed with `--no-renames`, so both halves
  of an archive move land in the same commit), even if other changes are staged. Message:
  `Daily run <date> [<profile>]: <N> jobs in master`. A profile whose name ends in `_test` is never
  committed. Commits on the current branch. Never pushes.

---

Helper scripts run on their own (`python scripts/<name>.py`), depend only on `requests` +
`PyYAML` (+ stdlib unless noted per-script above), and are **never imported by `src/`**.

---

## check_sources.py — source feasibility prober

**Purpose:** for each candidate job source, do ONE lightweight request and classify how hard
it is to consume. **Feasibility only — it must never harvest job listings.**

### I/O
- **Input:** `docs/source-research/sources.csv` — one row per candidate source
  (`name,kind,region,url,ease_hint,tos_flag,status,notes`).
- **Outputs (written incrementally — one append per source, so a crash loses ≤ 1 row):**
  - `docs/source-research/feasibility.csv` — machine-readable result per source
  - `docs/source-research/_log_probe.md` — chronological: `timestamp · method · url · status · note`
  - `docs/source-research/feasibility.md` — the human summary table is regenerated from `feasibility.csv`
    (the prose sections above/below the table are kept by hand).

### Rules
- **One request per source.** `HEAD` first; if not allowed, `GET` with `Range: bytes=0-4095`.
  Timeout 15 s. Realistic `User-Agent`. 1–2 s delay between requests.
- Fetch and respect `robots.txt` for the host before probing; record its position.
- **Never** follow pagination. **Never** write returned job rows anywhere.
- Classify to the ease scale from: HTTP status · `Content-Type` · body sniff
  (JSON / XML / RSS / HTML) · anti-bot markers (`cf-ray`, `server: cloudflare`, 403 / 429 / 456,
  CAPTCHA / "Just a moment" HTML).
  - `E1` 200 + JSON, no auth · `E2` 401/403-with-"api key"/OAuth doc · `E3` 200 + `application/rss+xml`/`atom` ·
    `E4` 200 + server-rendered HTML, no anti-bot · `E5` 200 + JS-shell HTML (no data in body) ·
    `E6` 403/429/456 + anti-bot marker · `E7` docs say partner/paid · `X` DNS failure / 404 / "closed".
- **Distinguish "blocked from this machine's IP" from "blocked against any client"** — record the
  marker (Cloudflare challenge vs hard 456/paywall), never collapse the two.
- `tos_flag` stays a **manual** field — the script does not judge terms of service.
- **Resumable:** on start, read `feasibility.csv`; skip sources already recorded unless `--recheck`
  (all) or `--recheck <name>` (one).

### `--ats` mode
Given `company` + optional ATS guesses, probe the known endpoint patterns and report which token
resolves (200 + job array):
`greenhouse` `boards-api.greenhouse.io/v1/boards/{t}/jobs` · `lever` `api.lever.co/v0/postings/{t}?mode=json` ·
`ashby` `api.ashbyhq.com/posting-api/job-board/{t}` · `recruitee` `{t}.recruitee.com/api/offers/` ·
`personio` `{t}.jobs.personio.de/xml` · `workable` `apply.workable.com/api/v1/widget/accounts/{t}` ·
`smartrecruiters` `api.smartrecruiters.com/v1/companies/{t}/postings` · `teamtailor` `{t}.teamtailor.com/jobs.rss`.
Try the obvious slug + hyphen/no-hyphen/`hr` variants. Output → the company's row in `feasibility.csv`.

### Not this script's job
Discovering *new* sources via web search — that's the deferred `src/source_finder/` (post-v1).
This script only probes the *known* candidate list.
