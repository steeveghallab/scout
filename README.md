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

## Daily use — passive track (job postings)

```bash
# Full run — every core + best_effort source — writes data/raw_jobs/jobs_YYYY-MM-DD.json
python scripts/run_jobs.py

# Merge all daily files into one deduped, sorted master file
python scripts/consolidate_jobs.py

# Test one source in isolation before trusting it in a full run
python scripts/run_jobs.py --source adzuna

# Also run the fragile/anti-bot experimental-tier sources (off by default)
python scripts/run_jobs.py --include-experimental

# Ignore cache and re-fetch everything
python scripts/run_jobs.py --refresh

# Use a specific profile
python scripts/run_jobs.py --profile SG
```

Run `run_jobs.py` then `consolidate_jobs.py` — that pair is the whole passive-track pipeline.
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
# Load jobs_master.json into data/scout.db (run after consolidate_jobs.py)
python scripts/build_jobs_db.py

# Browse
python scripts/query_jobs.py
python scripts/query_jobs.py --stage Applied
python scripts/query_jobs.py --search "product manager" --limit 20

# Move a job to a new stage (id comes from query_jobs.py)
python scripts/set_job_stage.py 42 Applied

# Check API quota usage
python scripts/quota_status.py
```

`data/scout.db` is never committed — it's a binary SQLite file and git can't merge it. To move
state between your two laptops:

```bash
# Before switching laptops / ending a session
python scripts/db_dump.py
git add data/scout_dump.sql && git commit -m "sync db" && git push

# On the other laptop, after git pull
python scripts/db_restore.py
```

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
| `--include-experimental` | Also run experimental-tier sources (off by default, passive track only) |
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
