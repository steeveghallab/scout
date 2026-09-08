# src/discovery — Passive Track Fetchers

## What this module does

Fetches job postings from multiple sources (APIs + scrapers), normalizes them, deduplicates, and writes to the `jobs` table. All fetchers run in parallel during `scout search`.

## Plugin pattern

Sources live in `src/discovery/sources/passive/`. Every `.py` file in that folder is auto-loaded
at startup — no manual registration. To add a source: drop a file in `sources/passive/`, implement
`BaseSource`, and set these module-level attributes:

| Attribute | Type | Meaning |
|---|---|---|
| `SOURCE_NAME` | `str` | Unique id used by `--source`, cache filenames, logs |
| `SOURCE_TIER` | `"core" \| "best_effort" \| "experimental"` | `core` + `best_effort` run by default; `experimental` needs `--include-experimental` |
| `MIN_EXPECTED_RESULTS` | `int` (default 1) | A normal run returning fewer → logged `SUSPECT` (see Failure mode) |
| `NEEDS_BROWSER` | `bool` (default `False`) | Requires Playwright (`scout[browser]`); skipped with a warning if unavailable |

Active track sources live in `src/discovery/sources/active/` — same pattern.

## base.py — interface every fetcher must implement

```python
class BaseSource:
    def fetch(self, profile: dict) -> list[dict]   # returns raw records
    def normalize(self, raw: dict) -> dict          # returns normalized job dict
    def compute_dedup_hash(self, title: str, key: str) -> str
```

- `fetch()` saves the raw response to cache before returning — always, even on partial results.
  Honours `network.max_pages_per_source` on normal runs.
- `normalize()` must extract: `title, url, location, remote, salary_min, salary_max, salary_currency, posting_language, date_posted`.
- `compute_dedup_hash(title, key)` → `SHA256(_norm(title) + "|" + key)` where:
  - `_norm` = lowercase + strip punctuation + collapse whitespace + strip trailing city/region suffix
  - `key` = `company_domain` if known, else `_norm(company_name)`
  - if the source exposes a stable posting id, append `"|" + SOURCE_NAME + ":" + external_id`
    so two genuinely different postings can never collide on a null domain + shared title.

## Cache rules

- Cache path: `cache/passive/<source_name>_<YYYY-MM-DD>.json`
- Check cache first. If file exists and is < 24h old → load from file, no API call.
- Write to cache only on **HTTP 2xx AND a body that parses to ≥ 1 record**. Never write errors,
  empty bodies, or a 200 that yields 0 parseable records (that path is flagged, not cached).
- `--refresh` flag bypasses cache for this run only.

## Source tiers

Set `SOURCE_TIER` on every source file. Default `scout search` runs **core + best_effort**.

- **core** — APIs, stable contracts, low breakage risk. Expected to work every run.
- **best_effort** — scrapers/RSS with reasonable stability. Allowed to fail or return 0 often;
  failures are warnings, not errors.
- **experimental** — **off by default**, `--include-experimental` to run. Aggressive anti-bot,
  brittle markup, ToS-restricted, quota-capped, or browser-dependent. Do not rely on these.

## Per-source table — E1 plugins (built as of 2026-09-07)

E1 = free JSON, no auth. All live in `sources/passive/`. Output: `data/jobs_YYYY-MM-DD.json`.

| Plugin file | Tier | Status | Verified results | Notes |
|---|---|---|---|---|
| remoteok.py | core | **OK** | ~100 | Public JSON API, no auth |
| remotive.py | core | **OK** | ~34 | Fetches product + management-finance categories |
| himalayas.py | core | **OK** | ~100 | Fields: `companyName`, `applicationLink`, `guid`, `pubDate` (unix ts) |
| jobicy.py | core | **OK** | ~10 | Public JSON API |
| arbeitnow.py | core | **OK** | ~113 | `created_at` is unix timestamp |
| greenhouse.py | core | **OK** | ~441 | ATS pattern — tokens: typeform, wallapop, newrelic, gitlab, remotecom, n26, dataiku, doctolib, mirakl |
| smartrecruiters.py | core | **OK** | ~22 | ATS pattern — tokens: DeliveryHero, Wallbox |
| landing_jobs.py | best_effort | **OK** | ~11 | API returns plain list (not dict); company from URL slug; salary: `gross_salary_low/high` |
| recruitee.py | best_effort | **OK** | ~9 | ATS pattern — token: holded (Barcelona HR SaaS) |
| workable.py | best_effort | **OK (0 jobs)** | 0 | ATS pattern, POST to v3 API — tokens Skyscanner/Factorial/GFT valid, no current openings |
| careerjet.py | best_effort | **SKIPPED** | — | Needs free `affid` — register at careerjet.com/partners/ |
| personio.py | best_effort | **OK** | 1 | Tokens: fever, preply; XML uses `<position>` tags, `.com` domain first |
| lever.py | core | **OK** | 19 | Tokens: qonto, aircall, contentsquare, ledger, swile, pigment, doctrine, agicap, malt |
| ashby.py | core | **OK (0 jobs)** | 0 | Tokens: perk, preply, docplanner, alan, spendesk, pennylane, backmarket, voodoo, sorare, kaizen |
| wttj.py | experimental | **NEEDS_BROWSER** | — | Next.js SPA — no data in server HTML |
| working_nomads.py | experimental | **NEEDS_BROWSER** | — | AngularJS SPA — RSS URL returns HTML not XML |

## E2 plugins — built 2026-09-07 (8 sources)

E2 = free API key required. All live in `sources/passive/`. Output: `data/jobs_YYYY-MM-DD.json`.

| Plugin file | Tier | Status | Key(s) needed | Notes |
|---|---|---|---|---|
| adzuna.py | core | **UNVERIFIED** | `adzuna.app_id` + `adzuna.app_key` | Multi-country (15 countries); 1,000 calls/month; salary not currency-tagged |
| france_travail.py | core | **UNVERIFIED** | `france_travail.client_id` + `client_secret` | OAuth2 client_credentials; Content-Range pagination; always `posting_language=fr` |
| themuse.py | best_effort | **UNVERIFIED** | none — public API | Category-based (no keyword search); no salary; `page_count` pagination |
| reed.py | best_effort | **UNVERIFIED** | `reed.api_key` | UK board; Basic auth (key as username); date_posted = expiry date (no post date in search) |
| findwork.py | best_effort | **UNVERIFIED** | `findwork.api_key` | Remote-focused global; DRF pagination (`next` link); fields: `role`, `company_name`, `keywords` |
| infojobs_api.py | best_effort | **UNVERIFIED** | `apify.api_key` | Spain's largest; Apify actor `nomad-agent~infojobs-scraper`; 120s actor timeout |
| usajobs.py | best_effort | **UNVERIFIED** | `usajobs.api_key` + `usajobs.user_agent` | US federal only; `RemoteIndicator=True` filter; date_posted = close date |
| job_room_swiss.py | best_effort | **UNVERIFIED** | `apify.api_key` | Official API requires SECO approval — uses Apify actor `studio-amba~job-room-ch-scraper` instead; no salary |

## E3 plugins — built + tested 2026-09-08 (5 sources; 1 deleted)

E3 = RSS feeds + one new ATS pattern (TeamTailor). No API keys required.

| Plugin file | Tier | Status | Kind | Notes |
|---|---|---|---|---|
| weworkremotely.py | best_effort | **OK (91)** | RSS | Single all-jobs feed (category feeds all return 301); title format "Company: Title"; always remote=True |
| teamtailor.py | best_effort | **OK (3+)** | ATS | JSON Feed format (not JSON:API); default slugs: schibsted, softonic; config key `teamtailor.company_slugs` |
| jobspresso.py | experimental | **BROKEN — RSS dead** | RSS | Site has ~20 live jobs but WordPress RSS returns 0 items; needs HTML scraper (E4) to be useful |
| nodesk.py | experimental | **BROKEN — no RSS** | RSS | All RSS paths return 404; site likely JS-rendered; needs Playwright scraper (E4/E5) |
| tecnoempleo.py | experimental | **BROKEN — no RSS** | RSS | All RSS URL patterns return 404; no public API; needs HTML scraper (E4) |
| ~~france_travail_rss.py~~ | — | **DELETED** | RSS | Redundant — france_travail.py (E2) already returns FT's own vacancies as employer via their job board API |

## Failure mode

- **Soft fail per source.** Timeout, HTTP error, parse error, missing browser → clear warning,
  continue with the rest. Never abort the whole run for one source.
- Timeouts: 10s APIs / 15s scrapers — from config, never hardcoded.
- **Retries:** APIs — 1 retry with exponential backoff on timeout/5xx only. Scrapers — no retry;
  wait `network.scraper_delay_seconds` between requests to the same domain.
- **Silent-breakage detection:** a source that returns 0 records on an otherwise-OK response
  (or fewer than `MIN_EXPECTED_RESULTS` on a normal run) is logged `SUSPECT`, distinct from
  `OK: 0 new`. A per-source consecutive-`SUSPECT` counter is persisted; after 3 consecutive
  runs the end-of-run summary prints `⚠ <source> may be broken`.
- Print a per-source status line at the end of every run: `OK: N new` / `OK: 0 new` /
  `SUSPECT: 0 records` / `FAIL: <reason>` / `SKIPPED: <reason>`.

## deduplicator.py

- Checks `dedup_hash` against the `jobs` table UNIQUE constraint.
- On collision: skip silently + increment counter.
- Print total skipped at end: "X duplicates skipped across all sources."
- Dedup is cross-source and cross-run — checks full DB, not just current run.

## Normalization rules

- Salary: extract min/max/currency from free-text if necessary. `null` if not parseable — never guess.
- `posting_language`: detect from title/description — `en`, `fr`, `es`.
- `remote`: `True` only if the posting explicitly says remote. `False` otherwise — never assume.
- **Keep filter:** after normalizing, drop the job unless `remote is True` **or** its `location`
  matches a profile `locations` entry (e.g. "Barcelona"). Every non-experimental source runs
  regardless of country — the filter is per-job, not per-source.
- `date_posted`: source date if available. `date_found` = today's **local calendar date**.
- `raw_data`: always the complete original record dict, set before normalization.
