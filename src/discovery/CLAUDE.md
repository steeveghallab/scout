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

Active track sources live in `src/discovery/sources/active/` — same pattern.

## Source tiers

Set `SOURCE_TIER` on every source file. It describes how reliable a source is; it never decides
whether the source runs. Every full run runs every source.

- **core** — APIs, stable contracts, low breakage risk.
- **best_effort** — scrapers/RSS with reasonable stability.
- **experimental** — anti-bot protection, brittle markup, or browser-dependent; most likely to
  fail. A failure is a warning, the run continues, and the source should be fixed rather than dropped.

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
- **`description`** — full plain-text job posting body, populated for every record, every source,
  no exceptions. Three ways a plugin gets it, in order of preference:
  1. **Already in the raw payload** — most APIs/RSS feeds return it in the list response.
  2. **One extra field on the same request** — e.g. greenhouse returns full `content` when called with `?content=true`; no extra HTTP call needed.
  3. **A genuinely separate detail call** — use `self._fetch_description(url)` (generic
     detail-page scrape via common CSS selectors) or a source-specific detail-endpoint call.
     This adds one request per kept job — acceptable; `null` only if the detail fetch fails.
  `_fetch_description()` reuses the description of a url already saved (non-empty) in
  `config['known_jobs_files']` — `run_jobs.py` sets it to every profile's `jobs_master.json` and this profile's
  today's file — and
  prints `detail pages: N loaded, M reused from earlier runs` every 25 requests.
  A plugin that stores data from the detail page other than the description puts it in
  `raw_data["detail"]` and reads it back with `self._known_job(url)["detail"]` (see `dailyremote.py`).
  `run()` calls `normalize()` first with detail pages switched off (`_fetch_description` returns
  `None`) to apply the keep filter, then calls it again for kept jobs only — so `normalize()` must
  set `remote` and `location` without the detail page, and may be called twice per record.
  A detail page that answers 429 is retried once after `Retry-After` (else 10 s); three throttled
  jobs in a row switch detail pages off for the rest of the run (the jobs are saved without a
  description). A plugin for a site that throttles sets `DETAIL_DELAY_SECONDS`.
  Use `self._clean_description(html_or_text)` to strip HTML down to plain text before storing.
- Use `self._parse_salary_range(text)` to extract `(min, max, currency)` from a free-text salary
  string (handles `$70,000 - $90,000`, `€40K-€60K`, EU/CH/FR thousands-separator variants).
- **Before shipping a new plugin or touching an existing one's `normalize()`, diff every key in
  the raw payload against what's actually being extracted.** Real bugs have hidden data in
  `raw_data` that never made it to the output dict — always verify field names against a live response.
- `compute_dedup_hash(title, key)` → `SHA256(_norm(title) + "|" + key)` where:
  - `_norm` = lowercase + strip punctuation + collapse whitespace.
  - `key` = `company_domain` if known, else `_norm(company_name)`
  - if the source exposes a stable posting id, append `"|" + SOURCE_NAME + ":" + external_id`

## Last-run day and spend (optional, per source)

`BaseSource` has three attributes `run_jobs.py` uses: `since_date` (set before `run()`: the day of this
profile's last complete fetch of this source, or `None`), `fetch_completed` (the source sets it `True` only
when its fetch finished — otherwise the day does not move) and `spend_events` (dicts `service`, `jobs`,
`cost_usd`, `cost_kind`, optionally `account_month_usd`, `account_limit_usd`, `cycle_end`). A source that
ignores them behaves as before. `infojobs_api.py` (Apify route) is the only one using them: it keeps
jobs whose `publishedAt` is on or after `since_date` (jobs without a date are kept). The actor
`solidcode~infojobs-net-scraper` takes `since_date` (`_24_HOURS`, `_7_DAYS`, `_15_DAYS`, `ANY` — the only
windows InfoJobs offers) and `sort_by=PUBLICATION_DATE`, so `_since_window()` sends the smallest window
that reaches back to the start of the last-run day (same day → 24 h, 1–6 days → 7 days, 7–14 days → 15
days, longer or first run → any) and newest jobs come first. A keyword that hits its cap while even its
oldest job is still inside the period prints a warning (more may exist). Spend = the Apify account's
`monthlyUsageUsd` (`GET /v2/users/me/limits`, read-only, free) after the runs minus before; right after a
run the counter can still show the old total (seen 2026-09-26), and then the price list is recorded
instead ($0.00108 per job, no per-run fee), labelled `estimate`.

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

- Cache path: `cache/passive/<source_name>_<profile>_<YYYY-MM-DD>.json` (`run_jobs.py` sets `source.profile_name`; a source built without a profile keeps `<source_name>_<YYYY-MM-DD>.json`), so profiles never read each other's cache
- Check cache first. If file exists and is < 24h old → load from file, no API call.
- Write to cache only on **HTTP 2xx AND a body that parses to ≥ 1 record**. Never write errors,
  empty bodies, or a 200 that yields 0 parseable records (that path is flagged, not cached).
- `--refresh` flag bypasses cache for this run only.

## Normalization rules

- Salary: extract min/max/currency from free-text if necessary. `null` if not parseable — never guess.
- `posting_language`: detect from title/description — `en`, `fr`, `es`.
- `remote`: `True` only if the posting explicitly says remote. `False` otherwise — never assume.
- **Keep filter:** after normalizing, drop the job unless `remote is True` **or** its `location`
  matches a profile `locations` entry (e.g. "Barcelona"). Every non-experimental source runs
  regardless of country — the filter is per-job, not per-source.
- `date_posted`: source date if available. `date_found` = today's **local calendar date**.
- `raw_data`: always the complete original record dict, set before normalization.

### Contact fields — present in every normalized record, `null` when not provided

| Field | Source(s) with real data | Notes |
|---|---|---|
| `apply_url` | lever (`applyUrl`), recruitee (`careers_apply_url`), ashby (`applyUrl`), workable (`shortlink`), smartrecruiters (detail-endpoint `applyUrl`), france_travail (`origineOffre.urlOrigine`), usajobs (`ApplyURI[0]`), job_room_swiss (`jobContent.applyChannel.formUrl`, else `jobContent.externalUrl`) | Direct application form URL — distinct from `url` (the job posting). `null` for all other sources. |
| `contact_email` | recruitee (`mailbox_email`), france_travail (`contact.courriel`), job_room_swiss (`jobContent.applyChannel.emailAddress`), usajobs (`AgencyContact[0].ContactEmail`, unverified field name) | Recruiter / HR inbox / ATS mailbox email. `null` for all other sources. |
| `contact_name` | france_travail (`contact.nom`), usajobs (`AgencyContact[0].ContactName`, unverified field name) | `null` for all other sources. |
| `contact_phone` | france_travail (`contact.telephone`), job_room_swiss (`jobContent.applyChannel.phoneNumber`), usajobs (`AgencyContact[0].ContactPhone`, unverified field name) | `null` for all other sources. |

## Dedup

- Within a run: `compute_dedup_hash()` collision → skip silently + increment counter.
- Across days: `scripts/consolidate_jobs.py --profile X` dedupes on `source` + `external_id` across all
  `data/raw_jobs/X/jobs_YYYY-MM-DD.json` files (earliest occurrence wins) when it builds X's
  `jobs_master.json`.
- Print total skipped at end: "X duplicates skipped across all sources."

---

## Per-source status

**30 sources permanently retired — plugin files deleted.** Full list + reasons → `docs/dead-sources.md`.
**Do not recreate any of these** without a new specific reason to believe the underlying site changed:
wttj, jobtic_ch, joinup_ch, jobteaser, lesjeudis, meteojob, regionsjob, jobijoba_fr, jobrapido_fr,
scrum_league, frenchproduit, cadremploi, hibyrd, wefiit, millenials_io, lehibou, cremedelacreme,
shakers, women_in_product, agile_france, chooseyourboss, getpro, robert_walters_fr, aravati,
urban_linker, comet, talroo, reforge_jobs, product_led_alliance, tietalent.

`la_french_tech.py` and `licorne_society.py` are kept (files still present, dead for job search)
because each led to a real active-track source — see `src/discovery/sources/active/CLAUDE.md`.

`~Count` = jobs kept in the 2026-09-25 full run with profile `SGManager` (one keyword, "Manager"). It moves with the keyword and with the site, so read it as a sign the source works, not as a fixed number.

### Core

| Plugin | Status | ~Count | Notes |
|---|---|---|---|
| remoteok.py | **OK** | 99 | Public JSON API |
| remotive.py | **OK** | 38 | Product + management-finance categories |
| himalayas.py | **OK** | 20 | `guid`, `pubDate` unix ts |
| jobicy.py | **OK** | 12 | Public JSON API |
| arbeitnow.py | **OK** | 227 | `created_at` unix timestamp; `scraper_delay_seconds` pause between pages (a burst got `429` at page 15); one retry after a wait on a 429; a page that still fails keeps the earlier pages, uncached; stops when a page brings no new slug |
| greenhouse.py | **OK** | 398 | ATS; tokens: typeform, wallapop, newrelic, gitlab, remotecom, n26, dataiku, doctolib, mirakl |
| smartrecruiters.py | **OK** | 12 | ATS; tokens: DeliveryHero, Wallbox |
| landing_jobs.py | **OK** | 9 | Salary: `gross_salary_low/high`; company from URL slug |
| recruitee.py | **OK** | 10 | ATS; token: holded |
| workable.py | **OK (0 jobs)** | 0 | ATS; tokens: Skyscanner, Factorial, GFT — no current openings; re-verify field names on first real response |
| lever.py | **OK** | 74 | ATS; tokens: qonto, aircall, contentsquare, ledger, swile, pigment, doctrine, agicap, malt |
| ashby.py | **OK** | 651 | ATS; tokens: perk, preply, docplanner, alan, spendesk, pennylane, backmarket, voodoo, sorare, kaizen, ramp |
| adzuna.py | **OK** | 29 | Needs `adzuna.app_id` + `adzuna.app_key`; per-keyword (top 5), 2 pages/country — up to 50 calls/run; limits 25/min, 250/day, 1,000/week, 2,500/month |
| linkedin.py | **OK** | 60 | `/jobs/search/?f_WT=2` server-rendered; `ul.jobs-search__results-list li`; single-page only (`start` param doesn't advance) |

### Best-effort

| Plugin | Status | ~Count | Notes |
|---|---|---|---|
| personio.py | **OK** | 1 | ATS; tokens: fever, preply; XML `<position>` tags |
| france_travail.py | **OK** | 12 | Public website scraper; `li.result[data-id-offre]` on `candidat.francetravail.fr`; 20/keyword; description via `_fetch_description()` |
| themuse.py | **OK** | 49 | Public API; category-based (no keyword search); categories: `["Product Management", "Project Management", "Business Operations", "Management"]` |
| reed.py | **OK** | 431 | `__NEXT_DATA__` scraper; `props.pageProps.searchResults.jobs`; 25/page; full description from detail page `props.pageProps.consolidatedJobDetails.jobDetails.description`; its own fetch (`_fetch_full_description`) does not reuse saved descriptions, so every run loads all detail pages: 842 s on 2026-09-25, close to the 900 s limit |
| findwork.py | **OK** | 378 | Django server-rendered; `div[id^='job-']`; description from the detail page: longest `div.col-12.pr-md-5.pl-md-5` block that does not start with "Keywords" (the generic selectors found one on only 80 of 378 pages, and only a fragment of it). Cold run 391 s (400 detail pages); loads its detail pages inside `fetch()`, so the keep-filter-first change does not apply and a cached list is reused for 24 h |
| usajobs.py | **OK** | 500 | `POST /Search/ExecuteSearch`; US federal remote jobs only; description from `PositionURI` detail page; first run ~370 s (500 detail pages), later runs reuse them |
| job_room_swiss.py | **OK** | 32 | Undocumented public endpoint: `POST https://www.job-room.ch/jobadservice/api/jobAdvertisements/_search`; no key/cookie; fields from `jobContent`; no salary; `posting_language` detected from content (API's own `languageIsoCode` unreliable) |
| weworkremotely.py | **OK** | 81 | RSS — single all-jobs feed; title format "Company: Title"; always remote=True |
| teamtailor.py | **OK** | 3 | ATS JSON Feed; config key `teamtailor.company_slugs`; defaults: schibsted, softonic |
| dailyremote.py | **OK** | 600 | `article.lst-card`; product category; `?page=N`. No description: the detail page's description block is paywalled (placeholder Latin text). Instead each detail page gives skill tags, company size + industry (→ `tags`) and sometimes the company name; stored in `raw_data["detail"]` and reused, so the first run takes ~7 min (600 pages) and later runs seconds. 592 of 600 have skill tags |
| remotefr.py | **OK** | 21 | `li+a[/emploi-teletravail/]`; posting_language=fr |
| jobfluent.py | **OK** | 25 | Barcelona board; `h3.offer-title` "Title at Company"; salary parsed |
| jobgether.py | **OK** | 83 | `div.group` cards; `/offer/[hex]-[slug]` |
| careerjet.py | **RUNS (0 in master)** | 0 | Since 2026-09-26: `locale_code` (config, default `es_ES`; before, none was sent so it answered with UK jobs), `location` = the profile's first non-Remote location, one query per keyword, walked with `offset` (the `page` parameter stops at 10 = 200 jobs; `offset` reaches all of them) until the offset passes `hits`, a call brings no new job or `network.max_pages_per_source` is reached (reported, not silent), a 403 explains the IP whitelist (`docs/api-registrations.md` §7); live-tested 2026-09-26 with one keyword ("administrativa", Barcelona): all 299 hits fetched in 15 calls (44 s), 299 unique, all Barcelona, none without date or description, dated (`date` is RFC 2822, stored as YYYY-MM-DD). Careerjet whitelists the address it sees, which was not the one ipify showed (87.58.86.95 vs 37.222.112.150; the dashboard takes up to 8, separated as the dashboard accepts). `user_ip` is `careerjet.user_ip` or this machine's public IP (the docs ask for the IP of the user; earlier versions sent a fake one), `user_agent` is `careerjet.user_agent` or `scout-job-tool/1.0`. `page_size` and `fragment_size` are documented (the official page names `fragment_size` as the only description parameter, and the description as an "excerpt") but the API ignored them for this key, also with the real IP (retested 2026-09-26) (always 20 jobs per call, snippet ≤ ~200 characters); `description` is the API's snippet (≤ ~200 characters): the job links open a generic opcionempleo.com page, so no detail page is loaded. Earlier:  Runs in every full run (`careerjet.api_key` is set). Returns mostly UK locations, nearly all dropped by the keep filter. Its detail links (`jobviewtrack.com`) returned 404 a week after collection — they may expire. None of its jobs are in `jobs_master.json` |
| infojobs_api.py | **RUNS (0 in master)** | 0 | Two routes. **Official InfoJobs API** (registration of new apps was closed on 2026-09-26, so no credentials exist yet; infojobs.net itself answers a normal browser with HTTP 405 and a human check, so there is no direct-scraping route) when `infojobs.client_id` + `infojobs.client_secret` are set (free to register at developer.infojobs.net): one `GET /api/9/offer` search per profile keyword, every page (50 per page) until one brings no new offer; full description from `GET /api/7/offer/{id}` for kept jobs only, reused when saved; basic auth, a 429 is retried once, a failed page keeps the earlier ones uncached. Field names come from InfoJobs' operation pages and have **not been checked against a live response yet**. **Apify actor** (`solidcode~infojobs-net-scraper`, live-tested 2026-09-26: 3 jobs with a 24-hour window, all dated within it, description included) only when no InfoJobs credentials are set and `use_apify` is on: the profile's `apify_api_key`, else `apify.api_key`; up to 3 keywords per run, one actor run each, filtered by the profile's first non-Remote location as an InfoJobs province (`_PROVINCES`; a city of that province, e.g. Terrassa, is kept as "Terrassa, Barcelona"), published within the last-run window; spends Apify credit ($0.00108 per job on the free plan). Earlier tests returned 10 jobs (Apify); none are in `jobs_master.json` — cause not yet investigated |

### Experimental

| Plugin | Status | ~Count | Notes |
|---|---|---|---|
| indeed_es.py | **OK** | 123 | python-jobspy; `country_indeed="SPAIN"`, `is_remote=True`, `hours_old=72` |
| indeed_fr.py | **OK** | 21 | python-jobspy; `country_indeed="FRANCE"`, same params |
| glassdoor.py | **OK** | 25 | requests+BS4; `li[data-jobid]` cards; `remoteWorkType=1`; `tldp=1` cookie (US locale) |
| jobspresso.py | **OK** | 20 | WP Job Manager; `li.job_listing`; remote=True for all |
| nodesk.py | **OK** | 49 | `li.bt` cards; remote=True for all; salary from "$XK–$YK" text |
| tecnoempleo.py | **OK** | 280 | `/rf-[hex]` hrefs; `span>b` for location; posting_language=es; description from the detail page's schema.org `JobPosting` JSON, else `div.fs--16.text-gray-800` (278 of 280 have one; 2 pages are 404). First run ~230 s, later runs ~90 s (descriptions reused) |
| manfred.py | **OK** | 8 | REST API `/api/v2/public/offers`; `remotePercentage==100` → remote; es lang |
| hellowork.py | **OK** | 145 | `/emploi/metier_product-manager.html`; `aria-label` packs all fields; `?p=N`; 20 pages × 20 = 400 listed (the ceiling is reached, more exist), 145 kept. One detail page per job (~0.6 s each): ~4 min, plus ~1 min to list, so a fresh run sits at the 300 s limit. A connection reset or timeout on a page is retried once, then the earlier pages are kept, uncached |
| pagepersonnel_fr.py | **OK** | 14 | Playwright; `class="job-tile"`; `company_name` empty by design (Michael Page hides hiring companies) |
| collective_work.py | **OK** | 2 | Playwright; `div.job-line`; remote=True when "Télétravail" in card text |
| apec_fr.py | **OK** | 4 | Playwright; `a[href*='/detail-offre/']`; remote=True when "Télétravail" in card text; uses `_APEC_KEYWORDS` |
| fourday_week.py | **OK** | 215 | Public JSON API `/api/jobs?page=N` (25/page, has_more); UUID id; unix `posted` ts; locations array; `is_expired` filter; NEEDS_BROWSER=False (was Playwright); one detail page per job with `DETAIL_DELAY_SECONDS = 1.0` (4dayweek.io answered 429 to fast requests): 215 jobs, 401 s cold, 0 429s |
| dynamite_jobs.py | **OK** | 80 | Playwright; `li.result-item`; `h2[href]` for URL; remote=True for all; E18 probe: 79KB server-side HTML has no job content — JS-rendered, Playwright required |
| lennys_jobs.py | **OK** | 4 | Playwright; links out to original ATS pages (Ashby, Greenhouse, etc.) |
| germantechjobs_de.py | **OK** | 2 | Playwright; LD+JSON ItemList; all filtered (German office) |
| swissdevjobs_ch.py | **OK (0 kept)** | 0 | Playwright; LD+JSON ItemList; all filtered (Swiss office) |
| wellfound.py | **OK** | 39/page | Playwright; `/role/r/product-manager?remote=true&page=N`; `a[href^="/jobs/"]`; 39 pages |
| jobs_ch.py | **OK** | 2 | `data-cy="job-link"` cards; `?term=&page=N`; ~20/page; 437 listed, 2 pass the keep filter (Swiss board); 2 s per run since only kept jobs load a detail page |
| jobup_ch.py | **OK** | 403 | LD+JSON `ItemList` of `JobPosting`; `onlyremote=true`; `identifier.value`=UUID as external_id; `datePosted` is ISO 8601; detail page still needed for real description: cold run 231 s; 59 of 403 detail pages answered 403 (intermittent), so 342 of 401 saved jobs have a description and the rest are tried again on the next run |
| remote_es_list.py | **OK** | 22 | Public JSON API `/api/jobs?page=N`; `article.job-row`; client-side keyword filter; reverted from GitHub README approach (company leads have no job titles — useless as a job feed) |
| talent_com_fr.py | **OK** | 20 | `data-job-id` cards; `[class*="JobCard_title/company/location"]` (class prefix stable, hash suffix may change) |
| kairosds.py | **OK** | 11 | Single-company (Kairós DS); `div.kt-widget4__info`; posting_language=es |
| paradigma_digital.py | **OK** | 14 | Single-company (Paradigma Digital); `div.grid.pd-accordion`; titles may truncate with "…" |
| ageelink.py | **OK** | 63 | Rebuilt 2026-09-25: listing `/offres-emploi?keywords=&page=N` (6 jobs/page, 70 jobs on 12 pages), one detail page per job for contract, work mode, city and description (~200 s per run). 3 jobs are fully remote; most are CDI hybride in Paris. `location` is empty for ~61 of 70 (format varies), and the keep filter lets empty locations through |
| working_nomads.py | **OK** | 58 | Public JSON API `/api/exposed_jobs/`; same ~58 remote jobs whatever the keyword (`?category=` ignored); fields title, company_name, location, tags, description, pub_date; remote=True for all. The site's PM pages are still premium-only, but this API is not |
| licorne_society.py | **DEAD** | — | DNS dead for job search; kept as pointer to active-track source only |

---

## E18 results (2026-09-23)

| Source | Probe result | Action |
|---|---|---|
| fourday_week | 50 HTML cards server-side AND clean public JSON API at `/api/jobs` (25/page, UUID id, unix posted ts, has_more pagination). No auth, no Playwright needed. | UPGRADED: replaced Playwright with JSON API; NEEDS_BROWSER=False |
| dynamite_jobs | Server-side HTML 79KB but zero job content — all jobs are JS-rendered. No JSON API found. Playwright required. | KEPT — NEEDS_BROWSER=True |

---

## Upcoming work

(Nothing pending — all experimental source upgrades complete through E18)

---

## E17 results (2026-09-23)

| Source | Probe result | Action |
|---|---|---|
| jobup_ch | No JSON API (api.jobup.ch DNS dead, /api/v1 404). Found LD+JSON `ItemList` of `JobPosting` embedded in every search page. 20-22 items/page, UUID external_id, ISO datePosted. | UPGRADED: replaced `_parse_card_texts()` HTML parser with LD+JSON extraction; added `onlyremote=true` param; removed `_VACANCY_RE`; kept `_fetch_description()` |
| working_nomads | `/api/exposed_jobs/` returns 200, 58 dev jobs. `?category=` filter broken — all categories return same 58 jobs regardless. PM jobs still gated. | KEPT UNCHANGED (PAYWALL stub) |
| remote_es_list | `remote.es/api/jobs` still works. GitHub repo has only company names + jobs page links — not individual job postings. GitHub approach reverted: company leads with no titles are useless as a job feed. | KEPT UNCHANGED: original `/api/jobs` scraper restored |
| la_french_tech (passive) | Confirmed dead: site has no jobs section | DELETED `src/discovery/sources/passive/la_french_tech.py`; added to dead-sources.md RETIRED table |

---

## Rules for adding or changing sources

- **"0 results, no error" is not proof of "no data"** — suspect a wrong field name before concluding a source is empty. Always check the raw payload.
- **Diff the raw payload against what `normalize()` extracts before trusting a plugin.** Data that exists in `raw_data` but isn't in the output dict is a silent bug.
- **Locale-specific salary parsing breaks regularly.** `_parse_salary_range` handles EU dot-grouping, Swiss apostrophe, French space — expect more locales to need the same fix.
- **Re-probe a source live before trusting any "confirmed dead" note.** Sites come back; blocking patterns change; the note's date matters.
- **"0 kept" can mean the keep filter is working correctly**, not that the source is broken — retest with a broader profile (more keywords/locations) before diagnosing.
