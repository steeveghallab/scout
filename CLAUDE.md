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

## Standing rules for Claude

**After every task: run through `docs/update-checklist.md` before reporting done.**

1. **Always update this CLAUDE.md** when architecture, CLI commands, or decisions change
2. **Always update the relevant sub-CLAUDE.md** when implementation rules change in a module
3. **Always update memory files** in `~/.claude/projects/.../memory/` when new decisions are made
4. **Always update `config/config.example.yaml`** when new config keys are added
5. **Never build a feature without confirming the approach first** — propose → confirm → implement
6. **`scout search` runs both tracks** — passive and active in parallel, every time
7. **Keep tracks separated in DB** — passive uses `jobs`; active uses `active_targets`; both log to `pipeline_history`
8. **Store everything** — `raw_data JSON` on every externally-sourced table row; cache every response before processing
9. **Dates matter** — timestamps stored UTC; date-only comparisons use the local calendar date
10. **Never commit:** `config/config.yaml`, `data/scout.db`, `cache/`, `data/source_reports/`, `data/exports/`, `data/raw_jobs/`, `data/analysis/`
11. **Reply logging targets `outreach_log_id`** — not contact_id (`scout log-reply <outreach_log_id>`)
12. **Always test before a full run** — `--test` on every fetch/write command
13. **Fetch in parallel, write on one thread** — `max_concurrent` from config; SQLite WAL + single writer
14. **Cache first** — check cache before any fetch; re-process from cache before re-fetching
15. **No silent failures** — every error printed clearly; soft-fail per source; 0 rows on an OK response = `SUSPECT`
16. **Errors are discussed, not auto-fixed** — show and stop; wait for instruction
17. **Apollo is quota-sensitive** — 100/month; warn after each call; High-signal only
18. **Alembic only** — `0001_initial` from day one; never `create_all()`
19. **Outreach is throttled** — ≤ `email.send_max_per_run`; random gap between sends; never send from an unverified sender identity
20. **Experimental sources are opt-in** — `--include-experimental` only; never in the default run

---

## Sub-CLAUDE.md index

Detailed implementation rules live in module-level files. Load them when working in those folders.

| Folder | CLAUDE.md covers |
|---|---|
| `config/` | File safety rules, profile fields, API quota reference, how to add a key |
| `docs/` | Planning & research artefacts — career plan, profile source, source-research catalogue, BCN company seed |
| `scripts/` | Standalone repo utilities (not in the `scout` package) — e.g. the source feasibility prober |
| `src/db/` | Schema rules, Alembic migrations, raw_data column, session management |
| `src/discovery/` | Plugin pattern, fetcher interface, cache TTL, normalization, dedup_hash, per-source limits |
| `src/discovery/sources/active/` | Active source rules, company upsert, 7-day TTL |
| `src/contacts/` | Verification layers, quota rules, Apollo/QuickEnrich triggers, last_contact_lookup |
| `src/outreach/` | Jinja2 StrictUndefined, Gmail SMTP, LinkedIn flow, log-reply rules |
| `src/pipeline/` | Stage transitions, history logging, CHECK constraints |
| `src/intelligence/` | Hiring signal computation — per profile, at query time |
| `src/notifications/` | Post-run email alert rules |
| `src/reminders/` | Follow-up checker — both pipeline tracks |
| `src/export/` | CSV export rules, column exclusions |
| `src/source_finder/` | Source discovery agent — **DEFERRED, post-v1** (spec retained, not built) |
| `templates/` | Naming conventions, language folders, required variables per template |

---

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| CLI | Click — group named `main` |
| Database | SQLite + SQLAlchemy ORM — WAL mode, single writer thread |
| Migrations | Alembic only — `0001_initial` from day one, never `create_all()` |
| Config validation | Pydantic v2 — named errors at startup |
| HTML parsing | BeautifulSoup + lxml |
| RSS | feedparser (Working Nomads) |
| DNS | dnspython (verifier layer 1) |
| Browser (optional) | Playwright — experimental JS-rendered sources only, `pip install scout[browser]` |
| Templates | Jinja2 (StrictUndefined) |
| Email | Gmail SMTP — App Password required; sends throttled (see constraints) |
| Scheduling | Manual (1–2x/day) |
| Version control | Git — daily branch strategy (day/YYYY-MM-DD → main) |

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
│   ├── source_reports/           # Output of `scout sources discover` (deferred) — NOT in git
│   ├── exports/                  # CSV exports from `scout export` — NOT in git
│   ├── raw_jobs/                 # Daily + master JSON from scripts/run_jobs.py — NOT in git
│   └── analysis/                 # Ad hoc analysis outputs (e.g. xlsx overviews) — NOT in git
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
├── docs/                         # Planning & research artefacts — see docs/CLAUDE.md
│   ├── CLAUDE.md
│   ├── Profile.pdf
│   ├── career-plan.md
│   └── source-research/          # incl. sources.csv (prober input) + feasibility.{md,csv}
│
├── scripts/                      # Standalone repo utilities — see scripts/CLAUDE.md
│   ├── CLAUDE.md
│   ├── check_sources.py          # source feasibility prober
│   ├── run_jobs.py                # DB-free full run → data/raw_jobs/jobs_YYYY-MM-DD.json
│   ├── consolidate_jobs.py        # merges daily files → data/raw_jobs/jobs_master.json
│   └── export_jobs_xlsx.py        # ad hoc: jobs_master.json → data/analysis/*.xlsx
│
├── templates/
│   ├── CLAUDE.md
│   ├── en/
│   ├── fr/
│   └── es/
│
├── tests/                       # pytest — pure-function tests only (normalize, dedup_hash, signal…)
│
└── src/                         # every subpackage has an __init__.py (see Build notes)
    ├── cli.py                   # Click entry point (group `main`) — thin: wires command groups only
    ├── run.py                   # `scout search` orchestrator — parallel fetch → single writer → signal → alerts
    ├── config.py                # Config loader + profile resolver + startup validation
    ├── db/
    │   ├── CLAUDE.md
    │   ├── models.py
    │   └── session.py
    ├── discovery/
    │   ├── CLAUDE.md
    │   ├── base.py               # Abstract base: fetch(), normalize(), compute_dedup_hash()
    │   ├── deduplicator.py
    │   └── sources/
    │       ├── passive/          # Plugin folder — one .py per source, auto-loaded
    │       └── active/           # Plugin folder — one .py per source, auto-loaded
    │           └── CLAUDE.md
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
    ├── source_finder/            # DEFERRED (post-v1) — placeholder only, not wired to CLI
    │   ├── CLAUDE.md
    │   └── discover.py
    ├── notifications/
    │   ├── CLAUDE.md
    │   └── alerts.py
    ├── reminders/
    │   ├── CLAUDE.md
    │   └── checker.py
    └── export/
        ├── CLAUDE.md
        └── csv_export.py
```

### CLI & orchestration — direction set, wiring decided at coding time

- **`cli.py` stays thin.** It defines the `main` Click group and attaches one sub-group per
  module. Each module owns its own commands: `pipeline/` → `list`/`view`/`update`/`promote`,
  `pipeline/active.py` → `active *`, `contacts/` → `contact *`, `outreach/` → `outreach *`,
  `export/` → `export`, `reminders/` → `reminders`. Exact function/file split is a coding detail.
- **`run.py` is the one orchestrator** for `scout search`: load profile → fan out fetchers in
  parallel (`max_concurrent`) → funnel all writes through a single writer → `signal.py` →
  `notifications/alerts.py` → print summary. No other module runs a search loop.
- `scout init`, `scout status`, `scout cv list` live directly on the `main` group.

---

## CLI reference

```
# ── SETUP ───────────────────────────────────────────────────────────────────
scout init                                   # Create DB, validate config, test API keys
scout status                                 # Health check: DB, config, quotas, signal
scout cv list                                # List CV versions

# ── DISCOVERY ────────────────────────────────────────────────────────────────
scout search [--profile SG]                  # Run core + best_effort sources (passive + active)
scout search --test                          # Dry run — 3 results per source, no DB writes
scout search --historical                    # Filter-first flow — quota warning required
scout search --source adzuna                 # One source only (bypasses the tier filter)
scout search --include-experimental          # Also run experimental-tier sources
scout search --refresh                       # Bypass cache, force re-fetch

# ── SOURCE MANAGEMENT ────────────────────────────────────────────────────────
# scout sources discover ...   # DEFERRED (post-v1) — not wired to the CLI yet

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

## Database — 6 tables

Full schema rules and Alembic constraints → `src/db/CLAUDE.md`

| Table | Purpose | Key constraints |
|---|---|---|
| `companies` | Global company registry — shared across all profiles | `last_contact_lookup DATE` — skip re-lookup if < 30 days; `hiring_signal` NOT stored |
| `jobs` | Job postings from passive track | `dedup_hash UNIQUE NOT NULL`; `raw_data JSON` mandatory |
| `active_targets` | Companies in active outreach pipeline | Status: Target → … → Opportunity; `raw_data JSON` = job/company context snapshot at promotion |
| `pipeline_history` | Permanent audit log of all stage changes | CHECK: exactly one of `job_id` / `active_target_id` non-null; **no `raw_data`**; never deleted |
| `contacts` | People at companies — global, no profile_id | `outreach_status` (none/pending/sent/replied/unresponsive) — maintained by `outreach` + `log-reply`; `last_lookup DATE` per contact |
| `outreach_log` | Every outreach attempt — email or LinkedIn | One row per attempt; `contact_id` NOT NULL; `job_id` / `active_target_id` both optional; `raw_data JSON`; never deleted |

**Rule:** Every table **populated from an external source** carries a `raw_data JSON` column — `companies`, `jobs`, `contacts`, `outreach_log`. `active_targets.raw_data` snapshots the triggering job/company. `pipeline_history` has none (pure internal audit log). Where present, `raw_data` is never trimmed, never optional.

---

## Data flow — `scout search` (both tracks, every run)

```
1. Load profile config (active source set = all core + best_effort; + experimental with --include-experimental)

2. Fetch in parallel (network.max_concurrent), but ALL DB writes run on one
   writer thread — SQLite has no concurrent writers. See src/db/CLAUDE.md.

   2a. PASSIVE — for each enabled source in sources/passive/:
       - Check cache (TTL 24h) → fetch if stale (max_pages_per_source cap) → save raw file immediately
       - Normalize → compute dedup_hash → skip known jobs → hand records to the writer

   2b. ACTIVE — for each enabled source in sources/active/:
       - Check cache (TTL 7d) → fetch if stale → save raw file immediately
       - Hand company records to the writer (upsert)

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
2. Dry-count the quota'd APIs (Adzuna) — first-page call returns a total; no DB/cache writes.
   Scrapers and free APIs are not dry-counted — they just run.
3. Print the estimate: "Adzuna: ~180 results (~12 calls)".
4. "This run will use ~X of your 1,000 Adzuna calls this month. Proceed? [y/N]:"
5. On N → abort. On Y → fetch with date-range filter.
```

`--historical` runs **core + best_effort only** (never experimental, so never Jooble) and
implies `--refresh`.

---

## Cache principle

```
fetch → save raw file to cache/ immediately → parse → normalize → DB
```

Cache-first on every run. If DB write fails, re-process from the raw file — zero extra API calls.
If a new API field appears that isn't in the schema, it's preserved in the raw file until Alembic adds the column.

Full cache rules → `src/discovery/CLAUDE.md`

---

## Profile system

All personal data lives in `config.yaml` under `profiles:`. **Nothing personal is hardcoded in CLAUDE.md.**

Each profile is a fully self-contained search configuration for one person or one search strategy:
- `sender_name`, `sender_email`, `profile_summary` — who is sending outreach, one-line pitch for templates
- `keywords`, `languages`, `locations` — what to search for and where (`locations` includes `"Remote"`)
- `salary_min_employee`, `salary_min_independent`, `salary_currency` — salary floor
- `followup_reminder_days`, `outreach_targets` — follow-up cadence and decision-maker targeting

Use `--profile <name>` on any command. Default profile set in `config.yaml` under `default_profile:`.
CVs stored in `config/cv_versions/` — one file per version, referenced per application in `jobs`.

Full field reference → `config/CLAUDE.md`. Draft `SG` values (keywords, salary, industries, outreach titles) → `docs/CLAUDE.md`

---

## Data sources

86 passive source plugins total (E1–E4) — organised in three tiers
(**core** runs by default · **best_effort** runs by default, allowed to fail often ·
**experimental** off by default, fragile / anti-bot / some ToS-restricted).
3 active sources (company discovery).

Full source list, tiers, limits, credentials, and per-source rules → `src/discovery/CLAUDE.md`.
Candidate catalogue (~130 sources) + BCN company seed → `docs/CLAUDE.md`.

**Finding new sources** (`scout sources discover`) is **deferred to post-v1** — see `src/source_finder/CLAUDE.md`.
Until then, add a source by hand: one plugin file per source in `src/discovery/sources/{passive,active}/`.

---

## Contact lookup & verification

| Signal | Trigger | Tool |
|---|---|---|
| **High** | Auto at search time — `companies.last_contact_lookup` > 30d or null | Apollo |
| **Medium** | On-demand: `scout contact lookup <company_id>` | QuickEnrich |
| **Low / Unknown** | Manual only | `scout contact add` |

Quotas for every tool → `config/CLAUDE.md` (the single reference; all figures provisional pending source research).

Verification: 7 layers — DNS/MX → *(SMTP probe, opt-in)* → Apollo → Hunter → ZeroBounce → country-specific → *(pattern + SMTP, opt-in)*.
Layers 2 and 7 do live SMTP probing and are **off by default** (`verification.smtp_probe: false`) — they hurt sender reputation and are unreliable against Google/Microsoft.

Full verification chain, quota rules, country tools → `src/contacts/CLAUDE.md`

---

## Hiring signal

Per profile, computed at query time via JOIN — never stored on `companies`.
Roughly: **High** = job in 30d · **Medium** = job in 90d or ≥2 in 12mo · **Low** = only jobs older than 90d · **Unknown** = none.

Authoritative thresholds and edge cases → `src/intelligence/CLAUDE.md`

---

## Technical constraints

- **Timeouts:** 10s API / 15s scrapers — from config, never hardcoded
- **Concurrency:** fetch in parallel (`network.max_concurrent`, default 5); **all DB writes serialized on one writer thread**; SQLite in WAL mode with `busy_timeout=5000`
- **Retries:** APIs — 1 retry, exponential backoff, on timeout/5xx only. Scrapers — no retry; `network.scraper_delay_seconds` (default 2) between requests to the same domain
- **Page cap:** normal runs fetch at most `network.max_pages_per_source` (default 5) per source; only `--historical` (with its confirm gate) exceeds it
- **Keep filter:** at normalization, discard a job unless `remote` is true **or** its location matches a profile `locations` entry (e.g. "Barcelona"). Scanning many countries' boards is for their remote listings — on-site roles far from Barcelona are dropped here, not by disabling sources
- **Scraper failure:** soft — warn per source, continue the run
- **Cache write:** HTTP 2xx **and** a body that parses to ≥1 record — never cache errors, empty, or partial responses
- **Silent-breakage:** a source returning 0 records on an OK response is logged `SUSPECT` (≠ `OK: 0 new`); a persisted per-source consecutive-SUSPECT counter prints `⚠ <source> may be broken` after 3 runs
- **Dedup hash:** SHA256 of normalized title + a company key (domain, else normalized name, plus source id when available). Exact formula → `src/discovery/CLAUDE.md`
- **Dedup action on hit:** skip silently + increment counter; print total at end of run
- **Dates:** timestamps stored in UTC; every date-only comparison (reminders, TTLs, `date_found`, export folders) uses the **local calendar date**
- **raw_data:** on every externally-sourced table row — complete payload, never trimmed (`pipeline_history` excluded)
- **Jinja2:** StrictUndefined — missing template variable raises error before sending
- **Email throttle:** ≤ `email.send_max_per_run` (default 20) real sends per invocation; random `email.send_gap_seconds` (default `[45, 90]`) between sends; on cap → stop, report unsent count
- **`--test` on outreach:** prints rendered output to stdout, no send, no log

---

## Testing strategy

Integration = run the CLI in `--test` mode, verify output manually.
The **only** automated tests are a small `pytest tests/` suite over pure functions.

| What | How |
|---|---|
| Pure functions — `normalize()`, `compute_dedup_hash()`, salary parsing, `posting_language` detection, signal thresholds | `pytest tests/` — fast, no network, no DB |
| New source | `scout search --source <name> --test` — 3 results, no DB writes |
| Full search | `scout search --test` before first real run |
| DB state | `scout status` after any run |
| Outreach | `scout outreach email <id> --test` — stdout only |
| Scrapers | Spot-check 5–10 results from `--test` output per source |

**Rule:** Never run a new source without `--test` first. Wrong output → stop, discuss, do not auto-fix.

---

## Build notes — scaffolding to complete before coding

These are spec decisions the current placeholder files do **not** yet reflect. Apply them
in the first coding session, before writing any module logic:

- **`setup.py`** — `find_packages(where="src")` misses top-level modules, so the entry point
  `scout=cli:main` will `ModuleNotFoundError`. Either add `py_modules=["cli", "config", "run"]`, or
  (preferred) restructure to a real package `src/scout/` with entry point `scout.cli:main`.
- **`__init__.py`** — add one to every `src/` subpackage or imports and `find_packages` break.
- **`requirements.txt`** — pin exact versions (single source of truth; `setup.py` reads from it).
  Add `beautifulsoup4`, `lxml`, `dnspython`, `feedparser`. Remove `anthropic` until
  `sources discover` is built. Add an optional extra `scout[browser]` → `playwright` for
  experimental JS-rendered sources.
- **`migrations/env.py`** — load `database.path` from `config.yaml`, set
  `sqlalchemy.url = sqlite:///<path>` at runtime, and `target_metadata = db.models.Base.metadata`.
  `alembic.ini` has no URL today, so `alembic upgrade` fails as-is.
- **`migrations/versions/0001_initial.py`** — ship the full 6-table schema. `scout init` runs
  `alembic upgrade head`. `Base.metadata.create_all()` is never used, not even on first init.
- **`.pre-commit-config.yaml`** — add a hook that blocks committing `config/config.yaml` and
  `*.db` (a single bad `git add .` leaks every key).

### Open questions — pending source research (external agent)

Not to be guessed. Resolve once the source-API research pass is done:

1. **Company domain resolution** — how a scraped company *name* (no domain) becomes a domain for
   Apollo lookup. Depends on what each source's payload actually contains.
2. **Quota-counter storage** — where per-source call counts persist between runs (Remotive/day,
   Jooble/lifetime, Apollo/month). Depends on how each limit is reported.
3. **Per-source verification** — confirm every source's live endpoint, auth, rate limit,
   free-tier status, pagination, and date-range support against current docs.
