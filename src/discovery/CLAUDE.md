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

## Source tiers

Set `SOURCE_TIER` on every source file. Default `scout search` runs **core + best_effort**.

- **core** — APIs, stable contracts, low breakage risk. Expected to work every run.
- **best_effort** — scrapers/RSS with reasonable stability. Allowed to fail or return 0 often;
  failures are warnings, not errors.
- **experimental** — **off by default**, `--include-experimental` to run. Aggressive anti-bot,
  brittle markup, ToS-restricted, quota-capped, or browser-dependent. Do not rely on these.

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
  no exceptions (added 2026-09-11). Three ways a plugin gets it, in order of preference:
  1. **Already in the raw payload** — most APIs/RSS feeds return it in the list response
     (`description`, `content`, `jobDescription`, etc. — field name varies per source). Extract
     it directly, no extra request.
  2. **One extra field on the same request** — e.g. greenhouse's list endpoint returns full
     `content` for free when called with `?content=true`; no extra HTTP call needed.
  3. **A genuinely separate detail call is required** — the list payload has no description at
     all (most HTML scrapers, smartrecruiters). Use `self._fetch_description(url)` (generic
     detail-page scrape via common CSS selectors) or a source-specific detail-endpoint call
     (see smartrecruiters.py for the JSON-API pattern). This adds one request per kept job —
     slower runs and higher load on scraped sites; acceptable given the alternative is no
     description at all, but worth knowing before increasing `max_pages_per_source`.
  Use `self._clean_description(html_or_text)` to strip HTML down to plain text before storing.
  `null` only if the detail fetch itself fails (soft-fail, matches per-source failure rules).
- Use `self._parse_salary_range(text)` to extract `(min, max, currency)` from a free-text salary
  string (handles `$70,000 - $90,000`, `€40K-€60K`, etc.) — added 2026-09-11 after finding several
  plugins silently dropped salary that was present as unstructured text in the raw payload.
- **Before shipping a new plugin or touching an existing one's `normalize()`, diff every key in
  the raw payload against what's actually being extracted.** Several plugins had real bugs where
  data was already in `raw_data` (or even already read into a local variable for language/remote
  detection) but never written to the output dict — e.g. jobicy read `jobSalaryMin` when the API
  field is `salaryMin` (silently dropped salary on every job), ashby read `locationName`/
  `publishedDate` when the real fields are `location`/`publishedAt`, and personio's `fetch()`
  actively deleted the description field before `normalize()` ever saw it. `raw_data` preserves
  everything regardless, but normalized fields should reflect everything the source actually
  offers, not just what the first version of the plugin happened to wire up.
- `compute_dedup_hash(title, key)` → `SHA256(_norm(title) + "|" + key)` where:
  - `_norm` = lowercase + strip punctuation + collapse whitespace.
    No location-suffix stripping — `location` is a dedicated normalized field; stripping it
    from the title would cause `"Product Manager - AI"` and `"Product Manager - Growth"` to
    collide on the same hash and one would be silently dropped as a duplicate.
  - `key` = `company_domain` if known, else `_norm(company_name)`
  - if the source exposes a stable posting id, append `"|" + SOURCE_NAME + ":" + external_id`
    so two genuinely different postings can never collide on a null domain + shared title.

## TLS verification — re-enabled 2026-09-15

Every plugin used to call `urllib3.disable_warnings(...)` and pass `verify=False` to `requests`.
It was never a deliberate security decision — it accumulated plugin-by-plugin after requests
failed with a certificate error in an earlier dev environment. Re-investigated 2026-09-15: every
actual hostname referenced by a plugin was tested with real cert verification (`requests` default,
`verify` unset) and **zero failed** — only unrelated connection timeouts on a few already-flaky
scrapers. Whatever caused the original cert error (proxy state, a stale local CA bundle) no longer
reproduces on this laptop. `verify=False` and the matching `urllib3.disable_warnings()` calls were
removed from all 43 call sites (42 plugins + `base.py:_fetch_description`) and the plugins re-run
live to confirm nothing broke.
**If a future run hits SSL errors across ALL sources simultaneously**, it is a machine-level
corporate-proxy issue (proxy intercepts TLS and re-signs with a company CA not in certifi's bundle).
Fix: `pip install python-certifi-win32` — already in `requirements.txt`. Confirmed on ALPEGA
corporate network 2026-09-16.
**If a future run hits an SSL error on a specific host only**, fix it per-plugin (proxy/CA issue
on that machine) — do not reintroduce a blanket `verify=False`, and don't assume it means the same
issue is back everywhere.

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

- Cache path: `cache/passive/<source_name>_<YYYY-MM-DD>.json`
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
| `contact_name` | france_travail (`contact.nom`), usajobs (`AgencyContact[0].ContactName`, unverified field name) | `null` for all other sources — no tested source exposes a named recruiter in listing-page data. |
| `contact_phone` | france_travail (`contact.telephone`), job_room_swiss (`jobContent.applyChannel.phoneNumber`), usajobs (`AgencyContact[0].ContactPhone`, unverified field name) | `null` for all other sources. |

E2 sources: adzuna, france_travail, reed, findwork, usajobs, and job_room_swiss are now verified live (2026-09-14/15). infojobs_api remains SKIPPED (no credential-free path found yet). Field mappings for the verified sources are confirmed against real responses.

## deduplicator.py

- Checks `dedup_hash` against the `jobs` table UNIQUE constraint.
- On collision: skip silently + increment counter.
- Print total skipped at end: "X duplicates skipped across all sources."
- Dedup is cross-source and cross-run — checks full DB, not just current run.

---

## Per-source status — reference appendix

**30 sources permanently retired — plugin files deleted** (29 on 2026-09-11, `tietalent.py` added
2026-09-13 after its active-track lead was confirmed a dead end too). Each was re-confirmed dead
for job search *and* checked (and rejected) as a possible active-track company/contact source
before deletion. Full list + reasons → `docs/dead-sources.md` ("RETIRED" section). **Do not
recreate any of these without a new, specific reason to believe the underlying site changed** —
the historical per-batch notes below still describe the investigation trail but the plugin files
themselves no longer exist: wttj, jobtic_ch, joinup_ch, jobteaser, lesjeudis, meteojob,
regionsjob, jobijoba_fr, jobrapido_fr, scrum_league, frenchproduit, cadremploi, hibyrd, wefiit,
millenials_io, lehibou, cremedelacreme, shakers, women_in_product, agile_france, chooseyourboss,
getpro, robert_walters_fr, aravati, urban_linker, comet, talroo, reforge_jobs,
product_led_alliance, tietalent.

`la_french_tech.py` and `licorne_society.py` are kept (files still present, still dead for job
search) because each pointed to a *different, still-accessible* resource that turned into a real
active-track source — see `src/discovery/sources/active/CLAUDE.md` and `docs/dead-sources.md`
§ "Resolved".

### E1 plugins (built as of 2026-09-07)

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
| landing_jobs.py | core | **OK** | ~11 | API returns plain list (not dict); company from URL slug; salary: `gross_salary_low/high` |
| recruitee.py | core | **OK** | ~9 | ATS pattern — token: holded (Barcelona HR SaaS) |
| workable.py | core | **OK (0 jobs)** | 0 | ATS pattern, POST to v3 API — tokens Skyscanner/Factorial/GFT valid, no current openings. Field mapping (workplace/telecommuting/shortlink/etc.) written against documented schema 2026-09-11 but never seen a live non-empty response — re-verify field names the first time a token returns real jobs |
| careerjet.py | best_effort | **SKIPPED** (needs api_key) | `careerjet.api_key` | v4 API (legacy `public.api.careerjet.net` dead). Register free at careerjet.com/partners/api — instant, no approval, 1000 req/h. Basic auth: `base64(api_key + ":")`. 70+ countries. |
| personio.py | best_effort | **OK** | 1 | Tokens: fever, preply; XML uses `<position>` tags, `.com` domain first |
| lever.py | core | **OK** | 19 | Tokens: qonto, aircall, contentsquare, ledger, swile, pigment, doctrine, agicap, malt |
| ashby.py | core | **OK (604)** — see 2026-09-11 fix below | 0 (stale) → 604 | Tokens: perk, preply, docplanner, alan, spendesk, pennylane, backmarket, voodoo, sorare, kaizen, ramp |
| working_nomads.py | experimental | **PAYWALL** | — | E11 — PM category behind premium subscription; returns [] immediately |

### E2 plugins — built 2026-09-07 (8 sources)

E2 = originally free-API-key-gated (name kept for history). Since 2026-09-14, adzuna keeps its
real key requirement but france_travail/reed/findwork/usajobs were rebuilt as public
scraper/internal-endpoint sources needing no credentials at all — see the per-plugin notes below
and the fuller entries further down this file. All live in `sources/passive/`. Output:
`data/jobs_YYYY-MM-DD.json`.

| Plugin file | Tier | Status | Key(s) needed | Notes |
|---|---|---|---|---|
| adzuna.py | core | **OK (206)** | `adzuna.app_id` + `adzuna.app_key` | Multi-country; per-keyword iteration (top 5, 2 pages max); 1,000 calls/month; salary not currency-tagged |
| france_travail.py | best_effort (was core) | **OK (12) — see full entry below** | none — public website scraper (2026-09-14) | Replaced OAuth2; `li.result[data-id-offre]` cards; 20 results/keyword, JS-gated pagination; downgraded from `core` since it's now a scraper, not a stable API |
| themuse.py | best_effort | **OK (15)** | none — public API | Category-based (no keyword search); no salary; `page_count` pagination. `_CATEGORIES` updated 2026-09-14 to confirmed working set: `["Product Management", "Project Management", "Business Operations", "Management"]` (2 original names returned 0 results). |
| reed.py | best_effort | **OK (326) — see full entry below** | none — public `__NEXT_DATA__` scraper (2026-09-14) | Replaced Official API; full description via one detail-page fetch per kept job (2026-09-15, was snippet-only) |
| findwork.py | best_effort | **OK (242)** | none — public HTML scraper (2026-09-14) | Remote-focused global; Django server-rendered; `div[id^='job-']` cards; `?search=<kw>&page=N`; description from detail pages |
| infojobs_api.py | best_effort | **SKIPPED** (no credential-free path) | `apify.api_key` | Spain's largest; client-side rendered — REST APIs `/api/7/offer` and `/api/9/offer` return 404/401. No public endpoint found. Apify actor `nomad-agent~infojobs-scraper` kept as fallback (120s actor timeout). |
| usajobs.py | best_effort | **OK (125)** | none — internal POST endpoint (2026-09-14) | US federal only; `POST /Search/ExecuteSearch` JSON; no key/cookie; `Remote: True`; full description fetched from `PositionURI` detail page via `_fetch_description()` (2026-09-16) |
| job_room_swiss.py | best_effort | **OK (5) — see full entry below** | none — public JSON endpoint (2026-09-15) | Official API requires SECO approval; rebuilt against the SPA's own undocumented public `POST /jobadservice/api/jobAdvertisements/_search`; no salary |

### E3 plugins — built + tested 2026-09-08 (5 sources; 1 deleted)

E3 = RSS feeds + one new ATS pattern (TeamTailor). No API keys required.

| Plugin file | Tier | Status | Kind | Notes |
|---|---|---|---|---|
| weworkremotely.py | best_effort | **OK (91)** | RSS | Single all-jobs feed (category feeds all return 301); title format "Company: Title"; always remote=True |
| teamtailor.py | best_effort | **OK (3+)** | ATS | JSON Feed format (not JSON:API); default slugs: schibsted, softonic; config key `teamtailor.company_slugs` |
| jobspresso.py | experimental | **OK (20)** | HTML | WP Job Manager scraper; RSS dead + REST API unreachable from client; 20 jobs first-page (AJAX "load more" requires JS); remote=True for all (remote-only board) |
| nodesk.py | experimental | **OK (49)** | HTML | BeautifulSoup on li.bt job cards; 49 in server HTML (more loaded via Supabase JS); remote=True for all; salary parsed from "$XK–$YK" text |
| tecnoempleo.py | experimental | **OK (57)** | HTML | BeautifulSoup on hrefs matching /rf-[hex]; 30/page, ?pagina=N; location from span>b; remote=True when "remoto"/"teletrabajo" in location; posting_language=es |
| ~~france_travail_rss.py~~ | — | **DELETED** | RSS | Redundant — france_travail.py (E2) already returns FT's own vacancies as employer via their job board API |

### E4 plugins — built + tested 2026-09-08 (HTML scrapers)

E4 = BeautifulSoup + lxml. No API keys required. Includes E3 carry-overs (rewritten).

| Plugin file | Tier | Status | Notes |
|---|---|---|---|
| jobspresso.py | experimental | **OK (20)** | Rewritten from dead RSS → WP Job Manager HTML scraper; remote=True for all |
| nodesk.py | experimental | **OK (49)** | Rewritten from dead RSS → BeautifulSoup li.bt selector; remote=True for all |
| tecnoempleo.py | experimental | **OK (57)** | Rewritten from dead RSS → BeautifulSoup /rf-[hex] selector; posting_language=es |
| dailyremote.py | best_effort | **OK (150)** | article.lst-card; product jobs category; remote=True for all; ?page=N |
| remotefr.py | best_effort | **OK (22)** | French remote board; li+a[/emploi-teletravail/]; 22 on first page; posting_language=fr |
| jobfluent.py | best_effort | **OK (25)** | Barcelona board; h3.offer-title "Title at Company"; salary parsed; location=Barcelona |
| jobgether.py | best_effort | **OK (107)** | Global remote; div.group cards; /offer/[hex]-[slug]; location excludes last role tag |
| kairosds.py | experimental | **OK (10)** | Single-company (Kairós DS); section#jobs-*; div.kt-widget4__info cards; requires card!=None guard; posting_language=es |
| paradigma_digital.py | experimental | **OK (14)** | Single-company (Paradigma Digital); div.grid.pd-accordion links; titles may be truncated with "…"; posting_language=es |
| dynamite_jobs.py | experimental | **OK (80)** | E11 — Playwright; li.result-item cards; h2[href] for job URL; all remote=True; 16/page × 5 pages |
| germantechjobs_de.py | experimental | **OK (26 raw / 0 kept)** | E11 — Playwright; LD+JSON ItemList; URL /jobs/all/all; de lang; all filtered (German office) |
| swissdevjobs_ch.py | experimental | **OK (28 raw / 0 kept)** | E11 — Playwright; LD+JSON ItemList; URL /jobs; all filtered (Swiss office) |
| manfred.py | experimental | **OK (9)** | E11 — REST API /api/v2/public/offers; no browser needed; remotePercentage==100 → remote; es lang; 18 raw |
| fourday_week.py | experimental | **OK (52)** | E11 — Playwright; div[data-testid='job-card']; company from href slug; all remote=True |

### E4 cont. — Priority 3–6 plugins — 2026-09-08

| Plugin file | Tier | Status | Notes |
|---|---|---|---|
| apec_fr.py | experimental | **OK (4 remote)** | Playwright; `a[href*='/detail-offre/']`; texts[0]=company, texts[1]=title; salary/date parsed from text fragments; `remote=True` when "Télétravail" in card text |
| hellowork.py | experimental | **OK (built 2026-09-11)** — was NEEDS_BROWSER | Wrong URL was used before (`/emploi/` search page instead of `/emploi/metier_product-manager.html`); correct URL is server-rendered, no browser needed, 20 results/page via `?p=N`. Each card's `aria-label` packs title/location/company/contract/salary/worktime/remote into one French sentence — parsed by splitting on ", " and matching keyword prefixes. 14/14 kept in test run. |

**Other still-live experimental sources, current status:**
- `pagepersonnel_fr.py` — **OK (26/26 kept)**, fixed 2026-09-11 (was silently broken: salary regex matched wrong character). `company_name` empty by design — Michael Page doesn't disclose hiring companies.
- `collective_work.py` — **OK (23/29 kept)**, Playwright, `div.job-line` cards, `remote=True` when "Télétravail" in card text.
- `ageelink.py` — **SKIP, working as designed** — fetches fine (6 links) but all French in-person/hybrid roles; correctly dropped by the keep filter every run, not a bug.
- `licorne_society.py` — dead for job search (see `docs/dead-sources.md`), kept as a possible active-track lead (its root site has public startup lists).

**P6 — High-risk — E8 results (2026-09-08):**

| Plugin | Status | Notes |
|---|---|---|
| jobs_ch.py | **OK (scraper built)** | Server-rendered HTML; `data-cy="job-link"` selector; `?term=&page=N`; ~20/page; fields: title, company, location, date (relative). No public API — robots.txt blocks `/api/`. Tested: 2 remote results from page 1. |
| wellfound.py | **NEEDS_BROWSER — not yet implemented** | No public API. Cloudflare + JS challenge. Requires Playwright + stealth mode. Login needed for full results. |

**P6 — E9 results (2026-09-08):**

| Plugin | Status | Notes |
|---|---|---|
| jobup_ch.py | **OK (scraper built)** | Identical HTML structure to jobs.ch (same JobCloud parent): `data-cy="job-link"`, UUID `/en/jobs/detail/{uuid}/`, same text fragment sequence. Reused `_parse_card_texts` logic. 107 records fetched in test. Keep filter drops non-remote Swiss jobs not in profile locations. |
| remote_es_list.py | **OK (API plugin built)** | Public JSON API at `/api/jobs?page=N` returns `{html, page, hasMore, total}`. HTML contains `<article class="job-row">` with `h3>a` (title), `.company`, `.chip-green` (remote), `.posted` (date). Client-side keyword filter applied since API has no search param. ~12/page. |
| talent_com_fr.py | **OK (scraper built)** | Server-rendered, 20 cards per page via `data-job-id`. CSS selectors `[class*="JobCard_title"]` / `[class*="JobCard_company"]` / `[class*="JobCard_location"]` (class prefixes stable; hash suffixes may change on redeploys). No server-side pagination — all tested params return same first page. |
| lennys_jobs.py | **FIXED 2026-09-11** — see round 4 note below | Was NEEDS_BROWSER/DNS-dead; site came back online and was rebuilt — see status table above |
| indeed_es.py | **OK (39 records) — rebuilt 2026-09-18** | Replaced Playwright with python-jobspy; NEEDS_BROWSER=False; 39 records in test. |
| indeed_fr.py | **OK (19 records) — rebuilt 2026-09-18** | Replaced Playwright with python-jobspy; NEEDS_BROWSER=False; 19 records in test. |
| glassdoor.py | **OK (19 records) — rebuilt 2026-09-18** | Replaced Playwright with plain requests + BeautifulSoup; NEEDS_BROWSER=False; server-rendered HTML returns same `li[data-jobid]` cards; `tldp=1` cookie for US locale. |
| wellfound.py | **NEEDS_BROWSER — built 2026-09-14** | Role search `/role/r/product-manager?remote=true&page=N`; `domcontentloaded` + wait_for `a[href^="/jobs/"]`; 5-level parent traversal for company (`h2` in `startup-header`); 3-level for job card (spans: type, salary, location, date). 40 records/page, 39 pages. |

**E14 results (2026-09-14):**

| Plugin | Status | Notes |
|---|---|---|
| linkedin.py | **OK (60 records)** | Guest API `/jobs-guest/jobs/api/seeMoreJobPostings/` is dead (404) as of 2026-09-14. Uses `/jobs/search/?f_WT=2` (server-rendered) instead. `ul.jobs-search__results-list li` cards; job ID from `data-entity-urn`; 60 cards per page; `start` param does not advance results — single-page fetch only. Description was assumed unavailable (detail pages "login-gated") — **fixed 2026-09-15:** `/jobs/view/{id}/` is actually guest-viewable (no login redirect, verified live), full body at `div.description__text`; now fetched via the generic `_fetch_description()`, one extra request per kept job. |

**E15 results (2026-09-14) — credential-free conversion:**

| Plugin | Status | Notes |
|---|---|---|
| themuse.py | **OK (15 records)** | Fix only: updated `_CATEGORIES` from 4 names (2 returned 0 results) to confirmed working set: `["Product Management", "Project Management", "Business Operations", "Management"]`. Fetch/normalize unchanged. |
| france_travail.py | **OK (12 records)** | Replaced OAuth2 with public website scraper. `li.result[data-id-offre]` cards on `candidat.francetravail.fr/offres/recherche`. 20 results/keyword, no server-side pagination (JS-gated). Detail pages fetched per job for full description via `_fetch_description()` (selector `[class*='description' i]`). Downgraded from `core` → `best_effort`. |
| reed.py | **OK (326 records)** | Replaced Official API with `__NEXT_DATA__` scraper. Jobs at `props.pageProps.searchResults.jobs[].jobDetail`. 25/page, `pageno` param works. Slug built from keyword: `"product manager"` → `/jobs/product-manager-jobs`. Description was `jobDescriptionSnippet` (snippet, not full body) — **fixed 2026-09-15:** the job's own detail page is a Next.js page too, with the full HTML body at `props.pageProps.consolidatedJobDetails.jobDetails.description`; one extra request per kept job, falls back to the snippet on failure. Remote=True for all (search filtered to `?remote=true`). |
| infojobs_api.py | **SKIPPED** | Client-side rendered (JS-loaded data). REST APIs (`/api/7/offer`, `/api/9/offer`) return 404 or 401. No public endpoint found without credentials. Apify code path kept as fallback. |
| job_room_swiss.py | **SKIPPED (superseded 2026-09-15, see below)** | Angular SPA (6KB shell + JS bundles). All REST endpoint candidates returned 404 or Angular shell HTML. No HTTPS API URLs found in the 204KB main JS bundle. Apify code path kept as fallback. |

**job_room_swiss.py — un-SKIPPED 2026-09-15:** the earlier investigation only inspected the
Angular SPA's static JS bundles for endpoint URLs and found none. Intercepting the page's actual
network traffic with Playwright (one-time research to find the URL, not a runtime dependency)
revealed the SPA calls a fully public, unauthenticated endpoint the static-bundle search missed:
`POST https://www.job-room.ch/jobadservice/api/jobAdvertisements/_search?page=N&size=M&sort=date_desc`
with a plain JSON body (`keywords`, `workloadPercentageMin/Max`, `onlineSince`, etc.) — no key, no
cookie. Rebuilt as a plain `requests`-based plugin (no Apify, no browser at runtime): iterates
profile keywords, paginates via `X-Total-Count`/page size, dedupes by `jobAdvertisement.id`.
Fields: title/description come from `jobContent.jobDescriptions[]` (HTML `<em>` highlight tags and
markdown escapes stripped); company from `jobContent.company`; location from `jobContent.location`
(city + canton); `apply_url`/`contact_email`/`contact_phone` from `jobContent.applyChannel`; no
salary field exists in the response. `posting_language` is detected from content rather than
trusted from the API's own `languageIsoCode`, which was observed mismatching the actual text (e.g.
tagged `de` on an English posting) and can be `de`/`it` — values this project's `_detect_language`
doesn't produce. Tested live: 5 kept (Geneva + remote) from a `["product manager"]` keyword search.

### E16–E18 planned — research findings (2026-09-18)

Research session 2026-09-18 audited all 28 experimental sources for lighter alternatives.
Full session briefs → `docs/session-prompts/e16-session-prompt.md` through `e18-session-prompt.md`.

**python-jobspy (E16):** `pip install python-jobspy` (speedyapply/JobSpy, 4.3k ★) replaced the
Playwright dependency for `indeed_fr.py` and `indeed_es.py`. `glassdoor.py` was also rebuilt
without Playwright, but using plain `requests` + BeautifulSoup (JobSpy returned HTTP 400 on all
Glassdoor params — upstream bug in 1.1.82). All three are now `NEEDS_BROWSER=False`. `linkedin.py`
intentionally excluded — JobSpy covers it but LinkedIn enforcement is tightening; treat as a
separate decision. **See E16 results section below.**

**Lightweight API/data upgrades (E17):**
- `jobup_ch.py` — undocumented JSON API confirmed (Apify describes it as "lightweight JSON API,
  no browser, cheap and fast"); HTML scraper can be replaced with direct API calls
- `working_nomads.py` — public API at `workingnomads.com/api/exposed_jobs/` (no auth); the
  paywall is a web-UI category filter; whether the PM category is gated at API level is untested
- `remote_es_list.py` — `remote.es` is a GitHub Pages frontend of `github.com/remote-es/remotes`
  (2.7k ★); fetch raw YAML/JSON from the repo directly instead of scraping HTML
- `la_french_tech.py` (passive) — confirmed dead (site has no jobs section as of 2026-09-18);
  scheduled for deletion in E17; do NOT confuse with the active-track source

**Playwright reduction test (E18):** `fourday_week.py` and `dynamite_jobs.py` use Playwright.
Apify notes on fourday_week say it "reads public feeds directly without API key or login" —
suggests plain HTTP may work. Both to be probed without browser in E18.

**No better option found for:** wellfound, pagepersonnel_fr, collective_work, apec_fr (Playwright
required, no public API), and tecnoempleo, talent_com_fr, nodesk, hellowork, jobs_ch (HTML
scraping only, no API exists). kairosds and paradigma_digital are single-company pages.
Note: indeed_es, indeed_fr, glassdoor were all resolved (see E16 results).

### E16 results (2026-09-18) — python-jobspy replacements

`python-jobspy==1.1.82` probed against all three Playwright targets. `pandas==3.0.5` added as
dependency (already present in the environment). Version conflicts with numpy/pandas/regex are
display-only — functional tests pass.

| Plugin | Status | Notes |
|---|---|---|
| indeed_es.py | **OK (39 records)** | JobSpy, NEEDS_BROWSER=False; `country_indeed="SPAIN"`, `is_remote=True`, `hours_old=72` |
| indeed_fr.py | **OK (19 records)** | JobSpy, NEEDS_BROWSER=False; `country_indeed="FRANCE"`, same params |
| glassdoor.py | **OK (19 records)** | JobSpy HTTP 400 on all params → tried plain requests + BeautifulSoup instead; NEEDS_BROWSER=False; `li[data-jobid]` cards parse identically from server-rendered HTML; `tldp=1` cookie for US locale |

---

## Lessons learned (extracted from full session history, archived 2026-09-12)

Full narrative → `docs/source-research/plugin-history-archive.md`. The durable takeaways:

- **"0 results, no error" is never proof of "no data."** ashby.py read the wrong top-level API
  key (`jobPostings` vs. real `jobs`) and silently returned empty for its entire lifetime; wttj's
  Algolia workaround looked plausible but needed a manually-extracted key that goes stale on every
  deploy. Always suspect a wrong field/key name before concluding a source is genuinely empty.
- **Diff the raw payload against what `normalize()` actually extracts before trusting a plugin.**
  Several plugins had data sitting in `raw_data` (even already read into a local variable) that
  never made it into the output dict — e.g. jobicy's `jobSalaryMin` vs. real `salaryMin`.
- **Locale-specific thousands-separator bugs recur.** `_parse_salary_range` needed fixes for
  German dot-grouping, Swiss apostrophe-grouping, and French space-grouping (including the
  narrow-no-break-space variant) — assume more locales will need the same treatment.
- **Re-probe a source live before trusting an old "confirmed dead" note.** Sites come back online
  (lennys_jobs), get secretly fixed without the status table being updated (pagepersonnel_fr), or
  get newly blocked after previously working (jobteaser). A stale note is indistinguishable from a
  current one without an actual request.
- **A "0 kept" result can mean the keep filter is working correctly, not that a source is broken**
  — always retest with a broader profile (more keywords/locations) before concluding a source is
  dead, to separate "genuinely empty" from "my test profile was too narrow."
- **Prefer `Edit`/`Read` over one-off `python -c` string rewrites for source files**, especially
  when fighting an encoding issue — a `python -c` one-liner meant to fix a curly-apostrophe
  mismatch introduced literal backspace control bytes in place of a regex `\b`, because a single
  backslash before `b` in a non-raw Python string is an escape sequence.

---
