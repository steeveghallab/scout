# Scout

Personal Python tool for market research: finding job postings (passive track) and companies to
target directly (active track). Storage is flat JSON files, checked into git so they sync between
the user's two laptops. There is no unified `scout` CLI today; each track is run as a standalone
script.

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
python scripts/daily.py
```

It runs every step below in order, then commits the collected data and the database dump
(`data/raw_jobs/`, `data/raw_companies/`, `data/scout_dump.sql`) — nothing else, and it never
pushes. If the other laptop pushed a newer database dump, it restores it first. It stops at the
first step that fails and tells you which.

```bash
python scripts/daily.py --dry-run     # show the steps without running anything
python scripts/daily.py --no-commit   # run everything except the commit
```

## Individual steps — passive track (job postings)

```bash
# Full run — every source — writes data/raw_jobs/jobs_YYYY-MM-DD.json
python scripts/run_jobs.py

# Merge all daily files into one deduped, sorted master file
python scripts/consolidate_jobs.py

# Test one source in isolation before trusting it in a full run
python scripts/run_jobs.py --source adzuna

# Ignore cache and re-fetch everything
python scripts/run_jobs.py --refresh

# Use a specific profile
python scripts/run_jobs.py --profile SG
```

Run `run_jobs.py` then `consolidate_jobs.py` — that pair is the whole passive-track pipeline.
The merge adds the daily files to `jobs_master.json`, then moves every daily file older than today
into `data/raw_jobs/archived/<date>/`. If the master is ever damaged,
`python scripts/consolidate_jobs.py --rebuild` recreates it from the archive.
`data/raw_jobs/jobs_master.json` is the result you actually read.

---

## Daily use — active track (companies)

```bash
# Full run — writes/updates data/raw_companies/companies_master.json
python scripts/run_companies.py

# Test one source in isolation
python scripts/run_companies.py --source frenchtech120

# Ignore cache and re-fetch
python scripts/run_companies.py --refresh
```

No daily-file + consolidate step here — active sources have a 7-day cache TTL and write straight
to the one master file.

---

## Viewing results

```bash
# One-off: jobs_master.json -> data/analysis/jobs_master_overview.xlsx (Jobs + Summary sheets)
python scripts/export_jobs_xlsx.py
```

`export_jobs_xlsx.py` needs `openpyxl`, which isn't in `requirements.txt` (install it ad hoc —
it's not part of the daily pipeline).

---

## Job pipeline tracking (database)

```bash
# Load jobs_master.json into data/scout.db and rescore every job (run after consolidate_jobs.py)
python scripts/build_jobs_db.py

# Browse
python scripts/query_jobs.py
python scripts/query_jobs.py --stage Applied
python scripts/query_jobs.py --search "product manager" --limit 20
python scripts/query_jobs.py --min-score 3        # only jobs with relevance score 3 or more

# Move a job to a new stage (id comes from query_jobs.py)
python scripts/set_job_stage.py 42 Applied

# Check API quota usage
python scripts/quota_status.py

# Generate a searchable/filterable HTML view (no server needed — just open the file)
python scripts/generate_viewer.py
```

`viewer/scout_viewer.html` opens directly in any browser. It lists jobs with relevance score 1 or
more, highest score first; "Minimum relevance" raises the bar or shows all jobs. Each job shows its
score and the keywords it matched. Also: keyword search (title/description/company), location
filter, date-found range, stage, profile, remote-only; click a column header to sort. Read-only — it doesn't
write back to the database, so still use `set_job_stage.py` to move a job. Re-run
`generate_viewer.py` any time you want it to reflect the latest data; the file itself isn't
committed to git (regenerable, ~10MB).

Every job gets a relevance score: +3 per profile keyword in the title, +1 per keyword only in the
description, 0 if the title has an exclude word. `query_jobs.py` lists the highest scores first.
Nothing is removed. Synonyms, French/Spanish terms and exclude words are in your profile's
`relevance:` block in `config/config.yaml` (see `config/CLAUDE.md`).

To try something on a copy of the database, point the scripts at it with `SCOUT_DB_PATH`
(Git Bash: `SCOUT_DB_PATH=/path/to/copy.db python scripts/query_jobs.py`).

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
| `--profile SG` | Use the `SG` profile (passive track only; the default profile) |
| `--source <name>` | Run one specific source only |
| `--refresh` | Ignore cache, re-fetch everything |

---

## Troubleshooting

**"Config not found" / `FileNotFoundError`**
Run `copy config\config.example.yaml config\config.yaml` and fill in your API keys.

**A source returns 0 results**
Run `python scripts/run_jobs.py --source <name>` to test that source alone. Check if the API key
is set in `config.yaml`. "0 results, no error" often means a wrong field name, not an empty
source — see `src/discovery/CLAUDE.md`.

**SSL errors on every source (`certificate verify failed: unable to get local issuer certificate`)**
This happens on corporate networks where a proxy intercepts TLS connections (e.g. ALPEGA).
Fix: `pip install python-certifi-win32` — it syncs the Windows trusted CA store into Python's
certifi bundle. Already in `requirements.txt`, so `pip install -r requirements.txt` covers it
on a fresh clone.

**Something looks wrong with results**
Stop, do not re-run. Check the output carefully and ask Claude before doing anything else.
