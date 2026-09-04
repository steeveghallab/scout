# Job Search CLI

Personal command-line tool to find and track job opportunities across two tracks:
- **Passive** — automated job board scanning
- **Active** — direct outreach to companies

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
cd job-search

# 2. Install all required Python packages
pip install -r requirements.txt

# 3. Install the CLI tool itself
pip install -e .

# 4. Copy the config template
copy config\config.example.yaml config\config.yaml
```

Then open `config\config.yaml` in any text editor and fill in your API keys (Adzuna, Apollo, etc.).

```bash
# 5. Initialize the database and test all API keys
job init
```

If everything is green, you're ready to go.

---

## Daily use

```bash
# Check everything is healthy before running
job status

# Run a full search (job boards + company discovery)
job search

# Run a quick test first (3 results per source, nothing saved)
job search --test

# Check for overdue follow-ups
job reminders
```

---

## Discovery commands

```bash
# Full search — all sources, all tracks
job search

# Test run — 3 results per source, no database writes
job search --test

# Search one specific source only (good for testing a new source)
job search --source adzuna --test
job search --source france_travail --test
job search --source infojobs --test

# Force re-fetch even if cache is still fresh
job search --refresh

# Fetch historical data (up to 24 months back — will ask for confirmation)
job search --historical

# Search for a specific profile
job search --profile agile
```

---

## Viewing results

```bash
# List all jobs
job list

# List jobs with filters
job list --status saved
job list --profile agile --status applied

# See full details of one job (use the ID from job list)
job view 42

# Update a job's status or notes
job update 42

# List active pipeline (companies you're targeting)
job active list
job active list --status target
```

---

## Company commands

```bash
# List all companies
job companies list

# Top 10 companies by hiring signal
job companies top

# High-signal companies only
job companies list --signal high

# See all details for one company
job companies view 15
```

---

## Contact commands

```bash
# List all contacts
job contact list

# Contacts for a specific company
job contact list --company 15

# See full contact history
job contact view 8

# Look up contacts for a company on demand
job contact lookup 15

# Add a contact manually
job contact add

# Edit a contact
job contact update 8

# Full interaction history for a contact
job contact timeline 8
```

---

## Outreach commands

```bash
# Send an email to a contact (will show preview before sending)
job outreach email 8

# Test mode — shows the email without sending
job outreach email 8 --test

# LinkedIn message (drafts it and opens your browser)
job outreach linkedin 8

# Test mode — shows the draft without opening browser
job outreach linkedin 8 --test

# Log a reply you received
job log-reply 24
```

---

## Active pipeline commands

```bash
# Move a company to the next stage
job active move 5 "Outreach sent"
job active move 5 "Reply received"
job active move 5 "Meeting"

# Add a company to the active pipeline manually
job active add 15

# Promote a job's company into the active pipeline
job promote 42
```

---

## Source management

```bash
# Find new contact/email lookup sources for a country
job sources discover --country fr
job sources discover --country es
job sources discover --country global
job sources discover --country us
```

---

## Export and utilities

```bash
# Export everything to CSV files
job export

# Export for a specific profile only
job export --profile agile

# List CV versions available
job cv list

# Check overdue follow-ups
job reminders
job reminders --profile agile
```

---

## Structure check (Claude agent)

When working inside Claude Code, type this slash command to audit the project:

```
/check-structure
```

This will:
- Compare the actual files on disk against the spec
- Flag missing or unexpected files
- Update CLAUDE.md files for any clear factual changes
- Propose improvements for your review

---

## Common flags (work on most commands)

| Flag | What it does |
|---|---|
| `--profile agile` | Filter to the agile job profile |
| `--test` | Dry run — shows output but saves nothing |
| `--source <name>` | Run one specific source only |
| `--refresh` | Ignore cache, re-fetch everything |
| `--status <value>` | Filter by pipeline status |
| `--signal high` | Filter companies by hiring signal |

---

## Pipeline status values

**Passive jobs:** `saved` → `applied` → `interview` → `offer` → `rejected`

**Active targets:** `target` → `outreach sent` → `reply received` → `meeting` → `opportunity`

---

## Troubleshooting

**"command not found: job"**
Run `pip install -e .` again from inside the `job-search/` folder.

**"config.yaml not found"**
Run `copy config\config.example.yaml config\config.yaml` and fill in your API keys.

**"database not initialized"**
Run `job init` first.

**A source returns 0 results**
Run `job search --source <name> --test` to test that source alone. Check if the API key is set in config.yaml.

**Something looks wrong with results**
Stop, do not re-run. Check the output carefully and ask Claude before doing anything else.
