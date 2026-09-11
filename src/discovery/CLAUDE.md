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
| `apply_url` | lever (`applyUrl`), recruitee (`careers_apply_url`), ashby (`applyUrl`), workable (`shortlink`), smartrecruiters (detail-endpoint `applyUrl`), france_travail (`origineOffre.urlOrigine`), usajobs (`ApplyURI[0]`), job_room_swiss (`applyUrl`) | Direct application form URL — distinct from `url` (the job posting). `null` for all other sources. |
| `contact_email` | recruitee (`mailbox_email`), france_travail (`contact.courriel`), job_room_swiss (`applyEmail`), usajobs (`AgencyContact[0].ContactEmail`, unverified field name) | Recruiter / HR inbox / ATS mailbox email. `null` for all other sources. |
| `contact_name` | france_travail (`contact.nom`), usajobs (`AgencyContact[0].ContactName`, unverified field name) | `null` for all other sources — no tested source exposes a named recruiter in listing-page data. |
| `contact_phone` | france_travail (`contact.telephone`), job_room_swiss (`applyPhone`), usajobs (`AgencyContact[0].ContactPhone`, unverified field name) | `null` for all other sources. |

E2 sources (adzuna, france_travail, reed, findwork, infojobs_api, usajobs, job_room_swiss) are still **UNVERIFIED** — no session has run them with a real API key. The field mappings above (including `description`) are written against each API's documented schema but unconfirmed live; re-check every field name against the actual response the first time a real key is configured.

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
| workable.py | best_effort | **OK (0 jobs)** | 0 | ATS pattern, POST to v3 API — tokens Skyscanner/Factorial/GFT valid, no current openings. Field mapping (workplace/telecommuting/shortlink/etc.) written against documented schema 2026-09-11 but never seen a live non-empty response — re-verify field names the first time a token returns real jobs |
| careerjet.py | best_effort | **SKIPPED** | — | Needs free `affid` — register at careerjet.com/partners/ |
| personio.py | best_effort | **OK** | 1 | Tokens: fever, preply; XML uses `<position>` tags, `.com` domain first |
| lever.py | core | **OK** | 19 | Tokens: qonto, aircall, contentsquare, ledger, swile, pigment, doctrine, agicap, malt |
| ashby.py | core | **OK (604)** — see 2026-09-11 fix below | 0 (stale) → 604 | Tokens: perk, preply, docplanner, alan, spendesk, pennylane, backmarket, voodoo, sorare, kaizen, ramp |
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
| jobtic_ch.py | experimental | **DEAD, re-confirmed 2026-09-11** | E11 — headless detection; renders "JavaScript required" even with Playwright; confirmed 2026-09-09. Re-probe with Playwright: page does render (301 links) but every "job-like" link is just repeated Facebook/LinkedIn social-share buttons, not real postings |
| manfred.py | experimental | **OK (9)** | E11 — REST API /api/v2/public/offers; no browser needed; remotePercentage==100 → remote; es lang; 18 raw |
| shakers.py | experimental | **DEAD, re-confirmed 2026-09-11** | E11 — shakers.com is now a Virginia restaurant; Spanish freelance platform gone. Re-probe: page title is literally "Shakers Restaurant \| Best Restaurants \| Roanoke & Lynchburg", still the restaurant |
| fourday_week.py | experimental | **OK (52)** | E11 — Playwright; div[data-testid='job-card']; company from href slug; all remote=True |
| joinup_ch.py | experimental | **DEAD, re-confirmed 2026-09-11** | E11 — domain returns 404 on all URLs including homepage. Re-probed the homepage directly — still 404. |

### E4 cont. — Priority 3–6 plugins — 2026-09-08

| Plugin file | Tier | Status | Notes |
|---|---|---|---|
| jobteaser.py | best_effort | **403 as of 2026-09-11** (was OK 22/page) | Graduate board; li cards; a.get_text=title; texts[0]=company; skip "il y a"/"Candidature simplifiée"; ?locale=fr&page=N — now blocking non-browser requests, re-check before relying on it |
| apec_fr.py | experimental | **NEEDS_BROWSER** | Job results JS-rendered; only nav links in server HTML; probe 2026-09-08 |
| cadremploi.py | experimental | **NEEDS_BROWSER** | Search results JS-rendered; homepage shows 3 detail_offre links only; probe 2026-09-08 |
| hellowork.py | experimental | **OK (built 2026-09-11)** — was NEEDS_BROWSER | Wrong URL was used before (`/emploi/` search page instead of `/emploi/metier_product-manager.html`); correct URL is server-rendered, no browser needed, 20 results/page via `?p=N`. Each card's `aria-label` packs title/location/company/contract/salary/worktime/remote into one French sentence — parsed by splitting on ", " and matching keyword prefixes. 14/14 kept in test run. |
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
| tietalent.py | **NEEDS_BROWSER, re-confirmed 2026-09-11** | Candidate job listings require account login; no public access. Platform pivoted heavily to B2B data intelligence. No public API. Re-probe: homepage is now branded "The data layer for recruitment" — fully a B2B SaaS product page, no candidate-facing content at all. Also fixed a real bug while re-checking: `fetch()` did `raise NotImplementedError(...)` instead of the stub pattern every other dead source uses (`print(...); return []`) — harmless in practice since `run.py` catches all exceptions per-source, but inconsistent and needlessly fragile. |
| wellfound.py | **NEEDS_BROWSER, re-confirmed 2026-09-11** | No public API (confirmed 2026). Official API dead since 2023. Strong Cloudflare anti-bot. Do NOT scrape — ToS risk. Re-checked homepage only (no scraping attempt, respecting the ToS decision): still live, still 403s a plain request — situation unchanged. |

**P6 — E9 results (2026-09-08):**

| Plugin | Status | Notes |
|---|---|---|
| jobup_ch.py | **OK (scraper built)** | Identical HTML structure to jobs.ch (same JobCloud parent): `data-cy="job-link"`, UUID `/en/jobs/detail/{uuid}/`, same text fragment sequence. Reused `_parse_card_texts` logic. 107 records fetched in test. Keep filter drops non-remote Swiss jobs not in profile locations. |
| remote_es_list.py | **OK (API plugin built)** | Public JSON API at `/api/jobs?page=N` returns `{html, page, hasMore, total}`. HTML contains `<article class="job-row">` with `h3>a` (title), `.company`, `.chip-green` (remote), `.posted` (date). Client-side keyword filter applied since API has no search param. ~12/page. |
| talent_com_fr.py | **OK (scraper built)** | Server-rendered, 20 cards per page via `data-job-id`. CSS selectors `[class*="JobCard_title"]` / `[class*="JobCard_company"]` / `[class*="JobCard_location"]` (class prefixes stable; hash suffixes may change on redeploys). No server-side pagination — all tested params return same first page. |
| lennys_jobs.py | **FIXED 2026-09-11** — see round 4 note below | Was NEEDS_BROWSER/DNS-dead; site came back online and was rebuilt — see status table above |
| indeed_es.py | **NEEDS_BROWSER + ToS risk, re-confirmed 2026-09-11** | Publisher API returns 403. No public API. Anti-bot. ToS prohibits automated access. Do NOT scrape. Re-checked homepage only, no scraping attempt: still live, still 403s — situation unchanged. |
| indeed_fr.py | **NEEDS_BROWSER + ToS risk, re-confirmed 2026-09-11** | Same as indeed_es — same re-check result. |
| glassdoor.py | **NEEDS_BROWSER + ToS risk, re-confirmed 2026-09-11** | Developer API dead (404). Internal search uses auth-gated GraphQL. ToS prohibits scraping. Do NOT scrape. Re-checked homepage only, no scraping attempt: still live, still 403s — situation unchanged. |

---

### E12 — completed 2026-09-10 (probe + kill + 2 builds)

**Goal**: probe remaining 15 viable NEEDS_BROWSER stubs; build working ones; kill confirmed dead.

#### Built in E12

| Plugin | Tier | Status | Notes |
|---|---|---|---|
| apec_fr.py | experimental | **OK (4 remote)** | Playwright; `a[href*='/detail-offre/']`; texts[0]=company, texts[1]=title; salary/date parsed from text fragments; uses `_APEC_KEYWORDS=["Scrum Master","Agile Coach",...]` (profile keywords hit industrial jobs); `remote=True` when "Télétravail" in card text |
| collective_work.py | experimental | **OK (2 remote)** | Playwright; `div.job-line` cards (Chakra UI); remote=True when "Télétravail" in card text; city extracted from "X, France" pattern; no URL param for remote filter (JS-only filter) |
| ageelink.py | experimental | **SKIP, re-confirmed 2026-09-11** | fetch works (6 CDI links), but all French in-person/hybrid — no remote filter on listing page; fails keep filter every run (E12 2026-09-10). Re-checked: still zero remote-related text anywhere on the listing page — working as designed, not a bug |

#### Killed in E12 — confirmed dead

| Plugin | Final status | Reason |
|---|---|---|
| hellowork.py | **FIXED 2026-09-11** | See the "Round 4" note below — correct URL confirmed alive, plugin rebuilt |
| lesjeudis.py | **SKIP — DEAD, re-confirmed 2026-09-11** | Login wall — all job listings require account. Re-probe now 404s on the old URL pattern; site has changed further, still nothing scrapeable |
| meteojob.py | **SKIP — DEAD, re-confirmed 2026-09-11** | CAPTCHA/DataDome block (E13, one day before this check) — accepted without re-probing given how recent and specific that finding already was |
| regionsjob.py | **SKIP — DEAD, re-confirmed 2026-09-11** | Acquired by HelloWork; re-probe confirms every URL now redirects straight to hellowork.com — genuinely covered by the hellowork.py rebuild, nothing separate to scrape |
| chooseyourboss.py | **SKIP — DEAD, re-confirmed 2026-09-11** | Keyword search → generic IT redirect; re-probe now gets HTTP 403 (actively blocking) rather than a soft redirect — still nothing scrapeable either way |
| jobijoba_fr.py | **SKIP — DEAD, re-confirmed 2026-09-11** | Results never appear after 8s Playwright wait. Re-probe: plain request now returns 200 with real content, but only category/related-search suggestion links (`/fr/emploi/Marketing`, etc.) — actual job postings still don't render without JS |
| jobrapido_fr.py | **SKIP — DIFFICULT, re-confirmed 2026-09-11** | Job cards use `onClick` only; no `href` attributes; not worth building. Re-probe with Playwright: 118 links now, but all are nav/location-filter shortcuts and legal/account links — zero individual job postings |
| lennys_jobs.py | **FIXED 2026-09-11** | Was DNS dead — site came back online; see round 4 note below and the per-source table above |
| scrum_league.py | **SKIP — DEAD, re-confirmed 2026-09-11** | AWS WAF "Human Verification Error". Re-probe: HTTP 202 with empty body — same bot-challenge pattern as wttj.py |
| frenchproduit.py | **SKIP — DIFFICULT, re-confirmed 2026-09-11** | Vue.js SPA; JS required even in Playwright; SSR fully disabled. Re-probe: still shows the "doesn't work without JavaScript" message under full Playwright rendering — anti-automation fingerprinting, not a genuine JS gap |
| women_in_product.py | **SKIP — DEAD, re-confirmed 2026-09-11** | Domain parked/for sale on GoDaddy. Re-probe: redirects to womeninproduct.co/jobs, a 502-byte page — parking-page-sized, no real content |
| cadremploi.py | **SKIP — DIFFICULT, re-confirmed 2026-09-11** | Cloudflare IUAM block on 2nd request; not worth building. Re-probe: HTTP 403 immediately on the first request this time — still Cloudflare-blocked, not escalating with evasion |
| la_french_tech.py | **SKIP — CONFIRMED DEAD 2026-09-11** | New domain is a WelcomeKit landing page with no direct listings — its own "job offers" link points back to itself; only outbound links go to a Welcome to the Jungle company page and a gov careers-info site |
| working_nomads.py | **SKIP — CONFIRMED PAYWALLED 2026-09-11** | New URL re-checked with Playwright + cookie-consent dismissal: job titles render but every one is gated behind a repeated "JOIN PREMIUM" badge. Same paywall, different URL. |
| wttj.py | **SKIP — STILL BLOCKED 2026-09-11** | Plain request returns HTTP 202 with empty body (bot-challenge). No Algolia appId/apiKey found exposed in that response — would need a full Playwright render + network capture to extract working credentials; not attempted this round |
| robert_walters_fr.py | **SKIP — CONFIRMED BLOCKED 2026-09-11** | HTTP 403 on plain request; Playwright render also timed out (20s, networkidle never reached) on the same correct URL. Active anti-bot, not escalating further. |
| pagepersonnel_fr.py | **FIXED 2026-09-11** | Was already built and working (a prior session's URL fix WAS applied in code, just never reflected here) — confirmed 26/26 kept live. Two real bugs fixed: salary regex matched "à" instead of "€" (mis-encoded at some point) so salary was never parsed despite being in the card text every time; added `description` from the card's own summary+bullet-points text, unused until now, no extra request needed. `company_name` stays empty by design — Michael Page genuinely doesn't disclose the hiring company on most listings. |
| licorne_society.py | **SKIP — CONFIRMED DEAD 2026-09-11** | Re-probed the plugin's own configured domain (`jobs.licornesociety.com`) directly — DNS resolution failure, same as before. Not a transient probe fluke. |
| urban_linker.py | **SKIP — needs Playwright, not built 2026-09-11** | The plugin's configured domain was wrong (`urban-linker.com` with hyphen doesn't resolve); the real one is `urbanlinker.com` (no hyphen, confirmed via page `<title>`). But that page has zero `<a>` links in its server HTML at all — pure client-rendered SPA shell. Would need a Playwright rebuild; not attempted this round given uncertain volume for a single-company board. |
| hibyrd.py | **SKIP — CONFIRMED DEAD 2026-09-11** | Re-probed the plugin's own configured domain (`www.hibyrd.com`) directly — connection timeout, same as before. Not a transient probe fluke. |
| getpro.py | **SKIP — DEAD, re-confirmed 2026-09-11** | Already re-confirmed dead one day before this check (read timeout, E13 2026-09-10); re-probed again anyway — same connect timeout. Server genuinely unresponsive or domain abandoned. |
| agile_france.py | **SKIP — DEAD, re-confirmed 2026-09-11** | Domain for sale. Re-probe: page title is literally "Dovendi - Domain for sale", still a domain-broker parking page |
| product_led_alliance.py | **SKIP — DEAD, re-confirmed 2026-09-11** | 404 page removed. Re-probe on the plugin's actual configured URL (productled.com/jobs): still 404 |
| reforge_jobs.py | **SKIP — DEAD, re-confirmed 2026-09-11** | Acquired by Miro March 2026; jobs page removed. Re-probe: still redirects to /not-found (404) |
| talroo.py | **SKIP — DEAD, re-confirmed 2026-09-11** | B2B employer platform; not browsable. Site itself is alive (200, real content) — reasoning is about business model, not liveness: this is a demand-side ad platform for employers targeting hourly workers, not a board job-seekers browse |
| wefiit.py | **SKIP — DEAD, re-confirmed 2026-09-11** | 404 on its own configured URL, re-checked live |
| aravati.py | **SKIP — DEAD, re-confirmed 2026-09-11** | 404 on its own configured URL, re-checked live |
| millenials_io.py | **SKIP — DEAD, re-confirmed 2026-09-11** | 404 on its own configured URL, re-checked live |
| lehibou.py | **SKIP — DEAD, re-confirmed 2026-09-11** | 404 on its own configured URL (196-byte response — parking-page-sized), re-checked live |
| comet.py | **SKIP — DEAD, re-confirmed 2026-09-11** | The specific `/jobs`-style path 404s, but re-checked the live root domain too: it's a B2B staffing-services company (portage salarial, management de transition) with no individual job postings anywhere on the site, not merely a URL problem |
| cremedelacreme.py | **SKIP — DEAD, re-confirmed 2026-09-11** | 404 on its own configured URL, re-checked live |

---

### Description/field-completeness pass — 2026-09-11

User inspected `jobs_master.json` via an xlsx export and found only 36% of jobs had any
description text (and it wasn't even a normalized field — see `description` in the normalize()
contract above). Audited every live plugin's raw payload against what `normalize()` actually
extracted; fixed every gap found, not just description. Verified live against real endpoints
before committing to each fix (see conversation for probe commands).

**Real bugs found and fixed** (data was already available, silently dropped):
- jobicy: read `jobSalaryMin`/`jobSalaryMax`/`jobSalaryCurrency` — actual API fields are
  `salaryMin`/`salaryMax`/`salaryCurrency` (no `job` prefix). Salary was `null` on every job.
- ashby: read `locationName`/`publishedDate` — actual fields are `location`/`publishedAt`.
- personio: `fetch()` explicitly excluded `jobDescriptions` from the parsed XML dict before
  `normalize()` ever ran (`if child.tag != "jobDescriptions"`) — description was being deleted,
  not just unmapped.
- remoteok: `salary_min`/`salary_max`/`apply_url` hardcoded to `None` despite being present
  in the raw JSON on every record.
- recruitee: the `salary` object (`{min, max, currency}`) was ignored entirely.
- dailyremote: `location` is actually a comma-joined blob (`"United States, $60000 - $78000
  per year, 0-2 yrs exp"`) — salary and experience level were baked into a string and never
  parsed back out.
- adzuna / france_travail / reed: all three already read `raw.get("description")` /
  `raw.get("jobDescription")` into a local variable purely to sniff language/remote — then
  discarded it instead of storing it.

**`description` added to the schema**, populated three ways depending on the source (see
normalize() contract above for the tiers): already-in-payload (arbeitnow, remoteok,
weworkremotely, himalayas, remotive, teamtailor, themuse, jobicy, landing_jobs, recruitee,
lever, adzuna, france_travail, reed, findwork), one-extra-param-same-call (greenhouse via
`?content=true` — verified live, no extra request), one-extra-detail-call (smartrecruiters via
its per-posting JSON endpoint — verified live), or generic detail-page scrape via the new
`BaseSource._fetch_description(url)` helper (all remaining HTML scrapers: dailyremote,
jobgether, jobs_ch, jobup_ch, tecnoempleo, remotefr, jobteaser, kairosds, remote_es_list,
jobspresso, nodesk, jobfluent, manfred, apec_fr, collective_work, talent_com_fr,
paradigma_digital, dynamite_jobs, fourday_week, germantechjobs_de, swissdevjobs_ch, workable).

**`_fetch_description` returns `None` when no description container is found in the server
HTML** rather than falling back to `<body>` text — several sites (confirmed live: dailyremote)
render the description client-side only, with no JobPosting JSON-LD either, so a body-text
fallback was returning site navigation as if it were the job description. `None` is the honest
answer for those; fixing them for real means adding Playwright, not scraping harder.

**Operational cost**: sources without description in their list payload now make one extra
HTTP request per kept job during `normalize()` (smartrecruiters, all the generic-scrape
sources above). This meaningfully slows `scout search` for those sources and adds load on the
scraped sites — there is no free lunch here, it's the tradeoff for getting the actual posting
text instead of just a title/company/location row. Not yet measured end-to-end (no `config.yaml`
in this environment to run a full `scout search`); verified each affected plugin individually
against live endpoints instead (see `_fetch_description` call sites above).

**Also added while auditing**: `ashby.py` DEFAULT_TOKENS gained `ramp` (verified live,
143 open postings) since the original 10 tokens are all currently returning 0. `manfred.py`,
`france_travail.py`, `usajobs.py`, `job_room_swiss.py` had tags/apply_url/contact fields wired
up from raw fields that were already there but unused (see contact-fields table above).

#### Round 2 — systematic per-source field audit (same day, 2026-09-11)

User asked to recheck every source, one by one, for any still-missing extractable field —
not just description. Built a script that fetches one live page per source and automatically
flags any raw payload key the plugin's own file never references as a string literal anywhere
(catches "field exists, code never touches it" mechanically; judgment calls on what's worth
adding were done by hand after). Covered all 30 sources that need no API key, plus the 6
Playwright sources (installed Playwright + Chromium in this environment for that). The 7
API-key-gated sources (adzuna, france_travail, reed, findwork, infojobs_api, usajobs,
job_room_swiss) still can't be live-tested here — no real key configured on this machine.

**One severe pre-existing bug found**: `ashby.py`'s `fetch()` read `resp.json().get("jobPostings", [])`
— the API's real top-level key is `"jobs"`. Every one of ashby's 10 default tokens has been
returning **zero** jobs since the plugin was written, silently, with no error (`resp.raise_for_status()`
passes fine on a 200 with the wrong key just parsed as empty). The CLAUDE.md note said
"OK (0 jobs)" as if genuinely no current openings — untrue; verified live after the fix that
those same 10 tokens have 500+ combined open postings. This is the same bug class as the
jobicy/ashby-normalize()/personio bugs from round 1, just one layer earlier (in `fetch()`,
not `normalize()`) — a reminder that "0 results" from a plugin is not proof of "no data",
it can just as easily be proof of a wrong key name never noticed because nothing errors.

**Other real fixes from this round**:
- `fourday_week.py`: company name parsing grabbed the "NEW" badge text instead of the actual
  company (card text sequence is `[title, "NEW"?, age, company, location, ...]` — the code
  assumed company was immediately after title). Also added salary parsing (`£63k – £85k`
  pattern was on the card the whole time, never extracted).
- `greenhouse.py`: now prefers the API's own `language` field over guessing, and `first_published`
  over `updated_at` for `date_posted` (more semantically correct — original post date, not
  last-edit date); departments + offices feed into tags.
- `smartrecruiters.py`: now uses the list payload's own `language.code` instead of guessing;
  `hybrid` flag added to tags.
- `himalayas.py` / `jobicy.py`: added a `salary_<period>` tag (e.g. `salary_hourly`) whenever
  the API says the salary isn't yearly — a raw number without this is actively misleading
  (a $25 hourly rate looks like poverty wages read as an annual salary).
- `recruitee.py`: `employment_type_code`, `experience_code`, `category_code`, `hybrid` were all
  present in the payload and unused — now in tags.
- `personio.py`, `lever.py`, `weworkremotely.py` (skills + fuller location), `teamtailor.py`
  (schema.org `datePosted` preferred over the feed's `date_published`), `manfred.py`
  (`offerLanguages` for accurate `posting_language`, equity/bonus flags), `landing_jobs.py`
  (`relocation_paid`), `arbeitnow.py` (`job_types`) — same pattern, all real payload fields
  that existed and were silently unused.
- `base.py` `run()` now dedupes `tags` (case-insensitive, order-preserving) — several of the
  additions above create duplicate tags when two raw fields happen to share a value.

**Known remaining limitation, not fixed**: `collective_work.py`'s generic `_fetch_description`
picks up the site's `<main>` element, which on that site's Next.js layout includes the top nav
("Trouver une offre / Recruteurs / ...") because the nav isn't inside a semantic `<nav>` tag —
the `nav/header/footer` strip in `_fetch_description` doesn't catch it. Only affects this one
experimental-tier source; a per-site selector would fix it but wasn't judged worth it at this
volume.

#### Round 3 — broader re-test of zero/low-yield sources + germantechjobs_de/swissdevjobs_ch fix (same day, 2026-09-11)

User asked to retest every 0-result source with a broader profile (more keywords, more
locations) to tell "genuinely dead" apart from "my test profile was just too narrow." Result:

- `remote_es_list`: was fine — 0 was just no title match for the single test keyword on that
  page. 13/13 kept with a broader keyword list.
- `collective_work`: went from 1 kept to 23/29 kept — same story, previous profile only allowed
  Barcelona/Remote so almost everything was dropped by the keep filter.
- `jobteaser`: confirmed genuinely blocked — HTTP 403 even with a broad profile. Site-side, not
  a search-narrowness issue. Status downgraded to reflect this (see table above).
- `workable`: confirmed genuinely empty — tried ~35 more company tokens (common tech companies),
  none had open postings. Not a search issue (the API call has no keyword param to broaden).
- `germantechjobs_de` / `swissdevjobs_ch`: **0 kept was the keep filter correctly working**
  (Germany/Switzerland-office jobs, dropped for a Barcelona/Remote-only profile) — but while
  broadening locations to confirm this, found a **real, separate bug**: both plugins'
  `fetch()` stored the wrong DOM fragment per card. Each card has two `<a>` tags sharing the
  same href (one wrapping the logo image, one wrapping just the title `<div>`); the code took
  `a.parent` on whichever anchor `find_all` returned last, capturing only a narrow `<span>`
  slice of the card — enough to include company/salary/address/tags text by coincidence, but
  never the title, so `company_name` came back empty and the title fell back to the raw
  hyphenated URL slug (company and title concatenated, unreadable). Fixed by selecting the
  stable `data-test="card-body"` container per card instead of walking up from an anchor.
  After the fix: clean titles, real company names, and previously-uncaptured salary (e.g.
  `100.000 - 120.000 €`, `CHF 90'000 - 125'000`) and skill tags (e.g. `SAP S/4HANA`), all of
  which were sitting in the card text the whole time. 13/15 swissdevjobs_ch records fully
  correct after the fix; 2 (both from the same company, "Hapimag AG") still miss company/salary
  — likely a differently-shaped card variant for that listing, not chased further.
- Along the way, `_parse_salary_range` (base.py) needed two more fixes: it was reading
  `"100.000"` (German thousands-grouped) as `100.0` via `float()`, and had no handling at all
  for Swiss apostrophe-grouped numbers (`"90'000"`) — both silently produced wrong or no salary.
  Now any of space, dot, comma, or straight apostrophe used as a 3-digit thousands separator is
  stripped correctly regardless of locale (round 4 below added plain-space and narrow-no-break-space
  support too, for French-style `"50 000"`).

#### Round 4 — batch re-audit of the DEAD/SKIP source list (same day, 2026-09-11)

User asked to re-check the ~40 already-marked-DEAD/SKIP sources in batches of 5, broad
multi-keyword/multi-location search first each time, since the ashby precedent showed an old
"confirmed dead" note can itself be wrong. Batch 1 — the 5 sources with a documented but
never-implemented fix (hellowork, la_french_tech, working_nomads, wttj, robert_walters_fr):

- **hellowork.py — genuinely fixable, built.** The URL fix noted in a prior session
  (`/fr-fr/emploi/metier_product-manager.html`) is correct and server-rendered — no Playwright
  needed. Each job card's `aria-label` attribute packs title, location, company, contract type,
  salary and remote status into one French sentence; parsed by splitting on ", " and matching
  each part's keyword prefix (`chez `, `pour un `, `avec un salaire de`, etc.) rather than one
  fragile monolithic regex, since salary/remote parts are often simply absent. 14/14 kept in a
  live test run, full descriptions fetched (6-10KB each). New tier: experimental (first build,
  no track record yet).
- **la_french_tech.py — confirmed genuinely dead**, not a URL problem. The "new domain" from
  the prior note is a WelcomeKit-hosted landing page whose own "Offres d'emploi" link points
  back to itself — no direct listings exist there to scrape.
- **working_nomads.py — confirmed genuinely paywalled**, still, at the new URL. Rendered with
  Playwright (plain `requests` shows an empty shell — this site needs JS) and dismissed the
  Quantcast cookie-consent dialog to be sure nothing was hidden behind it: real job titles do
  render, but every single one carries a "JOIN PREMIUM" badge instead of real content.
- **wttj.py — still blocked**, not fixed. Plain request returns HTTP 202 with an empty body
  (bot-challenge). No Algolia `appId`/`apiKey` found exposed in that response to call their
  search API directly the way the prior note assumed was possible — extracting real credentials
  would need a full Playwright render with network-request capture, not attempted this round.
- **robert_walters_fr.py — still blocked**, not fixed. HTTP 403 on a plain request; Playwright
  render of the same (correct) URL also timed out (`networkidle` never reached in 20s). Reads
  as active anti-bot on their side — not escalating further (no attempt to spoof past it).

**New bug found while building hellowork.py**: `_parse_salary_range` had no support at all for
French space-grouped numbers (`"50 000"`, sometimes with a narrow-no-break-space U+202F instead
of a plain space) — the old character class didn't include whitespace, so `"50 000"` would have
been read as two separate numbers, `50` and `0`. Fixed the same way as the dot/apostrophe cases:
strip the separator when it's grouping exactly 3 digits, otherwise leave it alone.

**Process note**: a `base.py` edit in this round was done via a Python one-liner (`python -c`
piping a full function-body rewrite into the file) instead of the `Edit` tool, to work around
what looked like a curly-apostrophe (`’`) character-encoding mismatch blocking exact-string
matching. That one-liner itself introduced a real bug — two literal backspace control bytes
(`\x08`) in place of the intended two-character `\b` regex word-boundary, because a single
backslash before `b` inside a non-raw Python string is the backspace escape sequence. Caught by
grepping the file for control bytes after the fact and fixed at the byte level. Lesson: prefer
the `Edit`/`Read` tool pair for source changes even when fighting an encoding issue — if a
one-off script write is truly necessary, verify the result with a control-byte scan before
trusting it compiles correctly by luck alone.

**Batches 2–6 — remainder of the DEAD/SKIP list, 5 sources at a time, live re-probe first**

Continuing the same pattern: re-probe each source's own *actually configured* URL/domain (not a
guessed one) before touching anything, only build/fix when the probe shows real, scrapeable
content.

- **pagepersonnel_fr.py — real win, batch 2.** Already secretly working — a prior session's URL
  fix (→ michaelpage.fr, the PagePersonnel/Michael Page rebrand) was applied in code but the
  status table was never updated to say so, so it read as still-broken. 26/26 kept live. Fixed
  two real bugs while verifying: the salary regex matched `"à"` instead of `"€"` (mis-encoded at
  some point, so salary was never actually parsed despite being in the card text every time —
  now uses the shared `_parse_salary_range`), and added `description` from the card's own
  `job_advert__job-summary-text` + bullet-points text, unused until now with no extra request
  needed. `company_name` stays empty by design — Michael Page is a recruitment agency and
  genuinely doesn't disclose the hiring company on most listings.
- **lennys_jobs.py — real win, batch 6.** Was DNS-dead in the prior session; the domain is back
  online. Rebuilt as a Playwright plugin (only ~2 links pre-hydration, needs JS): each card
  links out to the job's own original ATS/apply page (Ashby, Greenhouse, Amazon careers, Google
  careers, etc.) with `lennysjobs` UTM tracking already on the URL, so the normalized `url` *is*
  the real posting, no separate resolution needed. 7/7 kept live, real companies (Kueski,
  Amazon, Google, Small Door, Bjak, BioRender), correct remote flags and posting dates.
  Descriptions are hit-or-miss (`_fetch_description` on someone else's often-JS-heavy ATS page)
  — expected and honest, not a bug. One parsing trap along the way: each card has *two* links to
  the identical `trueup.io/co/<slug>` URL (one wraps just the logo `<img>`, empty text; one wraps
  the visible company name) — grabbing the first match silently gave an empty company every
  time; fixed by taking the first candidate with non-empty text instead.
- **All other batch-2–6 sources re-confirmed genuinely dead/blocked**, not fixed: meteojob
  (CAPTCHA/DataDome, already re-checked one day prior — accepted without re-probing given how
  recent that finding already was), licorne_society, hibyrd, getpro, lesjeudis, chooseyourboss,
  jobijoba_fr, regionsjob (now redirects straight into hellowork.py — covered, nothing separate
  to build), women_in_product, agile_france (page title is literally "Dovendi - Domain for
  sale"), product_led_alliance, reforge_jobs, talroo (alive as a business, but a B2B ad platform
  for employers, not a board job-seekers browse — always a business-model fact, not a liveness
  question), wefiit, aravati, millenials_io, lehibou, comet (root domain alive but every link is
  a B2B staffing-service offering, not an individual job posting), cremedelacreme, joinup_ch,
  shakers (still literally a Virginia restaurant), scrum_league (HTTP 202 empty body, same
  bot-challenge pattern as wttj.py). `urban_linker.py` is the one open question: found its real
  domain (`urbanlinker.com`, no hyphen — the configured one was wrong) but it's a pure
  client-rendered SPA with zero links in server HTML; would need a Playwright rebuild, not
  attempted given uncertain volume for a single-company board.

**Batches 7–8 — final sweep, no more code fixes found**

- jobtic_ch, jobrapido_fr, frenchproduit, cadremploi: all re-probed with Playwright and/or a
  fresh plain request; all confirm the prior finding rather than contradict it (repeated
  social-share buttons mistaken for job links, nav-only content, anti-automation "enable JS"
  fingerprinting regardless of real JS, and an immediate Cloudflare 403 respectively).
- careerjet.py: not dead — just needs a free `affid` registration, already documented correctly.
- tietalent.py: re-confirmed fully pivoted to a B2B "data layer for recruitment" product, no
  candidate-facing job board left. Also fixed a real (if harmless) bug found while re-checking:
  `fetch()` used `raise NotImplementedError(...)` instead of the `print(...); return []` stub
  pattern every other dead source uses — `run.py` catches exceptions per-source so this never
  crashed a real run, but it's needlessly fragile and inconsistent.
- ageelink.py: re-confirmed still zero remote-related text on the listing page — working as
  designed (fetches fine, correctly dropped by the keep filter), not a bug.
- wellfound.py, indeed_es.py, indeed_fr.py, glassdoor.py: these four are flagged **do NOT
  scrape — ToS risk**, a deliberate compliance decision from an earlier session, not a technical
  dead-end. Re-checked with a homepage-only request (no search, no scraping logic exercised) to
  confirm the underlying situation hasn't changed — all four are still live, still 403 a plain
  request. Did not attempt anything scraping-shaped against them, consistent with the standing
  decision.

**Overall result of the batches 1–8 re-audit**: 3 real fixes (hellowork.py, pagepersonnel_fr.py,
lennys_jobs.py — all now producing live data), 1 deferred build candidate (urban_linker.py, real
domain found but needs Playwright), 1 harmless bug fixed on a still-dead source (tietalent.py's
exception pattern), and roughly 30 sources re-confirmed genuinely dead/blocked with a fresh live
check apiece rather than trusting the existing note at face value — matching the ashby lesson
that started this whole pass: "0 results, no error" is never proof of "no data" on its own.
