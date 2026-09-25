# scripts — Standalone repo utilities (NOT part of the `scout` package)

**`data/analysis/` is gitignored; `data/raw_jobs/` and `data/raw_companies/` are committed**
so collected data syncs between the user's two laptops via git. See root `CLAUDE.md` rule 8.

## check_docs.py — deterministic documentation consistency checker

**Purpose:** catch the mechanically-checkable class of doc drift automatically — stale plugin
counts, dangling `§`-heading cross-references to `docs/dead-sources.md`/
`docs/source-research/plugin-history-archive.md`, leftover live status-table rows for deleted
plugins, module folders missing a `CLAUDE.md`, plugins missing `SOURCE_NAME`/`SOURCE_TIER`, and
`docs/update-checklist.md` referencing a file that doesn't exist. Pure stdlib, no network, no LLM
— built 2026-09-13 after a manual reorg needed 6 rounds of agent audits to catch exactly this
class of bug. Does not replace a semantic review (`/check-structure`) — it can't judge whether
prose is still accurate, only whether counts and references resolve.

- Run: `python scripts/check_docs.py` (prints findings, always exits 0) or
  `python scripts/check_docs.py --strict` (exits 1 on any finding — what the pre-commit hook uses)
- Wired into `.pre-commit-config.yaml` — runs automatically on every commit once
  `pip install pre-commit && pre-commit install` has been run once per clone/laptop. All hooks
  use `language: system` and invoke a bare `python` — assumes `python` (not `python3`) resolves
  on PATH, true on both of the user's Windows laptops as of 2026-09-13.

## block_secrets.py — pre-commit hook body

**Purpose:** the actual check run by the `block-secrets` pre-commit hook when `config/config.yaml`
is staged (via `git add -f`, since `.gitignore` already blocks a plain `git add`).
Always exits 1 when invoked — the hook's `files` pattern in `.pre-commit-config.yaml` is what
decides whether it runs at all. Not meant to be run standalone.

## run_jobs.py — full passive run

**Purpose:** run every passive plugin and save results to `data/raw_jobs/jobs_YYYY-MM-DD.json`
(one file per day), ahead of `consolidate_jobs.py`. A later run the same day merges into that file
(`merge_with_today()`): a source's earlier jobs are replaced only if it returned jobs this run, so a
`--source` test run or a source that fails never wipes jobs collected earlier today. The file is
written to a temp file and swapped in; an unreadable existing file stops the run instead of being
overwritten. Tests: `tests/test_run_jobs_merge.py`.

- Run: `python scripts/run_jobs.py [--profile SG] [--refresh] [--source <name>]`
- A full run runs every source. `NEEDS_BROWSER` sources run when Playwright can launch Chromium;
  otherwise the summary lists them as skipped (no browser)
- Respects the cache TTL and per-source page cap described in `src/discovery/CLAUDE.md`

## run_companies.py — active-track company collection

**Purpose:** run every active-track source plugin (`src/discovery/sources/active/*.py`) and
upsert results into `data/raw_companies/companies_master.json`, deduped by domain (when known)
else normalized company name. See `src/discovery/sources/active/CLAUDE.md`
and `docs/dead-sources.md` § "Resolved" for how the two current sources (licorne_society,
frenchtech120) were found.

- Run: `python scripts/run_companies.py [--source <name>] [--refresh]`
- No daily-file + consolidate step like `run_jobs.py` — active sources are slow-changing
  directories (7-day cache TTL), so writing straight to one master file per run is enough
- Prints: sources run/failed, new companies, updated-existing count, total in master

## consolidate_jobs.py — daily-file merger

**Purpose:** add the daily `data/raw_jobs/jobs_YYYY-MM-DD.json` files to the existing
`data/raw_jobs/jobs_master.json` (dedup on `source + external_id`, earliest sighting kept, sorted by
`date_found` descending), then move every merged daily file older than today into
`data/raw_jobs/archived/<YYYY-MM-DD>/`. Today's file stays until the first merge after today.

- Run: `python scripts/consolidate_jobs.py`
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

**Purpose:** one-off manual-inspection export. Reads `data/raw_jobs/jobs_master.json`, writes
`data/analysis/jobs_master_overview.xlsx` with two sheets: `Jobs` (flattened records, autofilter)
and `Summary` (per-field completeness %, jobs by source, remote/on-site split, posting language,
salary currency counts).

- No flags. Run: `python scripts/export_jobs_xlsx.py`
- Depends on `openpyxl` (not in `requirements.txt` — install ad hoc, this script is not part of
  the `scout` package's runtime)
- Overwrites the xlsx silently; not meant to be scheduled, just re-run when you want a fresh look

## build_jobs_db.py — load jobs_master.json into data/scout.db

**Purpose:** upsert every job into the `jobs` table (schema in `src/db.py`). New jobs are
inserted with `stage='Saved'`; existing jobs (matched on `dedup_hash`) have their descriptive
fields refreshed but `stage`/`stage_updated_at`/`notes` are never touched. `raw_data` is not
copied into the DB — see `src/db.py`'s module docstring.

- Then rescores every job in the database (`src/relevance.py`): `relevance_score` and
  `matched_keywords`, from the job's profile in `config/config.yaml` (keywords + `relevance:`
  block). Jobs with no profile use `default_profile`; a profile missing from `config.yaml` prints a
  WARNING and uses `default_profile`. Needs `config/config.yaml`.
- No flags. Run: `python scripts/build_jobs_db.py` after `consolidate_jobs.py`
- Prints: jobs read/inserted/updated, jobs by stage, jobs scoring ≥1 and ≥3, jobs scored 0 by an
  exclude word
- Idempotent — safe to re-run any time

## query_jobs.py / set_job_stage.py / quota_status.py — DB browsing & pipeline updates

- `query_jobs.py [--stage X] [--profile X] [--search TEXT] [--min-score N] [--limit N]` — list
  jobs with their relevance score, highest score first, then newest `date_found`
- `set_job_stage.py <id> <stage>` — move a job to Saved/Applied/Interview/Offer/Rejected, logs to
  `pipeline_history`
- `quota_status.py` — print recorded API call usage vs quota per source/period

## generate_viewer.py — self-contained HTML job viewer

**Purpose:** read every job from `data/scout.db` and embed it as JSON directly inside
`viewer/scout_viewer.html` (from `viewer/template.html`), so the file opens in any browser with
no server and no network access — job data never leaves the machine. Search by keyword
(title/description/company), filter by location, date-found range, stage, profile, and
remote-only. Read-only: stage changes still go through `set_job_stage.py`.

- Default view: jobs with `relevance_score` ≥1, sorted by score (highest first), then newest
  `date_found`. "Minimum relevance" sets the threshold (1–6) or "All jobs" (score 0 included);
  the count line shows how many matching jobs sit below it. "Clear filters" resets it to 1.
- Each row shows a Score column and the `matched_keywords` as labels under the title. Clicking a
  column header sorts by it; clicking again reverses.
- Prints a WARNING when no job has a score yet (`build_jobs_db.py` not run on this database) —
  the default view is then empty.

- Run: `python scripts/generate_viewer.py` any time you want it to reflect the latest data
- `viewer/scout_viewer.html` is gitignored (regenerable, ~10MB, would bloat every commit) —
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
`run_jobs.py` → `consolidate_jobs.py` → `build_jobs_db.py` → `run_companies.py` →
`generate_viewer.py` (only if the script exists on this branch) → `db_dump.py` → commit.

- Run: `python scripts/daily.py [--profile SG] [--no-commit] [--dry-run]`
- Stops at the first step that exits non-zero, names it, and commits nothing.
- Commits only the changed files under `data/raw_jobs/`, `data/raw_companies/` and
  `data/scout_dump.sql` (listed with `--no-renames`, so both halves of an archive move land in the
  same commit), even if other changes are staged. Message: `Daily run <date>: <N> jobs in master`.
  Commits on the current branch. Never pushes.

---

Helper scripts run on their own (`python scripts/<name>.py`), depend only on `requests` +
`PyYAML` (+ stdlib unless noted per-script above), and are **never imported by `src/`**. If the
`scout` CLI later needs one, it can graduate into a subcommand.

---

## archive/ — session probe scripts

`scripts/archive/` holds one-off probe scripts used to check source reachability before building
plugins, and their captured output. Named `probe_e<N>[a-z].py` where N is the session number
(e.g. `probe_e12.py`, `probe_e12b.py`, `probe_browser.py`).

Moved from `scripts/` root to `scripts/archive/` after E14 structure check — still committed as
reference material and audit trail; do not delete.

---

## check_sources.py — source feasibility prober  *(built — verified against the actual file 2026-09-12, matches this spec)*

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
