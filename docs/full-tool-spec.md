# Full tool spec (archive)

Full design for Scout's not-yet-built persistent CLI/DB/outreach layer. Preserved here so the module CLAUDE.md files can stay short and focused on what's actually built. See root CLAUDE.md's "Current implementation status" for what's real today.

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

Full schema rules and Alembic constraints → see § "src/db — Database Layer" below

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
   writer thread — SQLite has no concurrent writers. See § "Concurrency & writes" below.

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

## Contact lookup & verification

⚠️ POLICY CONFLICT: this design assumes automatic Apollo/QuickEnrich lookups. Current instruction (2026-09-12) is legal-only, prefer a contact already in the job posting's description, no forced enrichment. Re-decide the approach before resuming this work.

| Signal | Trigger | Tool |
|---|---|---|
| **High** | Auto at search time — `companies.last_contact_lookup` > 30d or null | Apollo |
| **Medium** | On-demand: `scout contact lookup <company_id>` | QuickEnrich |
| **Low / Unknown** | Manual only | `scout contact add` |

Quotas for every tool → `config/CLAUDE.md` (the single reference; all figures provisional pending source research).

Verification: 7 layers — DNS/MX → *(SMTP probe, opt-in)* → Apollo → Hunter → ZeroBounce → country-specific → *(pattern + SMTP, opt-in)*.
Layers 2 and 7 do live SMTP probing and are **off by default** (`verification.smtp_probe: false`) — they hurt sender reputation and are unreliable against Google/Microsoft.

Full verification chain, quota rules, country tools → see § "src/contacts — Contact Lookup &
Email Verification" below

---

## Hiring signal

Per profile, computed at query time via JOIN — never stored on `companies`.
Roughly: **High** = job in 30d · **Medium** = job in 90d or ≥2 in 12mo · **Low** = only jobs older than 90d · **Unknown** = none.

Authoritative thresholds and edge cases → see § "src/intelligence — Hiring Signal Scoring" below

---

## src/db — Database Layer

### Files

| File | Role |
|---|---|
| `models.py` | SQLAlchemy ORM models — 6 tables |
| `session.py` | Session factory + `init_db()` |

### Schema rules

- **6 tables:** `companies`, `jobs`, `active_targets`, `pipeline_history`, `contacts`, `outreach_log`
- `raw_data JSON` on every table populated from an external source: `companies`, `jobs`,
  `contacts`, `outreach_log`. Complete payload verbatim, never trimmed, never optional.
  `active_targets.raw_data` = snapshot of the triggering job/company at promotion.
  `pipeline_history` has **no** `raw_data` — it is a pure internal audit log.
- `companies` and `contacts` have no `profile_id` — they are global across all profiles.
- `jobs` and `active_targets` have `profile_id`.
- `companies.last_contact_lookup DATE` — updated after every successful contact lookup run for that company. Used to skip re-lookup at company level.
- `companies.signal_last_calculated DATE` — updated after every `scout search` run. Tracks when hiring signal was last recalculated for this company.

### Alembic — the only schema mechanism

- **`Base.metadata.create_all()` is never used** — not even on first init.
- `migrations/versions/0001_initial.py` creates the full 6-table schema.
- `scout init` runs `alembic upgrade head` against a fresh DB file.
- Every later column or table change = a new numbered migration. Naming: `<seq>_<short_description>.py`
  (e.g. `0002_add_raw_data_to_contacts.py`).
- If a new API field appears in `raw_data` that needs a named column → write a migration, then
  re-process from cache (no API call needed).
- `migrations/env.py` must load `database.path` from `config.yaml`, set
  `sqlalchemy.url = sqlite:///<path>` at runtime, and point `target_metadata` at
  `db.models.Base.metadata`. `alembic.ini` carries no URL. (See root CLAUDE.md Build notes.)

### Key constraints

- `jobs.dedup_hash TEXT UNIQUE NOT NULL` — enforced at DB level, not just in code. Hash input
  handles null domains and stable source ids — see `src/discovery/CLAUDE.md`.
- `pipeline_history`: CHECK that exactly one of `job_id` or `active_target_id` is non-null.
- `pipeline_history` is never deleted — permanent audit log.
- `outreach_log.contact_id` NOT NULL. `job_id` and `active_target_id` are both optional and
  independent (an outreach may reference a job, an active target, both, or neither).
- `contacts.job_id` → ON DELETE SET NULL (contact survives if linked job is deleted).
- `pipeline_history.job_id` / `active_target_id` → ON DELETE CASCADE.

### Concurrency & writes

- Source fetchers run in parallel (`network.max_concurrent`), but **every INSERT/UPDATE runs on a
  single writer thread** — SQLite has no concurrent writers. Fetchers return normalized records;
  the main thread writes them.
- Open every connection with `PRAGMA journal_mode=WAL;` and `PRAGMA busy_timeout=5000;`.
- `PRAGMA foreign_keys=ON;` on every connection — SQLite defaults it off, so the FK/CASCADE rules
  above are inert without it.

### session.py rules

- Session is created per CLI command invocation, not shared globally.
- Always close session in a `finally` block or use context manager.
- `init_db()` (called only by `scout init`) runs `alembic upgrade head` — it does not build tables itself.

---

## src/discovery/sources/active — Active Track Company Discovery

### What this module does

Finds companies to target directly (not job postings). Runs in parallel with passive fetchers during `scout search`. Results are upserted into the `companies` table.

### Sources

Source files live in this folder (`src/discovery/sources/active/`) — plugin folder, auto-loaded
at startup. Same attributes as passive sources (`SOURCE_NAME`, `SOURCE_TIER`, `NEEDS_BROWSER`)
— see `src/discovery/CLAUDE.md`.

| File | Source | Type | Tier | Cache TTL |
|---|---|---|---|---|
| `remote_es.py` | github.com/remote-es/remotes | Parse GitHub README | best_effort | 7 days |
| `curated_list.py` | Static curated list | Hardcoded | core | N/A (always loaded) |
| `wellfound_active.py` | Wellfound Barcelona | Scrape (browser) | experimental | 7 days |

`wellfound_active.py` is `experimental` + `NEEDS_BROWSER` — JS-rendered, bot-blocked. Off by
default; runs only with `--include-experimental`. `remote_es.py` parses a Markdown table in a
GitHub README — expected to break on format changes; the 7-day TTL absorbs most of that.

### Cache rules

- Cache path: `cache/active/<source_name>_<YYYY-MM-DD>.json`
- TTL is **7 days** (not 24h like passive sources — company lists change slowly).
- Same write rules: 2xx + valid body only. Never cache errors.
- `curated_list.py` has no cache — it reads from a hardcoded list in the file.

### Output — what gets written to DB

Each source returns a list of companies. For each company:
1. Match against the DB on normalized `domain`; if `domain` is null, match on `normalize(name)`.
   Never create a second row for a null-domain name that already exists.
2. If new → INSERT with `source=<source_name>`, `raw_data=<full record>`.
3. If existing → append `source` (if not already listed), refresh `last_job_posted` if relevant.
   Never overwrite an existing non-null field with a null.

### curated_list.py

- Contains a hardcoded list of Agile consulting firms: Centric, PA Consulting, Miratech, TEKsystems, CGI, and others.
- Update this list manually when new firms are identified.
- Each entry: `name, domain, notes` — minimal, enough to upsert a company record.

### After upsert — what happens next

Active track upserts companies only. It does **not** trigger contact lookup directly.

Contact lookup happens in step 4 of the main `scout search` flow — after signal has been computed (step 3). `intelligence/signal.py` runs first, then the main flow checks `companies.last_contact_lookup` for all High-signal companies. See § "Data flow — `scout search` (both tracks, every run)" above for the full sequence.

---

## src/contacts — Contact Lookup & Email Verification

⚠️ POLICY CONFLICT: this design assumes automatic Apollo/QuickEnrich lookups. Current instruction (2026-09-12) is legal-only, prefer a contact already in the job posting's description, no forced enrichment. Re-decide the approach before resuming this work.

### What this module does

Finds contacts (name, role, email, LinkedIn) at companies. Verifies email deliverability. Stores everything in the `contacts` table with `raw_data`.

### files

Quotas for all of these → `config/CLAUDE.md` (single reference, provisional pending research).

| File | Role |
|---|---|
| `base.py` | Abstract base for contact *finders* — `lookup()` only |
| `apollo.py` | Apollo.io — High-signal auto-lookup |
| `quickenrich.py` | QuickEnrich — on-demand Medium/Low lookup |
| `hunter.py` | Hunter.io — email finder + verification |
| `zerobounce.py` | ZeroBounce — email verification only |
| `snov.py` | Snov.io — one-time trial, **verification only** — does NOT implement BaseContactFinder |
| `verifier.py` | Multi-layer email verification orchestrator — DNS, (opt-in SMTP), hunter, zerobounce, snov, country APIs |

### base.py interface

```python
class BaseContactFinder:
    def lookup(self, company_domain: str) -> list[dict]   # returns raw contact records
```

Implements: `apollo.py`, `quickenrich.py`, `hunter.py`.
Does NOT implement: `snov.py` (verification only), `zerobounce.py` (verification only).

Every finder saves the raw API response to `cache/contacts/<source>_<domain>_<YYYY-MM-DD>.json` before returning. Cache TTL: 30 days.

### Lookup triggers

| Signal | When | Tool |
|---|---|---|
| High | Auto at search time — if `companies.last_contact_lookup` is null or > 30 days | `apollo.py` |
| Medium / Low | On-demand only: `scout contact lookup <company_id>` | `quickenrich.py` |
| Any | Manual: `scout contact add` | User entry |

After every Apollo call: print "Apollo used: this run. Monitor remaining quota at apollo.io dashboard."
Never track Apollo quota in DB — user checks the dashboard.

### Quota rules

- Never call Apollo for Medium/Low-signal companies — QuickEnrich only.
- Always check `companies.last_contact_lookup` before any API call — skip the whole company if < 30 days.
- If Apollo quota appears exhausted (no results returned despite valid company): warn user, skip.
- Snov.io: 50 one-time credits only. Reserve for highest-value contacts. Do not use in bulk.

### Email verification — verifier.py

Verification runs on all new contacts after lookup. Layered approach, no country restriction:

```
1. DNS/MX check (dnspython)     → eliminates dead domains. Free, unlimited, instant.
2. SMTP probe          [OPT-IN] → ask the mail server if the inbox exists.
3. Apollo built-in              → already part of Apollo lookup.
4. Hunter.io API                → 50/month free. Global.
5. ZeroBounce API               → 100/month free. Global.
6. Country-specific APIs        → Dropcontact (FR), Kaspr (EU) — keys under dropcontact:/kaspr:
7. Pattern gen + SMTP [OPT-IN]  → guess firstname.lastname@domain, verify via SMTP.
```

- **Layers 2 and 7 are off by default** (`verification.smtp_probe: false`). Live SMTP probes from a
  residential IP or your sending domain harm sender reputation and are unreliable against
  Google/Microsoft (they greylist or blanket-accept). Enable only from a throwaway IP.
- With `smtp_probe: false`, a contact can still be verified by layers 3–6; if none confirm, leave
  `email_verified = False` rather than probing.
- Layer 1 requires the `dnspython` package (see root CLAUDE.md Build notes).

Set `contacts.email_verified = True` only when a verification layer confirms deliverability.
Set `contacts.source` to the tool that found the contact (e.g. `apollo`, `hunter`, `pattern`).

### Storage rules

- Every contact record: `raw_data JSON` = complete API response for this contact.
- `contacts.last_lookup` = date this specific contact was last verified or updated.
- `companies.last_contact_lookup` = date we last ran any lookup for this company — used to skip the whole company before making any API call.
- A contact belongs to a company (`company_id`), optionally to a job (`job_id`). If the job is deleted, contact survives (ON DELETE SET NULL).
- Contacts are global — no `profile_id`.

---

## src/outreach — Sending Messages

⚠️ POLICY CONFLICT: this design assumes bulk throttled Gmail SMTP sending. Current instruction (2026-09-12) is send only where legal, on hold indefinitely. Re-decide the approach before resuming this work.

### Files

| File | Role |
|---|---|
| `renderer.py` | Load + render Jinja2 templates (StrictUndefined) |
| `email.py` | Gmail SMTP — compose, send, log |
| `linkedin.py` | Draft message, open browser, confirm, log |

### renderer.py rules

- Jinja2 environment: `StrictUndefined` — any missing variable raises an error **before** sending anything.
- Template path: `templates/<lang>/<template_name>.j2`
- Language selected by this priority: (1) explicit `--lang` flag; (2) `posting_language` of the
  contact's linked job (`jobs.posting_language` via `contacts.job_id`), when a job is linked;
  (3) profile `languages[0]`. Never infer language from a LinkedIn URL — `linkedin.com/in/…` has
  no country signal.
- Renderer is always called before send — never send an unrendered template.
- `--test` flag: renderer runs, output printed to stdout, nothing sent, nothing logged.

### email.py rules

- Gmail SMTP only. Credentials from `config.yaml` (`email:` section — `smtp_host`, `smtp_port`, `password`).
- Compose = render template → show preview → ask "Send? [y/N]" → on Y: send + log.
- Always log to `outreach_log` after send: `channel=email, date_sent=now, message_used=<rendered body>`.
- **Send throttle:** at most `email.send_max_per_run` (default 20) real sends per `scout`
  invocation. Between sends, sleep a random interval within `email.send_gap_seconds`
  (default `[45, 90]`). On hitting the cap: stop, print how many recipients remain unsent, exit 0.
- **Sender identity:** the active profile's `sender_email` must be the authenticated Gmail account
  or a verified Gmail "Send As" alias — otherwise SPF fails and the mail is spam-filed. `scout init`
  warns if `email.password`'s account and a profile's `sender_email` don't match a known identity.
- `--test`: print rendered email to stdout, skip SMTP, skip log, skip the throttle.

### linkedin.py rules

- No direct API. Flow: render message → print to terminal → open LinkedIn profile URL in browser → user pastes message manually → confirm sent? [y/N] → on Y: log.
- `--test`: print rendered message only, do not open browser, do not log.

### Log rules

- Every outreach attempt = one row in `outreach_log`.
- Multi-round follow-ups = new rows (do not update existing rows).
- `scout log-reply <outreach_log_id>` → sets `outreach_log.date_replied = today` and records reply notes.
- Log targets `outreach_log_id`, never `contact_id` — a contact can have multiple open outreach entries simultaneously.
- Never delete outreach_log rows.

---

## src/pipeline — Pipeline Management

### Files

| File | Role |
|---|---|
| `passive.py` | CRUD + stage transitions for the passive track (`jobs` table) |
| `active.py` | CRUD + stage transitions for the active track (`active_targets` table) |
| `history.py` | Shared utility — write every stage change to `pipeline_history` |

### Stage values

**Passive (`jobs.status`):** Saved → Applied → Interview → Offer → Rejected
**Active (`active_targets.status`):** Target → Outreach sent → Reply received → Meeting → Opportunity

### history.py — rules

Every status change in either track calls `history.log(job_id=..., active_target_id=..., from_status=..., to_status=..., notes=...)`.

- Exactly one of `job_id` or `active_target_id` must be non-null (enforced by DB CHECK constraint).
- `changed_at` = UTC timestamp, set by `history.py`, not by the caller. Any date-only comparison
  downstream (reminders, TTLs) converts to the local calendar date first — see root CLAUDE.md.
- Never delete pipeline_history rows — permanent audit log.
- `notes` is optional but encouraged: why the stage changed.

### passive.py rules

- `scout promote <job_id>` → creates an `active_targets` entry for the job's company + logs to pipeline_history with `from_status=None, to_status=Target`.
- Stage transitions validate allowed values — raise error on invalid status.
- `scout update <id>` can change: `status, notes, cv_version_used, follow_up_date`.

### active.py rules

- `scout active move <id> <new_status>` → updates `active_targets.status` + `date_status_changed` + logs to pipeline_history.
- `scout active add <company_id>` → INSERT into `active_targets` with `status=Target` + log to pipeline_history.
- Stage transitions validate allowed values.

---

## src/intelligence — Hiring Signal Scoring

### Files

| File | Role |
|---|---|
| `signal.py` | Compute hiring_signal per company, per profile, at query time |

### signal.py rules

Signal is **never stored** on `companies`. It is computed via JOIN at query time, filtered by `profile_id`.

```
High:    ≥1 job posted in last 30 days
Medium:  ≥1 job posted in last 90 days  OR  ≥2 jobs in last 12 months
Low:     ≥1 job seen, all older than 90 days
Unknown: no jobs seen for this profile (active-only company)
```

- `companies.signal_last_calculated` is updated after every `scout search` run.
- Signal is recalculated for all companies touched in the current run.
- Called in step 3 of the data flow — after passive and active tracks complete, before contact lookup.
- Signal result gates Apollo lookup: only `High` triggers automatic contact enrichment.

### Correctness

- Windows are measured against the **local calendar date**, not UTC.
- The 30 / 90 / 365-day windows overlap at the edges — classification is a pure function and is
  the main thing covered by `pytest tests/`. Cases to keep right:
  - exactly 1 job at 91 days → `Low` (not `Medium`)
  - 2 jobs, both older than 365 days → `Low` (the "≥2 in 12 months" clause fails)
  - job dated in the future (bad source data) → clamp to today, do not count as "last 30 days" only

---

## src/notifications — Run Alerts

### Files

| File | Role |
|---|---|
| `alerts.py` | Send email summary after every `scout search` run |

### alerts.py rules

- Triggered at the end of every `scout search` run (step 5 in data flow).
- Only sends if at least one of: new jobs found, new companies found, new contacts found.
- Recipient: `email.alert_recipient` from config.yaml.
- Uses Gmail SMTP (same credentials as outreach — `email.smtp_host`, `email.smtp_port`, `email.password`).
- Subject: `Scout — run summary: X new jobs · Y companies · Z contacts`
- Body: plain-text table — source name / count / errors.
- Never blocks the run — if email fails, log warning and continue.
- No HTML, no template — plain-text only. This is a system alert, not an outreach message.
- Not subject to the outreach send throttle — it is one system mail per run.
- Body includes the per-source status lines from the run (`OK` / `SUSPECT` / `FAIL` / `SKIPPED`).

---

## src/reminders — Follow-up Checker

### Files

| File | Role |
|---|---|
| `checker.py` | Find overdue follow-ups across both pipeline tracks |

### checker.py rules

- "today" = the **local calendar date** (timestamps are stored UTC; convert before comparing).
- Checks both tracks:
  - Passive: `jobs` where `status = applied` AND `follow_up_date <= today`
  - Active: `active_targets` where `status = Outreach sent` AND `date_status_changed + followup_reminder_days <= today`
- `followup_reminder_days` comes from the active profile config.
- Output: printed table — job/company name, status, days overdue, contact name if any.
- `--profile <name>` filters to that profile's jobs and targets.
- No DB writes — read-only command.
- Called by `scout reminders [--profile <name>]`.

---

## src/export — CSV Export

### Files

| File | Role |
|---|---|
| `csv_export.py` | Export all tables to CSV files, filterable by profile |

### csv_export.py rules

- Called by `scout export [--profile <name>]`.
- Exports to `data/exports/YYYY-MM-DD/` (`YYYY-MM-DD` = local calendar date) — one CSV per table.
- Tables exported: `jobs`, `active_targets`, `companies`, `contacts`, `outreach_log`, `pipeline_history`.
- `--profile <name>`: filters `jobs` and `active_targets` by `profile_id`. Companies and contacts are global — always exported in full.
- `raw_data JSON` column excluded from CSV (too large, not human-readable). All other columns included.
- File names: `jobs.csv`, `active_targets.csv`, `companies.csv`, `contacts.csv`, `outreach_log.csv`, `pipeline_history.csv`.
- No DB writes — read-only command.
- Print path to output folder when done.

---

## templates — Outreach Message Templates

### Structure

```
templates/
├── en/    # English templates
├── fr/    # French templates
└── es/    # Spanish templates
```

### File naming

`<type>_<variant>.j2` — examples:
- `email_initial.j2` — first email outreach
- `email_followup.j2` — follow-up after no reply
- `linkedin_initial.j2` — first LinkedIn message
- `linkedin_followup.j2` — follow-up on LinkedIn

Each language folder has the same set of template files. Always create all three language versions when adding a new template.

### Jinja2 rules

- All templates use **StrictUndefined** — every variable must be passed or the render fails.
- Never use default values inside templates (e.g. `{{ name | default('') }}`) — if a variable is missing, it should fail loudly, not silently.
- Keep templates short: email < 200 words, LinkedIn message < 300 characters.

### Required variables (minimum for every template)

```
{{ contact_name }}       # Contact's first name
{{ contact_role }}       # Their job title
{{ company_name }}       # Company name
{{ sender_name }}        # Sender's full name (from config)
{{ profile_summary }}    # One-line pitch from profile config
{{ cv_version }}         # CV version being referenced (if applicable)
```

### Adding a new template

1. Create the `.j2` file in `en/`, `fr/`, and `es/`.
2. Document the required variables at the top of the file as a Jinja2 comment: `{# Required: contact_name, company_name, ... #}`
3. Test with `scout outreach email <id> --test` before using for real.
