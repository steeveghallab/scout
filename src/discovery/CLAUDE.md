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
- `normalize()` must extract: `title, url, location, remote, salary_min, salary_max, salary_currency, posting_language, date_posted`.
- `compute_dedup_hash(title, key)` → `SHA256(_norm(title) + "|" + key)` where:
  - `_norm` = lowercase + strip punctuation + collapse whitespace + strip trailing city/region suffix
  - `key` = `company_domain` if known, else `_norm(company_name)`
  - if the source exposes a stable posting id, append `"|" + SOURCE_NAME + ":" + external_id`
    so two genuinely different postings can never collide on a null domain + shared title.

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
| `apply_url` | lever (`applyUrl`), recruitee (`careers_apply_url`) | Direct application form URL — distinct from `url` (the job posting). `null` for all other sources. |
| `contact_email` | recruitee (`mailbox_email`) | Recruiter / HR inbox / ATS mailbox email. `null` for all other sources. |
| `contact_name` | none currently | No tested source exposes a named recruiter in listing-page data. |
| `contact_phone` | none currently | No tested source exposes a phone number in listing-page data. |

E2 sources (adzuna, france_travail, reed, findwork, infojobs_api, usajobs, job_room_swiss) have `apply_url` and `contact_email` set to `null` with a `# TODO: verify when API key available` comment — update after testing with real keys.

## deduplicator.py

- Checks `dedup_hash` against the `jobs` table UNIQUE constraint.
- On collision: skip silently + increment counter.
- Print total skipped at end: "X duplicates skipped across all sources."
- Dedup is cross-source and cross-run — checks full DB, not just current run.

---

## Per-source status — reference appendix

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
| landing_jobs.py | best_effort | **OK** | ~11 | API returns plain list (not dict); company from URL slug; salary: `gross_salary_low/high` |
| recruitee.py | best_effort | **OK** | ~9 | ATS pattern — token: holded (Barcelona HR SaaS) |
| workable.py | best_effort | **OK (0 jobs)** | 0 | ATS pattern, POST to v3 API — tokens Skyscanner/Factorial/GFT valid, no current openings |
| careerjet.py | best_effort | **SKIPPED** | — | Needs free `affid` — register at careerjet.com/partners/ |
| personio.py | best_effort | **OK** | 1 | Tokens: fever, preply; XML uses `<position>` tags, `.com` domain first |
| lever.py | core | **OK** | 19 | Tokens: qonto, aircall, contentsquare, ledger, swile, pigment, doctrine, agicap, malt |
| ashby.py | core | **OK (0 jobs)** | 0 | Tokens: perk, preply, docplanner, alan, spendesk, pennylane, backmarket, voodoo, sorare, kaizen |
| wttj.py | experimental | **DEAD** | — | E11 — WTTJ replaced public job search with profile-matching funnel in 2026; anonymous browsing removed; confirmed 2026-09-09 |
| working_nomads.py | experimental | **PAYWALL** | — | E11 — PM category behind premium subscription; returns [] immediately |

### E2 plugins — built 2026-09-07 (8 sources)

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
| jobtic_ch.py | experimental | **DEAD** | E11 — headless detection; renders "JavaScript required" even with Playwright; confirmed 2026-09-09 |
| manfred.py | experimental | **OK (9)** | E11 — REST API /api/v2/public/offers; no browser needed; remotePercentage==100 → remote; es lang; 18 raw |
| shakers.py | experimental | **DEAD** | E11 — shakers.com is now a Virginia restaurant; Spanish freelance platform gone |
| fourday_week.py | experimental | **OK (52)** | E11 — Playwright; div[data-testid='job-card']; company from href slug; all remote=True |
| joinup_ch.py | experimental | **DEAD** | E11 — domain returns 404 on all URLs including homepage |

### E4 cont. — Priority 3–6 plugins — 2026-09-08

| Plugin file | Tier | Status | Notes |
|---|---|---|---|
| jobteaser.py | best_effort | **OK (22/page)** | Graduate board; li cards; a.get_text=title; texts[0]=company; skip "il y a"/"Candidature simplifiée"; ?locale=fr&page=N |
| apec_fr.py | experimental | **NEEDS_BROWSER** | Job results JS-rendered; only nav links in server HTML; probe 2026-09-08 |
| cadremploi.py | experimental | **NEEDS_BROWSER** | Search results JS-rendered; homepage shows 3 detail_offre links only; probe 2026-09-08 |
| hellowork.py | experimental | **NEEDS_BROWSER** | 606KB page, 0 job links in server HTML; probe 2026-09-08 |
| lesjeudis.py | experimental | **NEEDS_BROWSER** | 198KB page, 0 job links; probe 2026-09-08 |
| meteojob.py | experimental | **NEEDS_BROWSER** | 531KB page, 0 job links; probe 2026-09-08 |
| regionsjob.py | experimental | **NEEDS_BROWSER** | 276KB, only category links in server HTML; probe 2026-09-08 |
| chooseyourboss.py | experimental | **NEEDS_BROWSER** | 60KB, only filter links; probe 2026-09-08 |
| jobijoba_fr.py | experimental | **NEEDS_BROWSER** | 109KB, only category links; probe 2026-09-08 |
| jobrapido_fr.py | experimental | **NEEDS_BROWSER** | 356KB, 0 job links; probe 2026-09-08 |

**P4 — French agencies/freelance (all NEEDS_BROWSER, probe 2026-09-08):** licorne_society (connection error), wefiit (404), urban_linker (connection error), aravati (404), ageelink (JS listings), millenials_io (404), hibyrd (connection error), robert_walters_fr (404 on listing URL), pagepersonnel_fr (200 but 0 job links in HTML), getpro (connection error), comet (job page 404), lehibou (404), collective_work (Next.js SPA 793KB), cremedelacreme (404).

**P5 — Community boards (probed 2026-09-08, E7):**
- NEEDS_BROWSER (confirmed): scrum_league (AWS WAF bot-challenge, HTTP 202), frenchproduit (SPA, /jobs/ HTTP 404 server-side), women_in_product (React SPA shell, likely member-gated)
- SKIPPED — not a job board or site gone: agile_france (domain for sale, Dovendi), la_french_tech (jobs.lafrenchtech.com DNS dead; main site is French govt org, no board), product_led_alliance (/jobs HTTP 404), reforge_jobs (/jobs → /not-found HTTP 404), talroo (B2B employer ad platform for frontline workers, not browsable)

**P6 — High-risk — E8 results (2026-09-08):**

| Plugin | Status | Notes |
|---|---|---|
| jobs_ch.py | **OK (scraper built)** | Server-rendered HTML; `data-cy="job-link"` selector; `?term=&page=N`; ~20/page; fields: title, company, location, date (relative). No public API — robots.txt blocks `/api/`. Tested: 2 remote results from page 1. |
| tietalent.py | **NEEDS_BROWSER** | Candidate job listings require account login; no public access. Platform pivoted heavily to B2B data intelligence. No public API. |
| wellfound.py | **NEEDS_BROWSER** | No public API (confirmed 2026). Official API dead since 2023. Strong Cloudflare anti-bot. Do NOT scrape — ToS risk. |

**P6 — E9 results (2026-09-08):**

| Plugin | Status | Notes |
|---|---|---|
| jobup_ch.py | **OK (scraper built)** | Identical HTML structure to jobs.ch (same JobCloud parent): `data-cy="job-link"`, UUID `/en/jobs/detail/{uuid}/`, same text fragment sequence. Reused `_parse_card_texts` logic. 107 records fetched in test. Keep filter drops non-remote Swiss jobs not in profile locations. |
| remote_es_list.py | **OK (API plugin built)** | Public JSON API at `/api/jobs?page=N` returns `{html, page, hasMore, total}`. HTML contains `<article class="job-row">` with `h3>a` (title), `.company`, `.chip-green` (remote), `.posted` (date). Client-side keyword filter applied since API has no search param. ~12/page. |
| talent_com_fr.py | **OK (scraper built)** | Server-rendered, 20 cards per page via `data-job-id`. CSS selectors `[class*="JobCard_title"]` / `[class*="JobCard_company"]` / `[class*="JobCard_location"]` (class prefixes stable; hash suffixes may change on redeploys). No server-side pagination — all tested params return same first page. |
| lennys_jobs.py | **NEEDS_BROWSER** | SPA: `__NEXT_DATA__` has only `{partner, _clerkSatellite, heroLogos}`, no job data. Only 2 links on the page. Jobs loaded client-side after hydration. |
| indeed_es.py | **NEEDS_BROWSER + ToS risk** | Publisher API returns 403. No public API. Anti-bot. ToS prohibits automated access. Do NOT scrape. |
| indeed_fr.py | **NEEDS_BROWSER + ToS risk** | Same as indeed_es. |
| glassdoor.py | **NEEDS_BROWSER + ToS risk** | Developer API dead (404). Internal search uses auth-gated GraphQL. ToS prohibits scraping. Do NOT scrape. |

---

### E12 — completed 2026-09-10 (probe + kill + 2 builds)

**Goal**: probe remaining 15 viable NEEDS_BROWSER stubs; build working ones; kill confirmed dead.

#### Built in E12

| Plugin | Tier | Status | Notes |
|---|---|---|---|
| apec_fr.py | experimental | **OK (4 remote)** | Playwright; `a[href*='/detail-offre/']`; texts[0]=company, texts[1]=title; salary/date parsed from text fragments; uses `_APEC_KEYWORDS=["Scrum Master","Agile Coach",...]` (profile keywords hit industrial jobs); `remote=True` when "Télétravail" in card text |
| collective_work.py | experimental | **OK (2 remote)** | Playwright; `div.job-line` cards (Chakra UI); remote=True when "Télétravail" in card text; city extracted from "X, France" pattern; no URL param for remote filter (JS-only filter) |
| ageelink.py | experimental | **SKIP** | fetch works (6 CDI links), but all French in-person/hybrid — no remote filter on listing page; fails keep filter every run (E12 2026-09-10) |

#### Killed in E12 — confirmed dead

| Plugin | Final status | Reason |
|---|---|---|
| hellowork.py | **SKIP — URL FIX PENDING** | Used wrong URL; correct URL is `/fr-fr/emploi/metier_product-manager.html` (650+ jobs); fix in E13 |
| lesjeudis.py | **SKIP — DEAD** | Login wall — all job listings require account |
| meteojob.py | **SKIP — RETRY E13** | Cookie wall blocked; approach: dismiss consent in Playwright first |
| regionsjob.py | **SKIP — DEAD** | Acquired by HelloWork; all URLs redirect; covered by HelloWork fix |
| chooseyourboss.py | **SKIP — DEAD** | Keyword search → generic IT redirect; no PM jobs render |
| jobijoba_fr.py | **SKIP — DEAD** | Results never appear after 8s Playwright wait |
| jobrapido_fr.py | **SKIP — DIFFICULT** | Job cards use `onClick` only; no `href` attributes; not worth building |
| lennys_jobs.py | **SKIP — DEAD** | DNS dead — net::ERR_NAME_NOT_RESOLVED |
| scrum_league.py | **SKIP — DEAD** | AWS WAF "Human Verification Error" |
| frenchproduit.py | **SKIP — DIFFICULT** | Vue.js SPA; JS required even in Playwright; SSR fully disabled |
| women_in_product.py | **SKIP — DEAD** | Domain parked/for sale on GoDaddy |
| cadremploi.py | **SKIP — DIFFICULT** | Cloudflare IUAM block on 2nd request; not worth building |
| la_french_tech.py | **SKIP — URL FIX PENDING** | Old domain DNS dead; new domain `la-french-tech.welcomekit.co` found; fix in E13 |
| working_nomads.py | **SKIP — URL FIX PENDING** | Old category URL paywalled; new clean URL `/remote-product-management-jobs` found; fix in E13 |
| wttj.py | **SKIP — API FIX PENDING** | Public UI removed 2026; Algolia API access confirmed; fix in E13 |
| robert_walters_fr.py | **SKIP — URL FIX PENDING** | Old URL had no jobs; correct URL `/expertise/marketing-et-commercial/offres-d-emploi-chef-de-produit.html` found; fix in E13 |
| pagepersonnel_fr.py | **SKIP — URL FIX PENDING** | Old URL `/offre-emploi/` had 0 job links; correct URL `/jobs/chef-de-produit/france` found; fix in E13 |
| licorne_society.py | **SKIP — UNVERIFIED** | Connection error in E4 probe; re-probe in E13 |
| urban_linker.py | **SKIP — UNVERIFIED** | Connection error in E4 probe; re-probe in E13 |
| hibyrd.py | **SKIP — UNVERIFIED** | Connection error in E4 probe; re-probe in E13 |
| getpro.py | **SKIP — UNVERIFIED** | Connection error in E4 probe; re-probe in E13 |
| agile_france.py | **SKIP — DEAD** | Domain for sale |
| product_led_alliance.py | **SKIP — DEAD** | 404 page removed |
| reforge_jobs.py | **SKIP — DEAD** | Acquired by Miro March 2026; jobs page removed |
| talroo.py | **SKIP — DEAD** | B2B employer platform; not browsable |
| wefiit.py | **SKIP — DEAD** | 404 |
| aravati.py | **SKIP — DEAD** | 404 |
| millenials_io.py | **SKIP — DEAD** | 404 |
| lehibou.py | **SKIP — DEAD** | 404 |
| comet.py | **SKIP — DEAD** | 404 |
| cremedelacreme.py | **SKIP — DEAD** | 404 |
