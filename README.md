# Scout

Personal Python CLI tool for market research and pipeline tracking. Two tracks run on every `scout search` call.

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

# 3. Install the CLI tool itself
pip install -e .

# 4. Copy the config template
copy config\config.example.yaml config\config.yaml
```

Then open `config\config.yaml` in any text editor and fill in your API keys.

```bash
# 5. Initialize the database and test all API keys
scout init
```

If everything is green, you're ready to go.

---

## Daily use

```bash
# Check everything is healthy before running
scout status

# Run a full search
scout search

# Run a quick test first (3 results per source, nothing saved)
scout search --test

# Check for overdue follow-ups
scout reminders
```

---

## Discovery commands

```bash
# Full search — all sources, all tracks
scout search

# Test run — 3 results per source, no database writes
scout search --test

# Search one specific source only
scout search --source adzuna --test
scout search --source france_travail --test
scout search --source infojobs --test

# Force re-fetch even if cache is still fresh
scout search --refresh

# Fetch historical data (up to 24 months back — will ask for confirmation)
scout search --historical

# Search for a specific profile
scout search --profile SG
```

---

## Viewing results

```bash
# List all entries
scout list

# List with filters
scout list --status saved
scout list --profile SG --status applied

# See full details of one entry (use the ID from scout list)
scout view 42

# Update status or notes
scout update 42

# List active pipeline (companies you're targeting)
scout active list
scout active list --status target
```

---

## Company commands

```bash
# List all companies
scout companies list

# Top 10 companies by signal
scout companies top

# High-signal companies only
scout companies list --signal high

# See all details for one company
scout companies view 15
```

---

## Contact commands

```bash
# List all contacts
scout contact list

# Contacts for a specific company
scout contact list --company 15

# See full contact history
scout contact view 8

# Look up contacts for a company on demand
scout contact lookup 15

# Add a contact manually
scout contact add

# Edit a contact
scout contact update 8

# Full interaction history for a contact
scout contact timeline 8
```

---

## Outreach commands

```bash
# Send an email to a contact (will show preview before sending)
scout outreach email 8

# Test mode — shows the email without sending
scout outreach email 8 --test

# LinkedIn message (drafts it and opens your browser)
scout outreach linkedin 8

# Test mode — shows the draft without opening browser
scout outreach linkedin 8 --test

# Log a reply you received
scout log-reply 24
```

---

## Active pipeline commands

```bash
# Move a company to the next stage
scout active move 5 "Outreach sent"
scout active move 5 "Reply received"
scout active move 5 "Meeting"

# Add a company to the active pipeline manually
scout active add 15

# Promote a record's company into the active pipeline
scout promote 42
```

---

## Source management

> **Deferred (post-v1).** `scout sources discover` is designed but not built yet.
> Add new sources manually for now — see `src/discovery/CLAUDE.md`.

---

## Export and utilities

```bash
# Export everything to CSV files
scout export

# Export for a specific profile only
scout export --profile SG

# List CV versions available
scout cv list

# Check overdue follow-ups
scout reminders
scout reminders --profile SG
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
| `--profile SG` | Use the `SG` profile (the default profile) |
| `--test` | Dry run — shows output but saves nothing |
| `--source <name>` | Run one specific source only |
| `--include-experimental` | Also run experimental-tier sources (off by default) |
| `--refresh` | Ignore cache, re-fetch everything |
| `--status <value>` | Filter by pipeline status |
| `--signal high` | Filter companies by signal |

---

## Pipeline status values

**Passive:** `saved` → `applied` → `interview` → `offer` → `rejected`

**Active targets:** `target` → `outreach sent` → `reply received` → `meeting` → `opportunity`

---

## Troubleshooting

**"command not found: scout"**
Run `pip install -e .` again from inside the `scout/` folder.

**"config.yaml not found"**
Run `copy config\config.example.yaml config\config.yaml` and fill in your API keys.

**"database not initialized"**
Run `scout init` first.

**A source returns 0 results**
Run `scout search --source <name> --test` to test that source alone. Check if the API key is set in config.yaml.

**SSL errors on every source (`certificate verify failed: unable to get local issuer certificate`)**
This happens on corporate networks where a proxy intercepts TLS connections (e.g. ALPEGA).
Fix: `pip install python-certifi-win32` — it syncs the Windows trusted CA store into Python's
certifi bundle. Already in `requirements.txt`, so `pip install -r requirements.txt` covers it
on a fresh clone.

**Something looks wrong with results**
Stop, do not re-run. Check the output carefully and ask Claude before doing anything else.
