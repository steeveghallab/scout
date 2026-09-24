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
  `pip install pre-commit && pre-commit install` has been run once per clone/laptop. Both hooks
  use `language: system` and invoke a bare `python` — assumes `python` (not `python3`) resolves
  on PATH, true on both of the user's Windows laptops as of 2026-09-13.

## block_secrets.py — pre-commit hook body

**Purpose:** the actual check run by the `block-secrets` pre-commit hook when `config/config.yaml`
is staged (via `git add -f`, since `.gitignore` already blocks a plain `git add`).
Always exits 1 when invoked — the hook's `files` pattern in `.pre-commit-config.yaml` is what
decides whether it runs at all. Not meant to be run standalone.

## run_jobs.py — full passive run

**Purpose:** run every working passive plugin and dump results to
`data/raw_jobs/jobs_YYYY-MM-DD.json` (one file per day, overwritten on same-day reruns), ahead of
`consolidate_jobs.py`.

- Run: `python scripts/run_jobs.py [--profile SG] [--include-experimental] [--refresh] [--source <name>]`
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

**Purpose:** Scan `data/raw_jobs/jobs_YYYY-MM-DD.json` files, deduplicate on `source + external_id`
(earliest occurrence wins), and write `data/raw_jobs/jobs_master.json` sorted by `date_found` descending.

- No flags. Run: `python scripts/consolidate_jobs.py`
- Prints: files read, total records, duplicates removed, written count, top 5 sources by count
- Skips unparseable files with a warning; overwrites `jobs_master.json` silently
- Idempotent — same output on repeated runs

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

- No flags. Run: `python scripts/build_jobs_db.py` after `consolidate_jobs.py`
- Idempotent — safe to re-run any time

## query_jobs.py / set_job_stage.py / quota_status.py — DB browsing & pipeline updates

- `query_jobs.py [--stage X] [--profile X] [--search TEXT] [--limit N]` — list jobs
- `set_job_stage.py <id> <stage>` — move a job to Saved/Applied/Interview/Offer/Rejected, logs to
  `pipeline_history`
- `quota_status.py` — print recorded API call usage vs quota per source/period

## db_dump.py / db_restore.py — cross-laptop sync for data/scout.db

**Purpose:** `data/scout.db` is gitignored (binary, can't merge). `db_dump.py` exports it to
`data/scout_dump.sql` (text, git-tracked) via `sqlite3.iterdump()`. `db_restore.py` rebuilds the
local `.db` from that dump, backing up any existing local file to `data/scout.db.bak.<timestamp>`
first — it never silently overwrites.

- Run `db_dump.py` before switching laptops or ending a session, then commit + push the dump.
- Run `db_restore.py` after `git pull` on the other laptop, before making any changes there.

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
