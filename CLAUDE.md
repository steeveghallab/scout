# Job Search CLI — Claude Instructions

## Project overview

Personal Python CLI tool for Steeve Ghallab to find and track job opportunities.
Two tracks run simultaneously in every `job search` call:

| Track | What it does | DB entity | Pipeline |
|---|---|---|---|
| **Passive** | Finds job postings from job boards | `jobs` | Saved → Applied → Interview → Offer → Rejected |
| **Active** | Discovers companies to target directly | `active_targets` | Target → Outreach sent → Reply received → Meeting → Opportunity |

Both tracks log every stage change to `pipeline_history`. A company can be in both tracks simultaneously.

---

## Profile context

**Target roles:** Product Operations, Agile Coach, Scrum Master, RTE, Delivery Manager, Process Improvement
**Skills:** Jira, EazyBI, SAFe, Scrum, OKR, Kanban, GxP regulated environments
**Location:** Barcelona (on-site/hybrid) — OR remote from Spain, no country restriction on remote roles
**Languages:** English, French, Spanish (search all three)
**Salary:**
- Employee: min €45,000/year, no upper cap
- Contract: min €300/day, no upper cap
**CV:** stored in `config/cv_versions/` — track which version was sent per application
**Default profile:** `agile`

---

## Sub-CLAUDE.md index

Detailed implementation rules live in module-level files. Load them when working in those folders.

| Folder | CLAUDE.md covers |
|---|---|
| `src/db/` | Schema rules, Alembic migrations, raw_data column, session management |
| `src/discovery/` | Fetcher interface, cache TTL, normalization, dedup_hash, timeouts, soft-fail |
| `src/discovery/active/` | Active source rules, company upsert, 7d TTL |
| `src/contacts/` | Verification layers, quota rules, Apollo/QuickEnrich triggers, last_lookup |
| `src/outreach/` | Jinja2 StrictUndefined, Gmail SMTP, LinkedIn flow, log-reply rules |
| `src/pipeline/` | Stage transitions, history logging, CHECK constraints |
| `templates/` | Naming conventions, language folders, required variables per template |

---

## Folder structure

```
job-search/
├── CLAUDE.md                              # This file — project-level rules
├── .gitignore
├── requirements.txt
├── setup.py                               # CLI entry point registration
│
├── config/
│   ├── config.yaml                        # Real config — NOT in git
│   ├── config.example.yaml                # Template — in git
│   └── cv_versions/                       # CV PDF files — in git (private repo)
│
├── data/
│   ├── jobsearch.db                       # SQLite DB — NOT in git
│   └── source_reports/                    # Output of `job sources discover` — NOT in git
│
├── migrations/                            # Alembic migration scripts
│   ├── env.py
│   ├── alembic.ini
│   └── versions/
│
├── cache/                                 # NOT in git
│   ├── passive/                           # TTL 24h — one file per source per date
│   ├── active/                            # TTL 7 days — active source responses
│   └── contacts/                          # TTL 30 days — per company per date
│
├── templates/                             # Jinja2 outreach templates
│   ├── CLAUDE.md
│   ├── en/
│   ├── fr/
│   └── es/
│
└── src/
    ├── cli.py                             # Click entry point — registers all command groups
    ├── config.py                          # Config loader + profile resolver + startup validation
    │
    ├── db/                                # DATABASE LAYER
    │   ├── CLAUDE.md
    │   ├── __init__.py
    │   ├── models.py                      # SQLAlchemy models (6 tables)
    │   └── session.py                     # Session factory, init_db()
    │
    ├── discovery/                         # PASSIVE TRACK — job board fetchers
    │   ├── CLAUDE.md
    │   ├── __init__.py
    │   ├── base.py                        # Abstract base: fetch(), normalize(), compute_dedup_hash()
    │   ├── adzuna.py                      # Adzuna API (1,000 calls/month, 24 months history)
    │   ├── jooble.py                      # Jooble API (500 requests LIFETIME — use sparingly)
    │   ├── arbeitnow.py                   # Arbeitnow API (unlimited, EU remote + UK)
    │   ├── remotive.py                    # Remotive API (free, max 4 calls/day, attribution required)
    │   ├── tecnoempleo.py                 # Scraper — Spain IT in Spanish, 300+ Agile listings
    │   ├── manfred.py                     # Scraper — Spain tech market
    │   ├── wellfound.py                   # Scraper — Barcelona startups
    │   ├── startup_jobs.py                # Scraper — Barcelona startups, daily updates
    │   ├── wttj.py                        # Scraper — Spain + France (WTTJ)
    │   ├── landing_jobs.py                # Scraper — Spain + Portugal
    │   ├── freelancermap.py               # Scraper — EU IT freelance, Agile Coach contracts
    │   └── deduplicator.py                # Cross-source dedup via dedup_hash UNIQUE constraint
    │
    ├── discovery/active/                  # ACTIVE TRACK — company discovery sources
    │   ├── CLAUDE.md
    │   ├── __init__.py
    │   ├── remote_es.py                   # Parse remote-es/remotes GitHub list (400+ companies)
    │   ├── wellfound_active.py            # Wellfound Barcelona company list (company mode)
    │   └── curated_list.py                # Static curated Agile consulting firms
    │
    ├── intelligence/                      # SIGNAL SCORING
    │   ├── __init__.py
    │   └── signal.py                      # Compute hiring_signal per company per profile
    │
    ├── contacts/                          # CONTACT LOOKUP
    │   ├── CLAUDE.md
    │   ├── __init__.py
    │   ├── base.py                        # Abstract base all contact finders implement
    │   ├── apollo.py                      # Apollo.io — 100 email credits/month (High-signal auto)
    │   ├── snov.py                        # Snov.io — 50-credit one-time trial (verification only)
    │   ├── quickenrich.py                 # QuickEnrich — 300/month (on-demand Medium/Low)
    │   └── verifier.py                    # Multi-layer email verification (DNS → SMTP → APIs)
    │
    ├── pipeline/                          # PIPELINE MANAGEMENT
    │   ├── CLAUDE.md
    │   ├── __init__.py
    │   ├── passive.py                     # Passive pipeline CRUD + stage transitions
    │   ├── active.py                      # Active pipeline CRUD + stage transitions
    │   └── history.py                     # Write stage changes to pipeline_history
    │
    ├── outreach/                          # OUTREACH
    │   ├── CLAUDE.md
    │   ├── __init__.py
    │   ├── email.py                       # Gmail SMTP: compose, send, auto-log
    │   ├── linkedin.py                    # Draft + open browser + confirm + log
    │   └── renderer.py                    # Jinja2 StrictUndefined template renderer
    │
    ├── notifications/
    │   ├── __init__.py
    │   └── alerts.py                      # Email alert after search run
    │
    ├── reminders/
    │   ├── __init__.py
    │   └── checker.py                     # Overdue follow-ups across both tracks
    │
    └── export/
        ├── __init__.py
        └── csv_export.py                  # CSV export, filterable by profile
```

---

## Configuration — config/config.example.yaml

```yaml
# Job Search CLI — copy to config/config.yaml and fill in your values

profiles:
  agile:
    keywords:
      - "Agile Coach"
      - "Scrum Master"
      - "RTE"
      - "Release Train Engineer"
      - "Delivery Manager"
      - "Product Operations"
      - "Process Improvement"
    salary:
      employee:
        min: 45000        # EUR/year — no upper cap
        max: null
        currency: EUR
      contract:
        daily_rate_min: 300   # EUR/day
        daily_rate_max: null
        currency: EUR
    location: "Barcelona"
    languages: ["en", "fr", "es"]
    remote_ok: true       # no country restriction for remote roles

notification:
  email: "steeve.ghallab@gmail.com"

api_keys:
  adzuna:
    app_id: ""
    api_key: ""
  jooble:
    spain: ""             # 500-request LIFETIME — use sparingly
  apollo:
    api_key: ""
  snov:
    client_id: ""
    client_secret: ""     # one-time 50-credit trial — reserve for high-value contacts
  hunter:
    api_key: ""           # 50 verifications/month free
  zerobounce:
    api_key: ""           # 100 verifications/month free

smtp:
  host: "smtp.gmail.com"
  port: 587
  user: ""
  password: ""            # Gmail App Password — NOT your Gmail login password

network:
  timeout_api: 10         # seconds
  timeout_scraper: 15     # seconds

cache:
  ttl_passive_hours: 24
  ttl_active_days: 7
  ttl_contacts_days: 30

database:
  path: "data/jobsearch.db"
```

Always update `config.example.yaml` when new config keys are added.

---

## Database — 6 tables

### companies
```
id, name, domain, size, industry, remote_friendly,
source TEXT,              -- comma-separated if found via multiple sources
date_added, last_job_posted, jobs_seen_count,
signal_last_calculated, notes,
raw_data JSON             -- complete payload from first discovery source
```
- Global — no profile_id. Shared across all profiles.
- `hiring_signal` is NOT stored — computed at query time via JOIN through jobs filtered by profile.

### jobs
```
id, company_id (FK → companies), profile_id,
dedup_hash TEXT UNIQUE NOT NULL,
title, url, location, remote BOOLEAN,
salary_min, salary_max, salary_currency,
source, track, status, posting_language,
notes, date_posted, date_found, date_applied,
cv_version_used, follow_up_date,
raw_data JSON             -- complete original API/scraper payload, never trimmed
```
- `track`: `passive` or `active`
- `status` (passive only): Saved / Applied / Interview / Offer / Rejected
- `dedup_hash`: SHA256(normalize(title) + company_domain)
- `raw_data`: mandatory. Preserves all source fields even before schema catches up via migration.

### active_targets
```
id, company_id (FK → companies), profile_id,
status,    -- Target / Outreach sent / Reply received / Meeting / Opportunity
date_added, date_status_changed, notes
```
- Created by `job promote <job_id>` or `job active add <company_id>`
- Stage transitions logged in pipeline_history via active_target_id

### pipeline_history
```
id,
job_id (nullable FK → jobs ON DELETE CASCADE),
active_target_id (nullable FK → active_targets ON DELETE CASCADE),
from_status, to_status, changed_at, notes
```
- CHECK: exactly one of job_id or active_target_id must be non-null
- Never deleted — permanent audit log

### contacts
```
id, company_id (FK → companies), job_id (nullable FK → jobs ON DELETE SET NULL),
name, role, email, linkedin_url,
source,              -- apollo / snov / quickenrich / manual / hunter / zerobounce / pattern
email_verified BOOLEAN,
last_lookup DATE,
outreach_status, notes,
raw_data JSON        -- complete payload from lookup source
```
- Global — no profile_id. Contacts belong to company, not profile.
- `last_lookup` prevents redundant API calls (skip if < 30 days)

### outreach_log
```
id, contact_id (FK → contacts),
job_id (nullable FK → jobs),
active_target_id (nullable FK → active_targets),
channel (email / linkedin),
subject TEXT,
date_sent, date_replied, message_used, notes
```
- One row per outreach attempt. Multi-round = multiple rows.
- `job log-reply` targets outreach_log_id, not contact_id.

---

## Data flow — `job search` (both tracks, every run)

```
1. Load profile config

2. Run in parallel:
   2a. PASSIVE — for each of 11 job board sources:
       - Check cache (TTL 24h) → fetch if stale → save raw JSON/HTML immediately
       - Normalize: salary → min/max/currency, compute dedup_hash, posting_language
       - Dedup: check dedup_hash against DB UNIQUE constraint — skip known jobs
       - Write new jobs + upsert companies to DB

   2b. ACTIVE — for each of 3 company discovery sources:
       - Check cache (TTL 7d) → fetch if stale → save raw response immediately
       - Upsert companies to DB (no duplicates)

3. Run signal.py — recalculate hiring_signal for all companies touched

4. Contact lookup — for each High-signal company where last_lookup > 30 days:
   - Query Apollo → store contacts (raw_data saved, email_verified=False)
   - Run verifier.py — multi-layer email verification on new contacts

5. notifications/alerts.py — send email if new jobs or companies found

6. Print summary: X new jobs · Y companies added/updated · Z contacts found · N duplicates skipped
```

### `--historical` flag — filter-first flow

`job search --historical` can exhaust the Adzuna 1,000/month quota in one run. Required steps:

```
1. Prompt: "How many months back? [1–24]:"
2. Dry-count: query each source for estimated result count — no DB writes, no cache writes
3. Print: "Adzuna: ~180 results (~12 API calls) | Jooble: SKIPPED (lifetime quota)"
4. Print: "This run will use ~X of your 1,000 Adzuna calls this month. Proceed? [y/N]:"
5. On N → abort. On Y → fetch with date range filter.
```
- Jooble always excluded from `--historical`
- `--historical` implies `--refresh` (bypass cache)

---

## Cache principle

```
API/scraper → raw file saved immediately → parse → normalize → DB
```

Every response is written to `cache/` as-is before any processing. If DB write fails, re-process from the raw file — zero extra API calls. This also means: if a new API field appears that isn't in the schema yet, it's safe in the raw file. When Alembic adds the column, re-process from cache.

**Rule:** Only write to cache on HTTP 2xx with valid body. Never cache errors.

---

## Data sources

### Passive — job postings

| Source | Type | Credentials | Cache TTL | Limits / Notes |
|---|---|---|---|---|
| Adzuna | API | App ID + Key | 24h | 1,000 calls/month · 24 months history · primary source |
| Jooble | API | Key per country | 24h | **500 req LIFETIME per key** — Spain key only · use sparingly |
| Arbeitnow | API | None | 24h | EU + UK remote · unlimited |
| Remotive | API | None | 24h | Remote-only · max 4 calls/day · attribution required |
| Tecnoempleo | Scrape | None | 24h | Spain IT in Spanish · 300+ Agile listings |
| Manfred | Scrape | None | 24h | Spain tech market |
| Wellfound | Scrape | None | 24h | Barcelona startups |
| startup.jobs | Scrape | None | 24h | Barcelona startups · daily updates |
| WTTJ | Scrape | None | 24h | Spain + France in one scraper |
| Landing.jobs | Scrape | None | 24h | Spain + Portugal |
| Freelancermap | Scrape | None | 24h | EU IT freelance · Agile Coach contracts |

**Manual / niche (periodic check, no automation):**
AgileCareers · APEC (France senior) · Jobgether · ClearHub

### Active — company discovery

| Source | Type | Cache TTL | Notes |
|---|---|---|---|
| remote-es/remotes | Parse GitHub | 7 days | 400+ companies · Spanish contracts + full remote |
| Wellfound Barcelona | Scrape | 7 days | Company list mode (shared scraper) |
| Curated Agile firms | Static | N/A | Centric, PA Consulting, Miratech, TEKsystems, CGI + others |

---

## Contact lookup & email verification

### Lookup strategy

| Signal | Trigger | Tool |
|---|---|---|
| **High** | Auto at search time (last_lookup > 30d) | Apollo.io — 100 credits/month |
| **Medium** | On-demand: `job contact lookup <company_id>` | QuickEnrich — 300/month |
| **Low / Unknown** | Manual only | Lusha Chrome extension or `job contact add` |
| **Apollo exhausted** | Warn + skip auto-lookup | User triggers QuickEnrich manually |

### Email verification — layered, no country limit

| Layer | Tool | Coverage | Cost |
|---|---|---|---|
| 1 | DNS/MX check (Python `dns.resolver`) | Any domain, any country | Free, unlimited |
| 2 | SMTP probe (Python) | Any server that allows it (~70%) | Free, unlimited |
| 3 | Apollo built-in | Part of every Apollo lookup | Included |
| 4 | Hunter.io | Global · strong US/UK/EU | 50/month free |
| 5 | ZeroBounce | Global | 100/month free |
| 6 | Country-specific tools (see below) | Regional depth | Varies |
| 7 | Pattern generation + SMTP | Any country with no DB coverage | Free |

**Country-specific tools (starting list — run `job sources discover` to expand):**

| Region | Tools |
|---|---|
| Global | Apollo, Hunter, ZeroBounce, RocketReach, Clearbit, Cognism, ContactOut, Anymail Finder, LeadIQ, Kendo, Findymail, Lusha, Skrapp.io, GetProspect, Voila Norbert, Adapt.io |
| France | Dropcontact, Societeinfo, Corporama, Pappers.fr, Manageo, Kompass, Verif.com, Kaspr |
| Spain | SABI, Axesor, Empresia, einforma, Infobel España |
| EU broad | Kaspr, Cognism, Findymail, Kendo |

### Source discovery agent

The contact source list is never frozen. Run on demand:

```
job sources discover [--country fr|es|de|uk|us|global]
```

1. Claude web search for contact/email finder services matching the country
2. Evaluates each: free tier limits, paid plans, geographic coverage, GDPR compliance, API availability
3. Saves report to `data/source_reports/YYYY-MM-DD_<country>.json`
4. Prints summary table in terminal

Run quarterly or when entering a new market. You decide what to add.

---

## Hiring signal — per profile, computed at query time

Signal is NOT stored on companies. Computed via JOIN through jobs WHERE profile_id=X:

```
High:    ≥1 job posted in last 30 days
Medium:  ≥1 job posted in last 90 days  OR  ≥2 jobs in last 12 months
Low:     ≥1 job seen, all older than 90 days
Unknown: no jobs seen for this profile (active-only company)
```

Recalculated after every `job search` run. `companies.signal_last_calculated` updated each time.

---

## CLI reference

```
# ── SETUP ──────────────────────────────────────────────────────────────────
job init                               # Create DB, validate config, test all API keys
job status                             # Health check: DB, config, API quotas, signal freshness
job cv list                            # List CV versions in config/cv_versions/

# ── DISCOVERY (passive + active run together) ───────────────────────────────
job search [--profile agile]           # Run all sources (passive + active) + signal + contacts
job search --test                      # Dry run — 3 results per source, no DB writes
job search --historical                # Filter-first flow — see --historical section above
job search --source adzuna             # One source only
job search --refresh                   # Bypass cache, force re-fetch

# ── SOURCE MANAGEMENT ──────────────────────────────────────────────────────
job sources discover [--country fr|es|global]   # Agent: find + evaluate new contact sources

# ── PASSIVE PIPELINE ───────────────────────────────────────────────────────
job list [--profile agile] [--status saved]
job view <id>                          # Full detail + contacts + history
job update <id>                        # Change status, notes, CV version
job promote <id>                       # Create active_target for this job's company

# ── ACTIVE PIPELINE ────────────────────────────────────────────────────────
job active list [--profile agile] [--status target]
job active view <id>                   # Full detail + contacts + history
job active add <company_id>            # Manually add a company to active pipeline
job active move <id> <new_status>      # Advance stage → logs to pipeline_history

# ── COMPANY LIBRARY ────────────────────────────────────────────────────────
job companies list [--profile agile] [--signal high]
job companies top [--profile agile]    # Top 10 by signal
job companies view <id>                # All jobs + all contacts + signal history

# ── CONTACTS ──────────────────────────────────────────────────────────────
job contact list [--company <id>]
job contact view <id>                  # Detail + full outreach history
job contact add
job contact update <id>
job contact delete <id>
job contact lookup <company_id>        # On-demand via QuickEnrich (Medium/Low signal)
job contact timeline <id>              # Full interaction history

# ── OUTREACH ──────────────────────────────────────────────────────────────
job outreach email <contact_id>        # Compose + send + log  (--test: print only)
job outreach linkedin <contact_id>     # Draft + open browser + confirm + log  (--test: print only)
job log-reply <outreach_log_id>        # Log a received reply

# ── REMINDERS + EXPORT ────────────────────────────────────────────────────
job reminders [--profile agile]        # Overdue follow-ups across both tracks
job export [--profile agile]           # CSV export of all tables
```

---

## Multi-profile support

`--profile <name>` on every command. Profiles defined in `config.yaml` under `profiles:`.
- `profile_id` stored on `jobs` and `active_targets` only
- Companies and contacts are global (no profile_id)
- Signal and company/contact filters resolve via JOIN through jobs WHERE profile_id=X
- Default profile: `agile`

---

## Tech stack

| Layer | Technology | Notes |
|---|---|---|
| Language | Python 3.11+ | |
| CLI | Click | |
| Database | SQLite + SQLAlchemy ORM | |
| Migrations | Alembic | Mandatory from day one — every schema change needs a migration |
| Config validation | Pydantic or custom | Named errors at startup for all missing keys |
| Templates | Jinja2 (StrictUndefined) | Missing variable = error before send |
| Email | Gmail SMTP | App Password required |
| Scheduling | Manual (1–2x/day) | Windows Task Scheduler deferred |
| Config | YAML (`config/config.yaml`) | |
| Version control | Git + GitHub (private repo) | |

---

## Technical constraints

- **Timeouts:** 10s API / 15s scrapers — from config, never hardcoded
- **Scraper failure:** soft — warn per source, continue the run
- **Cache write:** 2xx + valid body only — never cache errors or partial responses
- **Dedup hash:** `SHA256(normalize(title) + company_domain)` — normalize = lowercase, strip punctuation, strip city suffixes
- **Dedup action on hit:** skip silently + increment counter; print total at end of run
- **raw_data:** every table row stores the complete source payload — never trimmed
- **Jinja2:** StrictUndefined — missing template variable raises error before sending
- **`--test` on outreach:** prints rendered output to stdout, no send, no log

---

## Testing strategy

No pytest. Testing = run the CLI in test mode, verify output manually.

| What | How |
|---|---|
| New source or module | `job search --source <name> --test` — 3 results, no DB writes |
| Full search | `job search --test` before first real run |
| DB state | `job status` after any run |
| Outreach | `job outreach email <id> --test` — stdout only |
| Scrapers | Spot-check 5–10 results from `--test` output per source |

**Rule:** Never run a new source without `--test` first. Wrong output → stop, discuss, do not auto-fix.

---

## Standing rules for Claude

1. **Always update this CLAUDE.md** when architecture, CLI commands, or decisions change
2. **Always update sub-CLAUDE.md files** in the relevant module folder when implementation rules change
3. **Always update memory files** in `~/.claude/projects/.../memory/` when new decisions are made
4. **Always update `config/config.example.yaml`** when new config keys are added
5. **Never build a feature without confirming the approach first** — propose → confirm → implement
6. **`job search` runs both tracks** — passive (job boards) and active (company discovery) in parallel
7. **Keep tracks separated in DB** — passive uses `jobs`; active uses `active_targets`; both log to `pipeline_history`
8. **Store everything** — `raw_data JSON` on every table; cache every API/scraper response before processing
9. **Dates matter** — timestamps on every stage change, outreach action, contact lookup
10. **Never commit:** `config/config.yaml`, `data/jobsearch.db`, `cache/`, `data/source_reports/`
11. **Reply logging targets `outreach_log_id`** — not contact_id; a contact can have multiple open entries
12. **Always test before a full run** — `--test` on every fetch/write command
13. **Run sources in parallel** — no redundant calls, batch where possible
14. **Cache first** — check cache before any fetch; re-process from cache before re-fetching
15. **No silent failures** — every error printed clearly; soft-fail per source, not whole run
16. **Errors are discussed, not auto-fixed** — show and stop; wait for instruction
17. **Apollo is quota-sensitive** — 100/month; always warn after each call; High-signal only
18. **Alembic for all schema changes** — never `create_all()` after first init
