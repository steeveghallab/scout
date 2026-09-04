# Scout — Claude Instructions

## Project overview

Personal Python CLI tool for the user.
Two tracks run simultaneously in every `scout search` call:

| Track | What it does | DB entity | Pipeline |
|---|---|---|---|
| **Passive** | Finds job postings from job boards | `jobs` | Saved → Applied → Interview → Offer → Rejected |
| **Active** | Discovers companies to target directly | `active_targets` | Target → Outreach sent → Reply received → Meeting → Opportunity |

Both tracks log every stage change to `pipeline_history`. A company can be in both tracks simultaneously.

---

## Profile system

All personal data lives in `config.yaml` under `profiles:`. **Nothing personal is hardcoded in CLAUDE.md.**

Each profile is a fully self-contained search configuration for one person or one search strategy:
- `sender_name`, `sender_email`, `profile_summary` — who is sending outreach, one-line pitch for templates
- `keywords`, `languages`, `locations`, `target_regions` — what to search for and where
- `salary_min_employee`, `salary_min_independent`, `salary_currency` — salary floor
- `followup_reminder_days`, `outreach_targets` — follow-up cadence and decision-maker targeting

Use `--profile <name>` on any command. Default profile set in `config.yaml` under `default_profile:`.
CVs stored in `config/cv_versions/` — one file per version, referenced per application in `jobs`.

Full field reference → `config/CLAUDE.md`

---

## Sub-CLAUDE.md index

Detailed implementation rules live in module-level files. Load them when working in those folders.

| Folder | CLAUDE.md covers |
|---|---|
| `config/` | File safety rules, profile fields, API quota reference, how to add a key |
| `src/db/` | Schema rules, Alembic migrations, raw_data column, session management |
| `src/discovery/` | Plugin pattern, fetcher interface, cache TTL, normalization, dedup_hash, per-source limits |
| `src/discovery/active/` | Active source rules, company upsert, 7-day TTL |
| `src/contacts/` | Verification layers, quota rules, Apollo/QuickEnrich triggers, last_contact_lookup |
| `src/outreach/` | Jinja2 StrictUndefined, Gmail SMTP, LinkedIn flow, log-reply rules |
| `src/pipeline/` | Stage transitions, history logging, CHECK constraints |
| `src/intelligence/` | Hiring signal computation — per profile, at query time |
| `src/notifications/` | Post-run email alert rules |
| `src/reminders/` | Follow-up checker — both pipeline tracks |
| `src/export/` | CSV export rules, column exclusions |
| `src/sources/` | Source discovery agent — web search, report format, output path |
| `src/tracker/` | Placeholder — empty, no defined purpose yet |
| `templates/` | Naming conventions, language folders, required variables per template |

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
│   ├── scout.db                  # SQLite DB — NOT in git
│   └── source_reports/           # Output of `scout sources discover` — NOT in git
│
├── migrations/                   # Alembic migration scripts
│   ├── env.py
│   ├── alembic.ini
│   └── versions/
│
├── cache/                        # NOT in git
│   ├── passive/                  # TTL 24h
│   ├── active/                   # TTL 7 days
│   └── contacts/                 # TTL 30 days
│
├── templates/
│   ├── CLAUDE.md
│   ├── en/
│   ├── fr/
│   └── es/
│
└── src/
    ├── cli.py                    # Click entry point
    ├── config.py                 # Config loader + profile resolver + startup validation
    ├── db/
    │   ├── CLAUDE.md
    │   ├── models.py
    │   └── session.py
    ├── discovery/
    │   ├── CLAUDE.md
    │   ├── base.py               # Abstract base: fetch(), normalize(), compute_dedup_hash()
    │   ├── deduplicator.py
    │   └── sources/
    │       ├── passive/          # Plugin folder — each .py auto-loaded (23 sources)
    │       └── active/           # Plugin folder — each .py auto-loaded (3 sources)
    ├── discovery/active/
    │   └── CLAUDE.md
    ├── intelligence/
    │   ├── CLAUDE.md
    │   └── signal.py
    ├── contacts/
    │   ├── CLAUDE.md
    │   ├── base.py
    │   ├── apollo.py
    │   ├── quickenrich.py
    │   ├── hunter.py
    │   ├── zerobounce.py
    │   ├── snov.py               # Verification only — does not implement BaseContactFinder
    │   └── verifier.py
    ├── pipeline/
    │   ├── CLAUDE.md
    │   ├── passive.py
    │   ├── active.py
    │   └── history.py
    ├── outreach/
    │   ├── CLAUDE.md
    │   ├── renderer.py
    │   ├── email.py
    │   └── linkedin.py
    ├── sources/
    │   ├── CLAUDE.md
    │   └── discover.py
    ├── notifications/
    │   ├── CLAUDE.md
    │   └── alerts.py
    ├── reminders/
    │   ├── CLAUDE.md
    │   └── checker.py
    ├── export/
    │   ├── CLAUDE.md
    │   └── csv_export.py
    └── tracker/
        └── CLAUDE.md              # Placeholder — empty, no defined purpose yet
```

---

## Database — 6 tables

Full schema rules and Alembic constraints → `src/db/CLAUDE.md`

| Table | Purpose | Key constraints |
|---|---|---|
| `companies` | Global company registry — shared across all profiles | `last_contact_lookup DATE` — skip re-lookup if < 30 days; `hiring_signal` NOT stored |
| `jobs` | Job postings from passive track | `dedup_hash UNIQUE NOT NULL`; `raw_data JSON` mandatory |
| `active_targets` | Companies in active outreach pipeline | Status: Target → … → Opportunity; `raw_data JSON` |
| `pipeline_history` | Permanent audit log of all stage changes | CHECK: exactly one FK non-null; never deleted |
| `contacts` | People at companies — global, no profile_id | `outreach_status`: none/pending/sent/replied/unresponsive; `last_lookup DATE` per contact |
| `outreach_log` | Every outreach attempt — email or LinkedIn | One row per attempt; `raw_data JSON`; never deleted |

**Rule:** Every table has a `raw_data JSON` column. Never trimmed, never optional.

---

## Data flow — `scout search` (both tracks, every run)

```
1. Load profile config

2. Run in parallel:
   2a. PASSIVE — for each source in sources/passive/:
       - Check cache (TTL 24h) → fetch if stale → save raw file immediately
       - Normalize → compute dedup_hash → skip known jobs → write to DB

   2b. ACTIVE — for each source in sources/active/:
       - Check cache (TTL 7d) → fetch if stale → save raw file immediately
       - Upsert companies to DB

3. signal.py — recalculate hiring_signal for all companies touched this run

4. Contact lookup — for each High-signal company where last_contact_lookup > 30d or null:
   - Apollo → store contacts (raw_data, email_verified=False)
   - verifier.py — multi-layer verification on new contacts

5. notifications/alerts.py — send run-summary email if anything new found

6. Print: X new jobs · Y companies · Z contacts · N duplicates skipped
```

### `--historical` flag — filter-first flow

`scout search --historical` can exhaust Adzuna's 1,000/month quota in one run. Required steps:

```
1. Prompt: "How many months back? [1–24]:"
2. Dry-count each source — no DB writes, no cache writes
3. Print quota estimate per source
4. "This run will use ~X of your 1,000 Adzuna calls this month. Proceed? [y/N]:"
5. On N → abort. On Y → fetch with date range filter.
```

Jooble always excluded from `--historical`. `--historical` implies `--refresh`.

---

## Cache principle

```
fetch → save raw file to cache/ immediately → parse → normalize → DB
```

Cache-first on every run. If DB write fails, re-process from the raw file — zero extra API calls.
If a new API field appears that isn't in the schema, it's preserved in the raw file until Alembic adds the column.

Full cache rules → `src/discovery/CLAUDE.md`

---

## Data sources

23 passive sources across Spain, France, EU, US, Canada, Gulf.
3 active sources (company discovery).

Full source list, limits, credentials, and per-source rules → `src/discovery/CLAUDE.md`

**To find new sources for a country:**
```
scout sources discover [--country fr|es|us|ca|ae|global] [--type jobs|contacts|all]
```
Runs a Claude web search, evaluates tools, saves report to `data/source_reports/`. → `src/sources/CLAUDE.md`

---

## Contact lookup & verification

| Signal | Trigger | Tool |
|---|---|---|
| **High** | Auto at search time — `companies.last_contact_lookup` > 30d or null | Apollo — 100 credits/month |
| **Medium** | On-demand: `scout contact lookup <company_id>` | QuickEnrich — 300/month |
| **Low / Unknown** | Manual only | `scout contact add` |

Verification: 7 layers — DNS/MX → SMTP probe → Apollo → Hunter → ZeroBounce → country-specific → pattern generation.

Full verification chain, quota rules, country tools → `src/contacts/CLAUDE.md`

---

## Hiring signal

Computed at query time via JOIN — never stored on `companies`.

```
High:    ≥1 job posted in last 30 days
Medium:  ≥1 job posted in last 90 days  OR  ≥2 jobs in last 12 months
Low:     ≥1 job seen, all older than 90 days
Unknown: no jobs seen for this profile
```

→ `src/intelligence/CLAUDE.md`

---

## CLI reference

```
# ── SETUP ───────────────────────────────────────────────────────────────────
scout init                                   # Create DB, validate config, test API keys
scout status                                 # Health check: DB, config, quotas, signal
scout cv list                                # List CV versions

# ── DISCOVERY ────────────────────────────────────────────────────────────────
scout search [--profile SG]                  # Run all sources (passive + active)
scout search --test                          # Dry run — 3 results per source, no DB writes
scout search --historical                    # Filter-first flow — quota warning required
scout search --source adzuna                 # One source only
scout search --refresh                       # Bypass cache, force re-fetch

# ── SOURCE MANAGEMENT ────────────────────────────────────────────────────────
scout sources discover [--country fr|es|us|ca|ae|global] [--type jobs|contacts|all]

# ── PASSIVE PIPELINE ─────────────────────────────────────────────────────────
scout list [--profile SG] [--status saved]
scout view <id>
scout update <id>
scout promote <id>                           # Move job's company to active pipeline

# ── ACTIVE PIPELINE ──────────────────────────────────────────────────────────
scout active list [--profile SG] [--status target]
scout active view <id>
scout active add <company_id>
scout active move <id> <new_status>

# ── COMPANIES ────────────────────────────────────────────────────────────────
scout companies list [--profile SG] [--signal high]
scout companies top [--profile SG]
scout companies view <id>

# ── CONTACTS ─────────────────────────────────────────────────────────────────
scout contact list [--company <id>]
scout contact view <id>
scout contact add
scout contact update <id>
scout contact delete <id>
scout contact lookup <company_id>            # On-demand QuickEnrich (Medium/Low)
scout contact timeline <id>                  # Full interaction history

# ── OUTREACH ─────────────────────────────────────────────────────────────────
scout outreach email <contact_id>            # Compose + send + log  (--test: print only)
scout outreach linkedin <contact_id>         # Draft + open browser + log  (--test: print only)
scout log-reply <outreach_log_id>            # Log a received reply

# ── REMINDERS + EXPORT ───────────────────────────────────────────────────────
scout reminders [--profile SG]
scout export [--profile SG]
```

---

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| CLI | Click |
| Database | SQLite + SQLAlchemy ORM |
| Migrations | Alembic — mandatory from day one |
| Config validation | Pydantic or custom — named errors at startup |
| Templates | Jinja2 (StrictUndefined) |
| Email | Gmail SMTP — App Password required |
| Scheduling | Manual (1–2x/day) |
| Version control | Git — daily branch strategy (day/YYYY-MM-DD → main) |

---

## Technical constraints

- **Timeouts:** 10s API / 15s scrapers — from config, never hardcoded
- **Scraper failure:** soft — warn per source, continue the run
- **Cache write:** 2xx + valid body only — never cache errors or partial responses
- **Dedup hash:** `SHA256(normalize(title) + company_domain)` — lowercase, strip punctuation
- **Dedup action on hit:** skip silently + increment counter; print total at end of run
- **raw_data:** every table row stores the complete source payload — never trimmed
- **Jinja2:** StrictUndefined — missing template variable raises error before sending
- **`--test` on outreach:** prints rendered output to stdout, no send, no log
- **max_concurrent:** 5 parallel source fetchers — from config

---

## Testing strategy

No pytest. Testing = run the CLI in `--test` mode, verify output manually.

| What | How |
|---|---|
| New source | `scout search --source <name> --test` — 3 results, no DB writes |
| Full search | `scout search --test` before first real run |
| DB state | `scout status` after any run |
| Outreach | `scout outreach email <id> --test` — stdout only |
| Scrapers | Spot-check 5–10 results from `--test` output per source |

**Rule:** Never run a new source without `--test` first. Wrong output → stop, discuss, do not auto-fix.

---

## Standing rules for Claude

1. **Always update this CLAUDE.md** when architecture, CLI commands, or decisions change
2. **Always update the relevant sub-CLAUDE.md** when implementation rules change in a module
3. **Always update memory files** in `~/.claude/projects/.../memory/` when new decisions are made
4. **Always update `config/config.example.yaml`** when new config keys are added
5. **Never build a feature without confirming the approach first** — propose → confirm → implement
6. **`scout search` runs both tracks** — passive and active in parallel, every time
7. **Keep tracks separated in DB** — passive uses `jobs`; active uses `active_targets`; both log to `pipeline_history`
8. **Store everything** — `raw_data JSON` on every table; cache every response before processing
9. **Dates matter** — timestamps on every stage change, outreach action, contact lookup
10. **Never commit:** `config/config.yaml`, `data/scout.db`, `cache/`, `data/source_reports/`, `data/exports/`
11. **Reply logging targets `outreach_log_id`** — not contact_id (`scout log-reply <outreach_log_id>`)
12. **Always test before a full run** — `--test` on every fetch/write command
13. **Run sources in parallel** — max_concurrent from config; no redundant calls
14. **Cache first** — check cache before any fetch; re-process from cache before re-fetching
15. **No silent failures** — every error printed clearly; soft-fail per source, not whole run
16. **Errors are discussed, not auto-fixed** — show and stop; wait for instruction
17. **Apollo is quota-sensitive** — 100/month; warn after each call; High-signal only
18. **Alembic for all schema changes** — never `create_all()` after first init
