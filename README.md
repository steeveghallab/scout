# Scout

Personal Python tool for a job search: finding job postings (passive track) and companies to
target directly (active track). Collected data is flat JSON files, checked into git so they sync
between the user's two laptops, plus a local SQLite database for pipeline stages. There is no
`scout` CLI; each step is a standalone script.

---

## Prerequisites

Before you start, make sure you have:
- **Python 3.11 or higher** — check with: `python --version`
- **pip** — comes with Python, check with: `pip --version`
- **Git** — check with: `git --version`

---

## First-time setup

Run these commands once, in order:

```bash
# 1. Go into the project folder
cd scout

# 2. Install all required Python packages
pip install -r requirements.txt

# 3. Copy the config template
copy config\config.example.yaml config\config.yaml
```

Then open `config\config.yaml` in any text editor and fill in your API keys and profile details.
The scripts below read `config.yaml` directly.

Optional (only if you plan to change code, not just run it):

```bash
pip install -r requirements-dev.txt   # adds pytest
pip install pre-commit && pre-commit install   # activates the doc-consistency + secrets hooks
```

---

## Daily use — one command

```bash
python scripts/daily.py --profile SG      # --profile is required: name the profile every time
```

It runs every step below in order, then commits the collected data and the database dump
(that profile's `data/raw_jobs/<profile>/` and `data/raw_companies/<profile>/` folders and
`data/scout_dump.sql`) — nothing else, and it never pushes. If the other laptop pushed a newer database dump, it restores it first. It stops at the
first step that fails and tells you which.

```bash
python scripts/daily.py --profile SG --dry-run     # show the steps without running anything
python scripts/daily.py --profile SG --no-commit   # run everything except the commit
```

## Individual steps — passive track (job postings)

```bash
# Full run — the profile's sources, 3 at a time — writes data/raw_jobs/<profile>/jobs_YYYY-MM-DD.json
python scripts/run_jobs.py --profile SG

# Same, one source at a time
python scripts/run_jobs.py --profile SG --sequential

# Merge the profile's daily files into its deduped, sorted master file
python scripts/consolidate_jobs.py --profile SG

# Test one source in isolation before trusting it in a full run
python scripts/run_jobs.py --profile SG --source adzuna

# Ignore cache and re-fetch everything
python scripts/run_jobs.py --profile SG --refresh

# Another person's profile — separate folder, cache and database rows
python scripts/run_jobs.py --profile colombiana
```

Run `run_jobs.py` then `consolidate_jobs.py` — that pair is the whole passive-track pipeline.
The merge adds the daily files to `jobs_master.json`, then moves every daily file older than today
into `data/raw_jobs/<profile>/archived/<date>/`. A job already in the master keeps its first record,
except its publication date: the latest one seen wins, and a job whose date moved forward gets the
tag `republished` (the ad was published again — the company is still looking). If the master is ever damaged,
`python scripts/consolidate_jobs.py --profile SG --rebuild` recreates it from the archive.
`data/raw_jobs/<profile>/jobs_master.json` is the result you actually read.
Each profile has its own folder, so profiles never mix.

---

## Daily use — active track (companies)

```bash
# Full run — writes/updates data/raw_companies/<profile>/companies_master.json
python scripts/run_companies.py --profile SG

# Test one source in isolation
python scripts/run_companies.py --profile SG --source frenchtech120

# Ignore cache and re-fetch
python scripts/run_companies.py --profile SG --refresh
```

No daily-file + consolidate step here — active sources have a 7-day cache TTL and write straight
to the one master file.

---

## Viewing results

```bash
# One-off: a profile's jobs_master.json -> data/analysis/jobs_master_overview_<profile>.xlsx (Jobs + Summary sheets)
python scripts/export_jobs_xlsx.py --profile SG
```

`export_jobs_xlsx.py` needs `openpyxl`, which isn't in `requirements.txt` (install it ad hoc —
it's not part of the daily pipeline).

---

## Job pipeline tracking (database)

```bash
# Load a profile's jobs_master.json into data/scout.db (run after consolidate_jobs.py)
python scripts/build_jobs_db.py --profile SG

# Browse one profile's jobs (--profile is required)
python scripts/query_jobs.py --profile SG
python scripts/query_jobs.py --profile SG --stage Applied
python scripts/query_jobs.py --profile SG --search "product manager" --limit 20

# Move a job to a new stage (id comes from query_jobs.py)
python scripts/set_job_stage.py 42 Applied

# Check API quota usage
python scripts/quota_status.py

# Generate one profile's searchable/filterable HTML view (no server needed — just open the file)
python scripts/generate_viewer.py --profile SG
```

`viewer/scout_viewer_<profile>.html` (one file per profile, only that profile's jobs) opens directly in any browser, newest jobs first. Keyword search
(title/description/company), location filter, date-found range, stage, profile, work mode (remote / hybrid / on-site / not stated);
click a column header to sort. The page's texts are in the profile's `viewer_language` (English by
default, `es` for Spanish). The "Published" column shows each job's latest publication date, with a
"Republished" badge when the ad was published again (the company is still looking); "Found" is the
day Scout first found it. Jobs without a value always sort last. Read-only — it doesn't write back to the database, so still use
`set_job_stage.py` to move a job. Re-run `generate_viewer.py --profile <name>` any time you want it to reflect
the latest data; the file itself isn't committed to git (regenerable, ~10MB).

To try something on a copy of the database, point the scripts at it with `SCOUT_DB_PATH`
(Git Bash: `SCOUT_DB_PATH=/path/to/copy.db python scripts/query_jobs.py --profile SG`).
`SCOUT_RAW_JOBS_DIR` and `SCOUT_RAW_COMPANIES_DIR` do the same for the data folders.

`data/scout.db` is never committed — it's a binary SQLite file and git can't merge it. Its text
dump, `data/scout_dump.sql`, is refreshed before every commit (a pre-commit hook does it; if the
dump changed, the commit stops once — run `git add data/scout_dump.sql` and commit again).

```bash
# On the other laptop, after git pull (daily.py does this for you when it's safe)
python scripts/db_restore.py
```

If the dump refuses because both laptops changed the database, it tells you the two choices:
`python scripts/db_restore.py` (take the other laptop's version; yours is kept as a `.bak` file) or
`python scripts/db_dump.py --force` (keep this laptop's version).

---

## Source management

> **Deferred (post-v1).** Automated source discovery (`src/source_finder/`) is designed but not
> built. Add new sources by hand for now — one plugin file per source in
> `src/discovery/sources/{passive,active}/`. See `src/discovery/CLAUDE.md`.

To probe candidate sources before building a plugin for them:

```bash
python scripts/check_sources.py
```

---

## Structure check (Claude agent)

When working inside Claude Code, type this slash command to audit the project:

```
/check-structure
```

This will:
- Compare the actual files on disk against the documentation
- Flag missing or unexpected files
- Update CLAUDE.md files for any clear factual changes
- Propose improvements for your review

---

## Common flags (passive + active scripts)

| Flag | What it does |
|---|---|
| `--profile <name>` | Required — the profile to run (a missing or unknown name lists the profiles that exist) |
| `--source <name>` | Run one specific source only |
| `--refresh` | Ignore cache, re-fetch everything |

---

## Troubleshooting

**"Config not found" / `FileNotFoundError`**
Run `copy config\config.example.yaml config\config.yaml` and fill in your API keys.

**A source returns 0 results**
Run `python scripts/run_jobs.py --profile <name> --source <name>` to test that source alone. Check if the API key
is set in `config.yaml`. "0 results, no error" often means a wrong field name, not an empty
source — see `src/discovery/CLAUDE.md`.

**SSL errors on every source (`certificate verify failed: unable to get local issuer certificate`)**
This happens on corporate networks where a proxy intercepts TLS connections (e.g. ALPEGA).
Fix: `pip install python-certifi-win32` — it syncs the Windows trusted CA store into Python's
certifi bundle. Already in `requirements.txt`, so `pip install -r requirements.txt` covers it
on a fresh clone.

**Something looks wrong with results**
Stop, do not re-run. Check the output carefully and ask Claude before doing anything else.
