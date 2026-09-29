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

## Per-source status

31 sources are retired and their plugin files deleted — list and reasons in `docs/dead-sources.md`.
Do not recreate one without a new, specific reason to believe the site changed.

`~Count` = jobs kept in one full run with profile `SGManager` (one keyword, "Manager"), unless the
row says otherwise. It moves with the keyword and the site: a sign the source works, not a target.

### Core

| Plugin | Status | ~Count | Notes |
|---|---|---|---|
| remoteok.py | **OK** | 99 (SG full run) | Public JSON API. The API sends some text UTF-8-encoded two or three times ("MecÃ¡nico"); `_repair` undoes it spot by spot in title, company, location and description (raw_data keeps what was sent) |
| remotive.py | **OK** | 32 (SG full run) | Product + management-finance categories |
| himalayas.py | **OK** | 26 (SG full run) | `guid`, `pubDate` unix ts |
| jobicy.py | **OK** | 12 (SG full run) | Public JSON API |
| arbeitnow.py | **OK** | 324 (SG full run) | `created_at` unix ts; `scraper_delay_seconds` pause between pages; one retry after a wait on a 429; a page that still fails keeps the earlier pages, uncached; stops when a page brings no new slug |
| greenhouse.py | **OK** | 369 (SG full run) | ATS; tokens: typeform, wallapop, newrelic, gitlab, remotecom, n26, dataiku, doctolib, mirakl |
| smartrecruiters.py | **OK** | 16 (SG full run) | ATS; tokens: DeliveryHero, Wallbox |
| landing_jobs.py | **OK** | 9 (small test) | Salary: `gross_salary_low/high`; company from URL slug. A remote job with no location in the API: countries from the job page's JSON-LD `applicantLocationRequirements` ("Remote (Portugal)"), page loaded only for such kept jobs, saved in `raw_data["detail"]` |
| recruitee.py | **OK** | 10 (SG full run) | ATS; token: holded |
| workable.py | **OK** | 2,559 (SG full run) | Search across all Workable companies: `GET jobs.workable.com/api/v1/jobs` (not in Workable's docs), per keyword one `workplace=remote` query + one `location=<city>` query, `pageToken` pages of 20, full description in the list answer. Plus company boards (`apply.workable.com/api/v3/accounts/{token}/jobs`; tokens: Skyscanner, Factorial, GFT — 0 openings) |
| lever.py | **OK** | 72 (SG full run) | ATS; tokens: qonto, aircall, contentsquare, ledger, swile, pigment, doctrine, agicap, malt |
| ashby.py | **OK** | 645 (SG full run) | ATS; tokens: perk, preply, docplanner, alan, spendesk, pennylane, backmarket, voodoo, sorare, kaizen, ramp |
| adzuna.py | **OK** | 135 (SG full run) | Needs `adzuna.app_id` + `adzuna.app_key`; per keyword (top 5), 2 pages per country — up to 50 calls/run |
| linkedin.py | **OK** | 60 (SG full run) | `/jobs/search/?f_WT=2` server-rendered; `ul.jobs-search__results-list li`; single page only (`start` doesn't advance); all 60 are remote and kept |

### Best-effort

| Plugin | Status | ~Count | Notes |
|---|---|---|---|
| personio.py | **OK** | 1 (SG full run) | ATS; tokens: fever, preply; XML `<position>` tags |
| france_travail.py | **OK** | 11 (SG full run) | Public website scraper; `li.result[data-id-offre]` on `candidat.francetravail.fr`; first 5 keywords, 20 per keyword; description via `_fetch_description()` |
| themuse.py | **OK** | 47 (SG full run) | Public API; category-based (no keyword search): Product Management, Project Management, Business Operations, Management |
| reed.py | **OK** | 24 (SG full run) | `__NEXT_DATA__` scraper; `/jobs/<kw>-jobs?keywords=<kw>&workingOption=remote` (Reed ignores `remote=true`); `props.pageProps.searchResults.jobs` (+ `promotedJobs`, deduped by job id); 25/page; first 3 keywords. `remote` from each job's `workingOption` (`remote` / `hybrid` / `onSite`); `eligibleUkOnly` → tag "UK only". Salary: `salaryType` 5 per year → salary fields, 2 per day / 1 per hour → tag ("GBP 400–500 per day"); `salaryDescription` 16 "Salary negotiable" / 64 "Competitive salary" hide the amounts on the site → tag only. Checked against the live job pages (24 jobs): salary and remote label all match. Description from the job page (`props.pageProps.consolidatedJobDetails.jobDetails.description`) through `BaseSource._fetch_description`: not loaded in the keep/drop pass, saved descriptions reused; a job saved with only the snippet (page failed) is marked `raw_data["detail"]["snippet_only"]` and retried. Reed jobs saved before this fix all have `remote: true`, most wrongly |
| findwork.py | **OK** | 19 (1 keyword, 1 page, small test) | Django server-rendered; `div[id^='job-']`; description = longest `div.col-12.pr-md-5.pl-md-5` block not starting with "Keywords"; job pages loaded in `normalize()` for kept jobs only (saved descriptions reused, a job saved without one loaded again on the next run); the same page's JSON-LD `jobLocationType` TELECOMMUTE → remote, location "Remote" when the list has none (some pages have no place at all: "in None"), saved in `raw_data["detail"]`; the job list is cached only when every search page answered (a 404 past the last page ends the keyword); first 3 keywords |
| usajobs.py | **OK** | 500 (SG full run) | `POST /Search/ExecuteSearch`; US federal remote jobs; description from the `PositionURI` detail page; cold run ~370 s, later runs reuse |
| job_room_swiss.py | **OK** | 5 (SG full run) | Public endpoint `POST https://www.job-room.ch/jobadservice/api/jobAdvertisements/_search`; no key; fields from `jobContent`; no salary; `posting_language` detected from content (the API's `languageIsoCode` is unreliable) |
| weworkremotely.py | **OK** | 85 (SG full run) | RSS — single all-jobs feed; title "Company: Title"; remote=True |
| teamtailor.py | **OK** | 3 (SG full run) | ATS JSON feed; `teamtailor.company_slugs`; defaults: schibsted, softonic |
| dailyremote.py | **OK** | 600 (SG full run) | `article.lst-card`; product category; `?page=N`; date from the card's byline ("40 mins ago"). No description (paywalled on the detail page); each detail page gives skill tags, company size + industry (→ `tags`) and sometimes the company name, kept in `raw_data["detail"]` and reused. Cold run ~7 min, later runs seconds |
| remotefr.py | **OK** | 21 (SG full run) | `li+a[/emploi-teletravail/]`; posting_language=fr when the ad is too short to detect |
| jobfluent.py | **OK** | 50 (2 pages, small test) | Barcelona board; `?page=N` (25/page) until a page brings no new job; `h3.offer-title` "Title at Company"; salary parsed; "added N days ago" only on newer cards; every job page has `<meta itemprop="datePosted">` (read by `dates.page_posted_date`): a job with no date yet has its page loaded once for it (`_needs_page_for_date`) |
| jobgether.py | **OK** | 80 (SG full run) | `div.group` cards; `/offer/[hex]-[slug]`; date and description from the job page's JSON-LD (the page renders its text with JavaScript) |
| careerjet.py | **OK** | 1,333 (SG full run) | API v4. The API has no job id and its `url` is a tracking link that changes on every request, so `external_id` = `cj-` + hash of title + company + location (`_ad_id`), also used to keep an ad found by several keywords once. Its `date` is the day Careerjet last refreshed the ad (moves forward over time). `locale_code` (config, default `es_ES`), `location` = the profile's first non-Remote location, one query per keyword, paged with `offset` (`page` stops at 10) until offset ≥ `hits`, a call brings no new job, or the page ceiling (reported). The outgoing IP must be whitelisted (`docs/api-registrations.md` §4); a 403 names the IP. `user_ip` = `careerjet.user_ip` or this machine's public IP. `page_size`/`fragment_size` are ignored: 20 jobs per call, description = the API's ≤ ~200-character snippet (job links open a generic page, no detail page loaded). Job links (`jobviewtrack.com`) may expire |
| infojobs_api.py | **OK** | 17 (SG full run) | Two routes. **Official API** when `infojobs.client_id` + `client_secret` are set (registration closed — `docs/api-registrations.md` §2): one `GET /api/9/offer` search per keyword, 50 per page until no new offer; full description from `GET /api/7/offer/{id}` for kept jobs only; field names not checked against a live response. **Apify actor** (`solidcode~infojobs-net-scraper`) when no credentials are set and the profile's `use_apify` is on: up to 3 keywords, one actor run each, filtered by the profile's first non-Remote location as an InfoJobs province (`_PROVINCES`), published within the last-run window. |

### Experimental

| Plugin | Status | ~Count | Notes |
|---|---|---|---|
| indeed_es.py | **OK** | 0 (SG full run) | python-jobspy; `country_indeed="SPAIN"`, `hours_old=72` (all jobs of the last 72 h; JobSpy ignores `is_remote` for Indeed when `hours_old` is set). Work mode from the ad's words (`work_mode.py`, site flag = JobSpy `is_remote`): kept = Barcelona, remote, hybrid. First keyword only |
| indeed_fr.py | **OK** | 3 (SG full run) | python-jobspy; `country_indeed="FRANCE"`, `is_remote=True`, no date limit (remote jobs only). Indeed's remote flag includes hybrid ads ("télétravail 2 jours / semaine"): work mode from the ad's words (`work_mode.py`). First keyword only |
| glassdoor.py | **OK** | 25 (SG full run) | requests+BS4; `li[data-jobid]` cards; `remoteWorkType=1`; `tldp=1` cookie (US locale) |
| jobspresso.py | **OK** | 20 (SG full run) | WP Job Manager; `li.job_listing`; remote=True |
| nodesk.py | **OK** | 49 (SG full run) | `li.bt` cards; remote=True; salary from "$XK–$YK" text; description = the job page's `div.grey-800` (the ad only) |
| tecnoempleo.py | **OK** | 39 (2 pages, small test: 9 remote, 22 hybrid, 8 Barcelona) | `/rf-[hex]` hrefs; company = `a.link-muted` to `/<company>-trabajo` (older cards `/re-N`; some ads name no company anywhere); `span>b` for location + modality: "(100% remoto)" remote, "(Híbrido)" → tag "hybrid", "(hybrid)" after the location, kept (`keep_hybrid`); salary "48.000€ - 60.000€ b/a" → salary fields; posting_language=es when the ad is too short to detect; description from the detail page's `JobPosting` JSON, else `div.fs--16.text-gray-800` |
| manfred.py | **OK** | 7 (SG full run) | REST API `/api/v2/public/offers`; `remotePercentage==100` → remote; es |
| hellowork.py | **OK** | 145 (SG full run) | `/emploi/metier_product-manager.html`; `aria-label` packs all fields; `?p=N`; the 20-page ceiling is reached (400 listed, more exist). One detail page per kept job, loaded every run (date from its JSON-LD); the ad text = the JSON-LD description (`DESCRIPTION_FROM_JSONLD`) — the visible "Détail du poste" is cut ("Voir plus") and the page around it is cluttered; a connection reset or timeout on a page is retried once, then the earlier pages are kept, uncached |
| pagepersonnel_fr.py | **OK** | 11 (SG full run) | Playwright; `class="job-tile"`; `company_name` empty (Michael Page hides hiring companies). Tiles show no date: one job page per kept job (plain request) for `datePosted` and the full ad (`div.j-detail`); the tile summary if the page fails |
| collective_work.py | **OK** | 1 (SG full run) | Playwright; `div.job-line`; remote=True when "Télétravail" in card text |
| apec_fr.py | **OK** | 113 ("Scrum Master", small test: 87 partiel, 26 ponctuel) | No browser: the site's search service `POST /cms/webservices/rechercheOffre` (JSON), one search per profile keyword and per `typesTeletravail` option (20765 "Télétravail partiel possible", 20766 "Télétravail ponctuel autorisé"; no full-remote option), 100 per page, relevance order. Jobs without home working are not fetched (French on-site, dropped anyway). Full remote from the title/snippet words, else hybrid (tag "hybrid" + the option, "(hybrid)" after the location, kept). Ad text = `texteOffre` snippet (the ad data service answers 403). Salary from `salaireTexte` ("50 - 55 k€") |
| fourday_week.py | **OK** | 187 (SG full run) | Public JSON API `/api/jobs?page=N` (25/page, has_more); UUID id; unix `posted`; `is_expired` filter; one detail page per job with `DETAIL_DELAY_SECONDS = 1.0` (the site answers 429 to fast requests); cold run ~400 s |
| dynamite_jobs.py | **OK** | 1,031 (SG full run) | The site's Algolia index `prod_jobs`: one browser load of `/remote-jobs` reads the app id + public search key from the site's own request (not in the static JS), then plain `requests`. Filter `flags.isVisible:true`, `flags.isBlocked:false`, then `status == "published"` in code (drops finished jobs; `status` is not filterable). Max 1,000 hits per search → two searches, `locationSlugs:US` / `locationSlugs:-US` (warns if either passes 1,000). Hits with < 20 characters of description (internal test entries) are skipped. `location` = "Remote: " + regions/countries allowed; hourly/monthly salary in `tags`, yearly in the salary fields; skills in `tags`. ~20 s per run |
| lennys_jobs.py | **OK** | 3 (SG full run) | Playwright; links out to the original ATS pages |
| germantechjobs_de.py | **OK** | 4 (SG full run) | Playwright; LD+JSON ItemList; mostly dropped (German offices). Job page (plain request) = same software as swissdevjobs_ch: ad, date (`activeFrom`, else `createdAt`) and `republished` tag from `window.__detailedJob` |
| swissdevjobs_ch.py | **OK** | 7 (SG full run) | Playwright; reads `/jobs/all/remote` (every remote job on one page; `/jobs` ignores `?page=N`); LD+JSON ItemList + `data-test="card-body"` cards; skips the `/jobs/-Newsletter-Teaser` advert; remote = "+ Remote" badge — "+ Remote (CH)" means remote from within Switzerland. The job page's HTML is empty (JavaScript app): ad = `window.__detailedJob` `description` + responsibilities + must/nice requirements; date = its `activeFrom` (last put online), else `createdAt`; tag `republished` when `activeFrom` is more than 7 days after `createdAt` |
| wellfound.py | **OK** | 693 (SG full run) | Playwright; `/role/r/product-manager?remote=true&page=N` (~40 per page, ~7 s per page); jobs read from the page's `__NEXT_DATA__` Apollo cache (`JobListingSearchResult` + company from `StartupResult.highlightedJobListings`): `remote`, full description, `acceptedRemoteLocationNames` → `location` "Remote: <countries> (<cities>)", compensation, `liveStartAt` date. Job pages answer 403 to plain requests and are not loaded. Some live listings are years old |
| jobs_ch.py | **OK** | 109 (SG full run) | Same platform as jobup.ch: jobup_ch's class with the jobs.ch addresses (`job-search-api.jobs.ch/search`, `/en/vacancies/detail/<id>/`); same search, `JobPosting` job-page data and full remote / hybrid rule. 20 job pages: 16 s |
| jobup_ch.py | **OK** | 108 (SG full run) | The site's search service `job-search-api.jobup.ch/search?query=<kw>&page=N` (one search per profile keyword, 20 per page); one `requests.Session` with `%20` spaces (a `+` search redirects in a loop without cookies). No remote filter exists (`onlyremote` does nothing). Each job page's `JobPosting` JSON-LD gives description, benefits, salary, date; loaded in `fetch()` because the keep filter needs it; kept jobs' page data reused. Work mode from the ad's words (`work_mode.py`, site flag = `jobLocationType` TELECOMMUTE); nothing said → dropped. 57 job pages: 33 s, 0 × 403 |
| remote_es_list.py | **OK** | 4 (SG full run) | Public JSON API `/api/jobs?page=N`; client-side keyword filter |
| talent_com_fr.py | **OK** | 7 ("Scrum Master", small test, all hybrid) | `data-job-id` cards; `[class*="JobCard_title/company/location"]` (class prefix stable, hash suffix may change); one search per profile keyword (`/jobs?k=`; `l=` changes nothing; no pagination). The ad is the job page's `[class^=styles_jobDescriptionColumn]` (no JSON-LD), loaded in `fetch()` because the keep filter needs it, saved in `raw_data["detail"]` and reused. Work mode from the ad's words (`work_mode.py`): hybrid → kept |
| kairosds.py | **OK** | 0 (SG full run: the site answered 500) | Single company (Kairós DS); `div.kt-widget4__info`; es |
| paradigma_digital.py | **OK (0 kept)** | 0 (SG full run) | Single company (Paradigma Digital, one Madrid office). Job URLs = union of the sitemap and the `div.grid.pd-accordion` listing (disjoint sets); title from the `<title>` tag; `location`/`remote` from the detail page's `JobPosting` JSON-LD (`jobLocationType` is never set); description = the JSON-LD's intro snippet (full text is client-side JS) |
| ageelink.py | **OK** | 64 (SG full run) | Listing `/offres-emploi?keywords=&page=N` (6 jobs/page), one detail page per job for contract, work mode, city and description (~200 s). Few fully remote; most CDI hybrid in Paris; `location` often empty |
| working_nomads.py | **OK** | 54 (SG full run) | Public JSON API `/api/exposed_jobs/`; the same ~58 remote jobs whatever the keyword; remote=True |

---

## Rules for adding or changing sources

- **"0 results, no error" is not proof of "no data"** — suspect a wrong field name before concluding a source is empty. Always check the raw payload.
- **Prove the code with a positive control** — the same request on a case that should return data.
- **Diff the raw payload against what `normalize()` extracts before trusting a plugin.** Data in `raw_data` that isn't in the output dict is a silent bug.
- **Locale-specific salary parsing breaks regularly.** `_parse_salary_range` handles EU dot-grouping, Swiss apostrophe, French space — expect more locales to need the same fix.
- **Re-probe a source live before trusting any "dead" note.** Sites come back; blocking patterns change.
- **"0 kept" can mean the keep filter is working correctly**, not that the source is broken — check the raw records' locations before diagnosing.
- **First test = smallest test:** one keyword, 1–2 pages, before any full-profile run.
