# Scout — Claude Instructions

## Project overview

Personal Python CLI tool for the user.
Two tracks (passive jobs + active companies) run via dedicated scripts:

| Track | What it does | DB entity | Pipeline |
|---|---|---|---|
| **Passive** | Finds job postings from job boards | `jobs` | Saved → Applied → Interview → Offer → Rejected |
| **Active** | Discovers companies to target directly | `active_targets` | Target → Outreach sent → Reply received → Meeting → Opportunity |

Both tracks log every stage change to `pipeline_history`. A company can be in both tracks simultaneously.

---

## Current implementation status (2026-09-13)

**What actually works today (passive track):** `scripts/run_jobs.py` + `scripts/consolidate_jobs.py`
— a DB-free, JSON-only job-collection pipeline. It runs every working passive plugin, dedupes
within a run (`dedup_hash`) and across days (`source` + `external_id`), and writes
`data/raw_jobs/jobs_master.json`. This was the original priority: **collecting job offers into
JSON, nothing more.** See `scripts/CLAUDE.md`.

**What actually works today (active track):** `scripts/run_companies.py` — same DB-free JSON
pattern, applied to company discovery. Runs `licorne_society.py` and `frenchtech120.py`
(`src/discovery/sources/active/`), deduped by domain/name, writing
`data/raw_companies/companies_master.json`. Built 2026-09-13 — see
`src/discovery/sources/active/CLAUDE.md` and `docs/dead-sources.md`
§ "Resolved — passive dead ends that led to a built ACTIVE-track source". This is a
*different* pair of sources than the original 3-source DB-oriented active-track spec (still 0/3
built, archived at `docs/full-tool-spec.md`).

**`src/cli.py` and `src/run.py` were deleted 2026-09-15** — `scout search` no longer exists.
`scripts/run_jobs.py` is the **only** way to run the passive pipeline. It has cross-day dedup,
per-source pass/fail/suspect tracking, and writes `data/raw_jobs/jobs_YYYY-MM-DD.json`.
`src/config.py` is kept — it loads `config/config.yaml` and is used by `run_jobs.py`.

**What is spec only, not built:** the SQLite/Alembic database, the active track, contacts, and
outreach. No `data/scout.db`, no `models.py`, no `0001_initial` migration exist yet. Full spec for
all of this → `docs/full-tool-spec.md` — treat it as intent, not current behavior, unless you've
checked the actual files first.

**Outreach/email is on hold entirely** — not being built, not being run. If and when it resumes:
only send where it's legal to do so; prefer a contact already present in the job posting's own
description over running it through contact-enrichment tools; if no contact is present, the job's
URL alone is a sufficient record — don't force contact discovery just to have one.

---

## Standing rules for Claude

**After every task: run through `docs/update-checklist.md` before reporting done.** A pre-commit
hook (`scripts/check_docs.py`, see `docs/update-checklist.md`) automatically catches stale counts
and dangling cross-references on every commit — but it can't judge whether prose is still
accurate, so the manual checklist still matters.

1. **Always update this CLAUDE.md** when architecture, CLI commands, or decisions change
2. **Always update the relevant sub-CLAUDE.md** when implementation rules change in a module
3. **Always update memory files** in `~/.claude/projects/.../memory/` when new decisions are made
4. **Always update `config/config.example.yaml`** when new config keys are added
5. **Never build a feature without confirming the approach first** — propose → confirm → implement
6. **`scout search` runs both tracks** — passive and active in parallel, every time
7. **Keep tracks separated in DB** — passive uses `jobs`; active uses `active_targets`; both log to `pipeline_history`
8. **Store everything** — `raw_data JSON` on every externally-sourced table row; cache every response before processing
9. **Dates matter** — timestamps stored UTC; date-only comparisons use the local calendar date
10. **Never commit:** `config/config.yaml`, `data/scout.db`, `cache/`, `data/source_reports/`, `data/exports/`, `data/analysis/`. **Exception, temporary:** `data/raw_jobs/` and `data/raw_companies/` (including their `*_master.json` files) **are** committed for now, so collected data travels between the user's two laptops via git — revisit once a real sync/DB solution exists.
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
| `src/db/` | **Not built** — short stub, full spec in `docs/full-tool-spec.md` |
| `src/discovery/` | Plugin pattern, fetcher interface, cache TTL, normalization, dedup_hash, per-source limits — **built, active** |
| `src/discovery/sources/active/` | **2 real sources built** (licorne_society, frenchtech120) — different from the still-unbuilt 3-source DB spec archived in `docs/full-tool-spec.md` |
| `src/contacts/` | **Not built** — short stub w/ policy-conflict note, full spec in `docs/full-tool-spec.md` |
| `src/outreach/` | **Not built, on hold** — short stub w/ policy-conflict note, full spec in `docs/full-tool-spec.md` |
| `src/pipeline/` | **Not built** — short stub, full spec in `docs/full-tool-spec.md` |
| `src/intelligence/` | **Not built** — short stub, full spec in `docs/full-tool-spec.md` |
| `src/notifications/` | **Not built** — short stub, full spec in `docs/full-tool-spec.md` |
| `src/reminders/` | **Not built** — short stub, full spec in `docs/full-tool-spec.md` |
| `src/export/` | **Not built** — short stub, full spec in `docs/full-tool-spec.md` |
| `src/source_finder/` | Source discovery agent — **DEFERRED, post-v1** (spec retained, not built) |
| `templates/` | **Not built** — short stub, full spec in `docs/full-tool-spec.md` |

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
| Browser (optional) | Playwright — remaining JS-rendered experimental sources only (wellfound, collective_work, apec_fr, fourday_week, dynamite_jobs, pagepersonnel_fr), `pip install scout[browser]` |
| Job scraping | python-jobspy — indeed_es, indeed_fr (JobSpy); glassdoor uses plain requests+BS4 |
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
│   ├── raw_jobs/                 # Daily + master JSON from scripts/run_jobs.py — IN git (temporary exception, see rule 10)
│   ├── raw_companies/            # Master JSON from scripts/run_companies.py — IN git (temporary exception, see rule 10)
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
│   ├── career-plan.md
│   └── source-research/          # incl. sources.csv (prober input) + feasibility.{md,csv}
│
├── scripts/                      # Standalone repo utilities — see scripts/CLAUDE.md
│   ├── CLAUDE.md
│   ├── check_sources.py          # source feasibility prober
│   ├── run_jobs.py                # DB-free full run → data/raw_jobs/jobs_YYYY-MM-DD.json
│   ├── consolidate_jobs.py        # merges daily files → data/raw_jobs/jobs_master.json
│   ├── run_companies.py           # DB-free active-track run → data/raw_companies/companies_master.json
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
    │   ├── browser.py            # Playwright helper for JS-rendered sources (browser extra)
    │   ├── deduplicator.py       # not yet built — DB-dependent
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

## CLI reference, database schema, and data flow

Not built yet (see "Current implementation status" above). Full spec — the intended `scout`
command surface, the 6-table database schema, the `scout search` data-flow sequence, and the
`--historical` flow — archived at `docs/full-tool-spec.md` §§ "CLI reference" / "Database — 6
tables" / "Data flow — `scout search` (both tracks, every run)". Today, use `scripts/run_jobs.py` + `scripts/consolidate_jobs.py`
(see `scripts/CLAUDE.md`).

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

56 passive source plugins on disk (55 verified 2026-09-13, +1 linkedin.py added 2026-09-14; 30 confirmed-dead plugins were deleted —
see `docs/dead-sources.md`) — organised in three tiers
(**core** runs by default · **best_effort** runs by default, allowed to fail often ·
**experimental** off by default, fragile / anti-bot / some ToS-restricted).
Active-track sources (company discovery): 2 real ones built 2026-09-13 (`licorne_society.py`,
`frenchtech120.py`, ~289 companies collected) — see `src/discovery/sources/active/CLAUDE.md`.
The original 3-source DB-oriented spec is still 0/3 built, see `docs/full-tool-spec.md`
§ "src/discovery/sources/active — Active Track Company Discovery".

Full source list, tiers, limits, credentials, and per-source rules → `src/discovery/CLAUDE.md`.
Candidate catalogue (~130 sources) + BCN company seed → `docs/CLAUDE.md`.

**Finding new sources** (`scout sources discover`) is **deferred to post-v1** — see `src/source_finder/CLAUDE.md`.
Until then, add a source by hand: one plugin file per source in `src/discovery/sources/{passive,active}/`.

---

## Contact lookup & verification, hiring signal

Not built yet. ⚠️ The archived contact-lookup design (auto-Apollo at High signal, 7-layer
verification) **conflicts with the current instruction** above (legal-only, prefer a contact
already in the posting, no forced enrichment) — re-decide the approach before resuming, don't
silently follow the old spec. Full detail → `docs/full-tool-spec.md` §§ "Contact lookup &
verification" / "Hiring signal".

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

**`tests/` exists as of 2026-09-15** — a `pytest` suite over the pure functions currently built:
`BaseSource._norm`, `_detect_language`, `_matches_profile`, `_parse_salary_range`,
`compute_dedup_hash` (`src/discovery/base.py`), and `config.get_profile`. Run with
`pip install -r requirements-dev.txt` then `pytest tests/`. `src/intelligence/signal.py` and
`src/discovery/deduplicator.py` aren't built yet, so there's nothing there to test yet — add
their tests when those modules land.
Integration = run the CLI in `--test` mode, verify output manually.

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

## Build notes — scaffolding still outstanding

Verified against actual files 2026-09-13 — the `setup.py` entry point fix, `__init__.py` on the
folders that hold code, the `beautifulsoup4`/`lxml`/`dnspython`/`feedparser`/`browser`-extra
requirements, and `.pre-commit-config.yaml` (added 2026-09-13 — blocks committing
`config/config.yaml`/`*.db`, and runs `scripts/check_docs.py --strict` on every commit; run
`pip install pre-commit && pre-commit install` once per clone/laptop to activate it) are
**already done**, as are pinning `requirements.txt` to exact versions and standing up `tests/`
(both done 2026-09-15 — see "Testing strategy" above; `requirements-dev.txt` adds `pytest` on top
of `requirements.txt`). What's still genuinely missing:

- **`migrations/env.py`** — `target_metadata = None` today; needs to load `database.path` from
  `config.yaml`, set `sqlalchemy.url = sqlite:///<path>` at runtime, and point `target_metadata` at
  `db.models.Base.metadata` (which itself doesn't exist yet — see `docs/full-tool-spec.md` § "src/db — Database Layer").
- **`migrations/versions/0001_initial.py`** — doesn't exist; `migrations/versions/` is empty.

Per-source live-endpoint/auth/quota verification (Adzuna, France Travail, Reed, Findwork,
InfoJobs, USAJobs, Job Room Swiss) is tracked in `src/discovery/CLAUDE.md`'s "E2 sources...
UNVERIFIED" note — not duplicated here.

### Open questions — pending source research, not to be guessed

1. **Company domain resolution** — how a scraped company *name* (no domain) becomes a domain for
   Apollo lookup. Depends on what each source's payload actually contains. Relevant to
   `docs/full-tool-spec.md` §§ "src/contacts — Contact Lookup & Email Verification" and
   "src/discovery/sources/active — Active Track Company Discovery".
2. **Quota-counter storage** — where per-source call counts persist between runs (Remotive/day,
   Jooble/lifetime, Apollo/month). Depends on how each limit is reported. Relevant once any E2
   (API-key) source or contact-enrichment tool is actually exercised with a real key.
