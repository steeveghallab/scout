# src/discovery — Passive Track Fetchers

## What this module does

Fetches job postings from multiple sources (APIs + scrapers), normalizes them, and deduplicates.
Every plugin runs under `scripts/run_jobs.py`, which writes the result to
`data/raw_jobs/<profile>/jobs_YYYY-MM-DD.json`. See root `CLAUDE.md` "Current implementation status".

## Plugin pattern

Sources live in `src/discovery/sources/passive/`. Every `.py` file in that folder is auto-loaded
at startup — no manual registration. To add a source: drop a file in `sources/passive/`, implement
`BaseSource`, and set these module-level attributes:

| Attribute | Type | Meaning |
|---|---|---|
| `SOURCE_NAME` | `str` | Unique id used by `--source`, cache filenames, logs |
| `SOURCE_TIER` | `"core" \| "best_effort" \| "experimental"` | Reliability label only — every source runs in a full run whatever its tier |
| `MIN_EXPECTED_RESULTS` | `int` (default 1) | A normal run returning fewer → logged `SUSPECT` (see Failure mode) |
| `NEEDS_BROWSER` | `bool` (default `False`) | Requires Playwright (`scout[browser]`); skipped with a warning if unavailable |

Active track sources live in `src/discovery/sources/active/` — see its `CLAUDE.md`.

## Source tiers

Set `SOURCE_TIER` on every source file. It describes how reliable a source is; it never decides
whether the source runs. Every full run runs every source.

- **core** — APIs, stable contracts, low breakage risk.
- **best_effort** — scrapers/RSS with reasonable stability.
- **experimental** — anti-bot protection, brittle markup, or browser-dependent; most likely to
  fail. A failure is a warning, the run continues, and the source is fixed rather than dropped.

## base.py — interface every fetcher must implement

```python
class BaseSource:
    def fetch(self, profile: dict) -> list[dict]   # returns raw records
    def normalize(self, raw: dict) -> dict          # returns normalized job dict
    def compute_dedup_hash(self, title: str, key: str) -> str
```

- `fetch()` saves the raw response to cache before returning — always, even on partial results.
  Honours `network.max_pages_per_source` on normal runs.
- `normalize()` must extract: `title, url, location, remote, salary_min, salary_max, salary_currency, posting_language, date_posted, description`.
- **`description`** — full plain-text job posting body, populated for every record, every source.
  Three ways a plugin gets it, in order of preference:
  1. **Already in the raw payload** — most APIs/RSS feeds return it in the list response.
  2. **One extra field on the same request** — e.g. greenhouse returns full `content` with `?content=true`.
  3. **A separate detail call** — `self._fetch_description(url)` (generic detail-page scrape via
     common CSS selectors) or a source-specific detail-endpoint call. One request per kept job;
     `null` only if the detail fetch fails.
  `_fetch_description()` reuses the description of a url already saved (non-empty) in
  `config['known_jobs_files']` — `run_jobs.py` sets it to every profile's `jobs_master.json` and this
  profile's today's file — and prints `detail pages: N loaded, M reused from earlier runs` every 25
  requests. A plugin that stores data from the detail page other than the description puts it in
  `raw_data["detail"]` and reads it back with `self._known_job(url)["detail"]` (see `dailyremote.py`).
  `run()` calls `normalize()` first with detail pages switched off (`_fetch_description` returns
  `None`) to apply the keep filter, then calls it again for kept jobs only — so `normalize()` must
  set `remote` and `location` without the detail page, and may be called twice per record. A source
  whose listing has no location at all loads its detail pages in `fetch()` instead (see
  `ageelink.py`, `paradigma_digital.py`).
  A detail page that answers 429 is retried once after `Retry-After` (else 10 s); three throttled
  jobs in a row switch detail pages off for the rest of the run (the jobs are saved without a
  description). A plugin for a site that throttles sets `DETAIL_DELAY_SECONDS`.
  The generic scrape removes menus/headers/footers from the whole page first; if that finds nothing
  (malformed HTML can put the whole ad inside a `<nav>`/`<header>`, e.g. michaelpage.fr), it looks
  again with them in place and removes them inside the found block only; if still nothing, it takes
  the JSON-LD JobPosting `description` (pages that render their text with JavaScript). A source
  whose visible ad is cut or cluttered sets `DESCRIPTION_FROM_JSONLD = True`: the JSON-LD ad is
  taken first (hellowork). The JSON-LD text loses any style rules the site leaks into it
  (`.css-x{display:…}`); plain text with dots and braces is left alone. A page that
  declares no charset is read as UTF-8 when its bytes are valid UTF-8 (requests would use Latin-1).
  Use `self._clean_description(html_or_text)` to strip HTML down to plain text before storing.
- Use `self._parse_salary_range(text)` to extract `(min, max, currency)` from a free-text salary
  string (handles `$70,000 - $90,000`, `€40K-€60K`, EU/CH/FR thousands-separator variants).
- **Before shipping a new plugin or touching an existing one's `normalize()`, diff every key in
  the raw payload against what's actually being extracted**, and verify field names against a live response.
- `compute_dedup_hash(title, key)` → `SHA256(_norm(title) + "|" + key)` where:
  - `_norm` = lowercase + strip punctuation + collapse whitespace.
  - `key` = `company_domain` if known, else `_norm(company_name)`
  - if the source exposes a stable posting id, append `"|" + SOURCE_NAME + ":" + external_id`

## work_mode.py — full remote vs hybrid from the ad's words

`work_mode(title, text, site_says_remote)` → `"remote"` (full remote: "Remote" in the title, or
phrases such as "fully remote", "100% remote", "télétravail complet", "100% teletrabajo"),
`"hybrid"` (partial home office: "home office", "hybrid", "télétravail", "teletrabajo", "híbrido"…)
or, when the ad says neither, `"remote"` if the site flags the job remote, else `None`. A phrase
right after "no / ni / sin / not / pas de / sans / kein / nicht" does not count. A hybrid job has
`remote: False`, tag "hybrid", "(hybrid)" after its location, and is kept by the plugin's
`_matches_profile` (`keep_hybrid`): anywhere, or — when the profile has `nearby_locations` — only if
its location names one of those places (whole words, case and accents ignored). "hybrid" as a
profile or a technology ("profil hybride", "hybrid cloud", "hybrid app") does not count. Used by
jobup_ch, jobs_ch, indeed_es, indeed_fr, talent_com_fr, apec_fr (full-remote words only); tecnoempleo
uses the site's own "(Híbrido)" label with `keep_hybrid`.

## browser.py — Playwright helper

`fetch_rendered(url, wait_for=None, timeout=15000, dismiss_consent=True, wait_until="networkidle")`
launches Chromium, loads the page, then waits once — at most 5 s in total — for any button in
`_CONSENT_SELECTORS` (Didomi, Axeptio, Cookiebot, OneTrust, generic "accept all") and clicks the
first one present. Use `wait_until="domcontentloaded"` + `wait_for=<selector>` on sites that keep
background connections open (they never reach network-idle).

## Last-run day and spend (optional, per source)

`BaseSource` has three attributes `run_jobs.py` uses: `since_date` (set before `run()`: the day of this
profile's last complete fetch of this source, or `None`), `fetch_completed` (the source sets it `True` only
when its fetch finished — otherwise the day does not move) and `spend_events` (dicts `service`, `jobs`,
`cost_usd`, `cost_kind`, optionally `account_month_usd`, `account_limit_usd`, `cycle_end`). A source that
ignores them is unaffected. `infojobs_api.py` (Apify route) is the only one using them: it keeps
jobs whose `publishedAt` is on or after `since_date` (jobs without a date are kept). The actor
`solidcode~infojobs-net-scraper` takes `since_date` (`_24_HOURS`, `_7_DAYS`, `_15_DAYS`, `ANY` — the only
windows InfoJobs offers) and `sort_by=PUBLICATION_DATE`, so `_since_window()` sends the smallest window
that reaches back to the start of the last-run day (same day → 24 h, 1–6 days → 7 days, 7–14 days → 15
days, longer or first run → any) and newest jobs come first. A keyword that hits its cap while even its
oldest job is still inside the period prints a warning (more may exist). Spend = the Apify account's
`monthlyUsageUsd` (`GET /v2/users/me/limits`, read-only, free) after the runs minus before; when the
counter has not moved yet, the price list is recorded instead ($0.00108 per job, no per-run fee),
labelled `estimate`.

## TLS verification

All plugins use `requests` defaults — `verify=True`, no `urllib3.disable_warnings()`.
**Never reintroduce `verify=False`** — all hostnames pass real cert validation.

- If SSL errors hit **all sources simultaneously**: corporate-proxy issue (company CA not in certifi).
  Fix: `pip install python-certifi-win32` — already in `requirements.txt`.
- If SSL error on **one specific host only**: per-plugin issue — fix that plugin only.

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

## Cache rules

- Cache path: `cache/passive/<source_name>_<profile>_<YYYY-MM-DD>.json` (`run_jobs.py` sets `source.profile_name`; a source built without a profile uses `<source_name>_<YYYY-MM-DD>.json`), so profiles never read each other's cache
- Check cache first. If file exists and is < 24h old → load from file, no API call; the log shows
  `[<source>] served from cache: N records saved at HH:MM today, no request to the site` (once per source).
- Write to cache only on **HTTP 2xx AND a body that parses to ≥ 1 record**. Never write errors,
  empty bodies, or a 200 that yields 0 parseable records (that path is flagged, not cached).
- `--refresh` flag bypasses cache for this run only.

## Normalization rules

- Salary: extract min/max/currency from free-text if necessary. `null` if not parseable — never guess.
- `posting_language`: `run()` sets it from the ad's own words, title + full description
  (`discovery/language.py`): `en`, `es`, `fr`, `de`, `ca` (Catalan), `pt`. The plugin's own value
  stays only when there is too little text to tell (a title alone); `self._detect_language(text)`
  returns None then, never a guess. English-only boards set `"en"` as that value (measured on saved
  jobs, ≥95% English): dailyremote, findwork, fourday_week, glassdoor, jobspresso, landing_jobs,
  nodesk, reed, remotive, themuse, weworkremotely, plus himalayas, jobicy, remoteok, usajobs,
  working_nomads. Mixed sources (arbeitnow, jobgether, lever, ashby, company-page ATSs) leave it None.
- `remote`: `True` only if the posting explicitly says remote. `False` otherwise — never assume.
- **Keep filter:** after normalizing, drop the job unless `remote is True` **or** its `location`
  matches a profile `locations` entry (e.g. "Barcelona") **or** names one of its `nearby_locations`
  (whole words, accents ignored — e.g. "Rubí, CT, ES"). Every source runs regardless of country —
  the filter is per-job, not per-source. An empty `location` passes the filter.
- `date_posted`: the publication date wherever the site shows it — the list, the job page's
  JSON-LD / data, or relative text. Helpers in `discovery/dates.py`: `relative_date(text)` ("added 4
  days ago", "hace 3 horas", "Publié hier", "4d"; hours and minutes counted back from the time read;
  "plus de 30 jours" → None), `date_value(v)` (ISO, day-first, RFC 2822, JavaScript, Unix s/ms),
  `page_posted_date(html, fields)` (JobPosting `datePosted`, else a `"datePosted"` field, else the
  source's own field names). Any job page loaded by `_fetch_description()` gives its date that way;
  `run()` fills a missing `date_posted` from it, else from the job saved earlier. A source whose date
  is only on the job page sets `DATE_FROM_DETAIL = True` (its job pages are loaded on every run, no
  reuse, so a re-published ad's later date is read) and, if the page names it differently,
  `DETAIL_DATE_FIELDS` (e.g. `("createdAt",)`). **The latest publication date always wins**, for
  every source and profile: `consolidate_jobs.py` moves a saved job's `date_posted` forward when a
  later sighting carries a later date, and tags it `republished`. A plugin whose job page itself
  says the ad was put online again adds the url to `self._republished`; `run()` then adds the
  `republished` tag (swissdevjobs_ch / germantechjobs_de: `activeFrom` more than 7 days after
  `createdAt`). `date_found` = today's **local calendar date**.
- `raw_data`: always the complete original record dict, set before normalization.

### Contact fields — present in every normalized record, `null` when not provided

| Field | Source(s) with real data | Notes |
|---|---|---|
| `apply_url` | lever (`applyUrl`), recruitee (`careers_apply_url`), ashby (`applyUrl`), workable company boards (`shortlink`), smartrecruiters (detail-endpoint `applyUrl`), usajobs (`ApplyURI[0]`), job_room_swiss (`jobContent.applyChannel.formUrl`, else `jobContent.externalUrl`) | Direct application form URL — distinct from `url` (the job posting) |
| `contact_email` | recruitee (`mailbox_email`), job_room_swiss (`jobContent.applyChannel.emailAddress`), usajobs (`AgencyContact[0].ContactEmail`, field name unverified) | Recruiter / HR inbox / ATS mailbox |
| `contact_name` | usajobs (`AgencyContact[0].ContactName`, field name unverified) | |
| `contact_phone` | job_room_swiss (`jobContent.applyChannel.phoneNumber`), usajobs (`AgencyContact[0].ContactPhone`, field name unverified) | |

## Dedup

- Within a run: `compute_dedup_hash()` collision → skip silently + increment counter.
- Across days: `scripts/consolidate_jobs.py --profile X` dedupes on `source` + `external_id` across all
  `data/raw_jobs/X/jobs_YYYY-MM-DD.json` files (earliest occurrence wins) when it builds X's
  `jobs_master.json`.
- Print total skipped at end: "X duplicates skipped across all sources."

---

## Rules for adding or changing sources

- **"0 results, no error" is not proof of "no data"** — suspect a wrong field name before concluding a source is empty. Always check the raw payload.
- **Prove the code with a positive control** — the same request on a case that should return data.
- **Diff the raw payload against what `normalize()` extracts before trusting a plugin.** Data in `raw_data` that isn't in the output dict is a silent bug.
- **Locale-specific salary parsing breaks regularly.** `_parse_salary_range` handles EU dot-grouping, Swiss apostrophe, French space — expect more locales to need the same fix.
- **Re-probe a source live before trusting any "dead" note.** Sites come back; blocking patterns change.
- **"0 kept" can mean the keep filter is working correctly**, not that the source is broken — check the raw records' locations before diagnosing.
- **First test = smallest test:** one keyword, 1–2 pages, before any full-profile run.
- **Retired sources stay retired** — 31 plugin files were deleted (list and reasons in `docs/dead-sources.md`). Do not recreate one without a new, specific reason to believe the site changed.
- **What each plugin does** (endpoint, selectors, quirks) is in the plugin's own docstring.
