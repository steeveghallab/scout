# Scout — source feasibility (consolidated)

_Built from `_feasibility_apis.md` (Agent A, complete) + `_log_ats_niche.md` + `_log_bcn_companies.md`
(Agents B & C — stalled part-way; logs preserved). Verification pass 2026-09-06/07._

## Ease scale
`E1` free API, no key · `E2` free API, free key/OAuth · `E3` free RSS, no auth ·
`E4` free static scrape (server-rendered, low anti-bot) · `E5` hard scrape (JS/headless, or per-company token) ·
`E6` blocked (Cloudflare/CAPTCHA/login/ToS) · `E7` paid/partner-gated · `X` dead.

## Verification status
- ✅ **verified** — first-hand probe returned the expected data
- ⚠️ **live, probe blocked** — confirmed active via docs/search, but our probe IP was 403'd / DNS-blocked (Cloudflare / IP reputation). **Works from a normal client.**
- ❌ **dead / closed**
- ⬜ **not yet checked**

## Fetch-difficulty note
Several sources are fine in reality but the tool's fetch service hits an IP block: **RemoteOK, NoDesk, SmartRecruiters (public postings), jobs.scrumalliance.org, careers.pmi.org, lennysjobs.com**. Treat "⚠️" rows as buildable — just not testable from here. Distinguish this from genuine E6 (e.g. Remote Rocketship, InfoJobs feed) where the block is policy/anti-bot against any automated client.

---

## 1. APIs

| Source | Ease | Status | Auth | Verified limits | Notes |
|---|---|---|---|---|---|
| **Adzuna** | E2 | ⬜ (docs read, key needed) | free `app_id`+`app_key` | **25/min · 250/day · 1,000/week · 2,500/month** (from ToS page) | ToS permits *"Personal research"*; must credit Adzuna. Filters country+remote+salary_min+category. `/history` = salary trends, not a job archive. `max_days_old` param unconfirmed. |
| **France Travail – Offres v2** | E2 | ⬜ (OAuth needed) | OAuth2 client_credentials, free | 10 req/s (official) vs 3 req/s (community); "~1M/mo" **not on any official page**; ~1,150 results/query ceiling | Current listings only. `publieeDepuis` max 31 days. Filters: `motsCles`, `codeROME`, `commune`, `salaireMin`+`typeSalaire`, `origineOffre`. |
| **RemoteOK** | E1 | ⚠️ live, probe 403 (Cloudflare) | none | "be polite / cache" | `?tags=product,project-management`. Skip array element 0 (attribution object). Attribution required. |
| **Remotive** | E1 | ✅ | none | **≤4 GET/day** advised, ≤2/min; excess = blocked | ✅ 200, JSON, `jobs[]`. Has `project-management` + `product` categories. **In-payload notice: do not resubmit to third-party sites (Jooble, Google Jobs, LinkedIn…).** Personal non-republishing use OK. |
| **Himalayas** | E1 | ✅ | none | cursor pagination, 15/page, ~24h cache; no numeric limit | ✅ 200, JSON. Salary + `seniority` + `locationRestrictions` + `timezoneRestrictions` + `categories`. Best remote-from-CET metadata. Implied attribution ("Originally posted on Himalayas"). |
| **Jobicy** | E1 | ✅ | none | none stated | ✅ 200, JSON, 30 items. `count`/`geo`(=`europe`)/`industry`/`tag`. Open-source repo. Smaller board. |
| **Arbeitnow** | E1 | ✅ | none | "reasonable", CORS on | ✅ 200, JSON `data[]`. `remote`, `tags`, `job_types`, `location`. The one genuinely free DACH/EU feed. |
| **The Muse** | E2 | ✅ | optional free key | **500/hr no key · 3,600/hr with key** | ✅ 200 — **but endpoint moved: use `/api/public/jobs`; `/api/public/v2/jobs` now 404.** `total` ≈ 411k. Categories "Project Management", "Operations"; `level` filter. |
| **Reed.co.uk** | E2 | ✅ (401, alive) | free key (HTTP Basic) | "generous", undocumented | UK only. `minimumSalary`, `permanent`, `fullTime`. |
| **Findwork.dev** | E2 | ✅ (401, alive) | free token header | light, undocumented | Tech-only. `remote=true`, `employment_type`, `ordering=-date_posted`. |
| **Bundesagentur für Arbeit "Jobsuche"** | E2 | ⬜ (header can't be set by fetch tool) | header `X-API-Key: jobboerse-jobsuche` (static, public, no registration) | ~1,000 req/hr (reverse-engineered) | `rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v6/jobs`. Documented in `github.com/bundesAPI/jobsuche-api`. **Strongest untapped lead for real German coverage.** |
| **Landing.jobs** | E1 | ✅ | none for the public list | not published | ✅ `landing.jobs/api/v1/jobs` → 200, ~16 live listings, salary ranges. **Resolves the old "verify" flag — alive & free.** Iberia + remote. |
| **datos.gob.es apidata** | E1 | ✅ | none | open | **Not a vacancy source** — labour statistics only. Context only. |
| **Jooble** | E2 | ⬜ (form-gated) | free key via web form | **~500 requests LIFETIME per key**, one per country domain, POST | Spot-use only, not a poller. |
| **Careerjet** | E7 | ✅ (HTTP-only host) | approved partner `affid` | frequency limits | Must render results to end users. Not worth it for a private tool. |
| **Talent.com** | E7 | ⬜ | publisher program (CPC-paid) | — | Skip unless paying for backfill. |
| **USAJobs** | E2 | ✅ (401, alive) | free key | per-`User-Agent` | US-federal only → needs US work auth. Irrelevant. |
| **Job-Room / arbeit.swiss v1** | E7 | ✅ (401, alive) | "credentials on request" (SECO) | publication-oriented, limited read | Swiss equivalent of France Travail. Email to test read endpoint. |
| **Working Nomads API** (`/api/exposed_jobs/`) | X | ❌ | — | — | No response; no feed link on site; `/jobsrss` 404. **Dead.** |

## 2. RSS feeds

| Source | Ease | Status | Endpoint | Notes |
|---|---|---|---|---|
| **France Travail RSS** | E3 | ✅ | `recrute.francetravail.org/handlers/offerRss.ashx?LCID=1036&Rss_*` | ✅ 200, RSS 2.0, 20 items. `Rss_JobFamily` (Conseil, Gestion de projet, SI…), `Rss_SalaryRange` (to €69k+), region. Scope = FT's own vacancies only. |
| **We Work Remotely** category feeds | E3 | ✅ | `weworkremotely.com/categories/remote-product-jobs.rss` · `.../remote-management-and-finance-jobs.rss` | ✅ 200, RSS 2.0. `expires_at` field useful for auto-pruning. Only integration path (no REST API). |
| **Jobspresso** | E3 | ✅ | `jobspresso.co/feed/?post_type=job_listing` | ✅ 200, RSS 2.0, 10 items, updated hourly. Low volume. |
| **NoDesk** | E3 | ⚠️ live, probe 403 | `nodesk.co/remote-jobs/index.xml` | Feed confirmed maintained (updates hourly). `operations`/`product` categories. |
| **Tecnoempleo** | E3 | ⚠️ landing page only | `tecnoempleo.com/ofertas-empleo-rss.php` (52 province feeds via `?pr=` + per-saved-search feeds) | Advertised feature. Still need exact role×city feed URL from a live search. Best free structured Spanish tech source. |
| **Trovit.es** | E3 | ⚠️ | per-search RSS via the alert UI on `empleo.trovit.es` | Aggregator; heavy overlap; dedupe hard. |
| **InfoJobs `trabajos.feed`** | E6 | ❌ (HTTP 456 reproduced) | `infojobs.net/trabajos.feed?keyword=…&provinceIds=…` | Actively bot-blocks. Sanctioned route = OAuth REST API (`api.infojobs.net`, approval-gated, 2026 status unverified). |
| **Working Nomads RSS** | X | ❌ | — | No feed link anywhere; `/jobsrss` 404. Dead. |
| **Keljob / Cadremploi / RegionsJob RSS** | ❓ | ⬜ assume gone | — | No current feed URL found; HelloWork Group exposes JSON only for a recruiter's own jobs. |
| **Jobatus.es** | E3? | ⬜ probe refused | per-search RSS (historic) | Only worth it if the feed URL proves stable. |

## 3. ATS public endpoint patterns — all ✅ confirmed unauthenticated

| ATS | Pattern | Proof | Notes |
|---|---|---|---|
| **Greenhouse** | `boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true` | ✅ `stripe` → 200, `jobs[]` 300+ | Also `job-boards.greenhouse.io/{token}` for the human page. Token ≠ always the obvious slug. |
| **Lever** | `api.lever.co/v0/postings/{co}?mode=json` | ✅ `leverdemo` → 200, 16 items | Filters: `team`, `location`, `commitment`, `level`. |
| **Ashby** | `api.ashbyhq.com/posting-api/job-board/{co}` | ✅ `ramp` → 200, `jobs[]` | `?includeCompensation=true`. No search/filter — returns all. |
| **Recruitee** | `{co}.recruitee.com/api/offers/` | ✅ `vandebron` → 200, `offers[]` | Full description HTML in list response. |
| **Personio** | `{co}.jobs.personio.de/xml?language=en` | ✅ `personio` → 200, `<workzag-jobs>` | `language=` de/en/fr/es/… Common in DACH SMEs. |
| **Teamtailor** | `{tenant}.teamtailor.com/jobs.rss` | ✅ `career` → 200, RSS 2.0, `tt:` namespace | Free, no token. (Separate paid JSON API also exists.) |
| **Workable** (widget) | `apply.workable.com/api/v1/widget/accounts/{acct}?details=true` | ✅ `huggingface` → 200, `jobs[]` 6 | No filtering. |
| **SmartRecruiters** | `api.smartrecruiters.com/v1/companies/{companyId}/postings` | ⚠️ envelope valid (`totalFound`/`content`) but returns 0 to our probe IP | Works from a real client for customers who enabled the public feed (Bosch, Visa, McDonald's, Square, Atlassian, Delivery Hero confirmed public). Tier-dependent, off by default. |

**Seeding tokens:** `jobspipe.dev/sources`, `atsfeeds.com`, `fantastic.jobs`, and GitHub "ATS company token" lists.

## 4. Niche role boards

| Source | Ease | Status | Notes |
|---|---|---|---|
| **Product Ops Job Board** (jennywanger) | X | ❌ | Page reads *"The Product Ops Job Board Has Closed."* Newsletter only. |
| **Pallet** (meta-strategy) | X | ❌ | **Pallet shut its job-board product 2024-04-27.** "Point one scraper at many Pallet boards" is dead. |
| **Lenny's Jobs** | E6 | ⚠️ 403 | Moved to `lennysjobs.com`, now "Lenny × TrueUp" (TrueUp-powered, not Pallet). Bot-blocked from our IP. |
| **Mind the Product Jobs** | E5 | ✅ (JS) | Moved to `mindtheproduct.com/jobs`; JS-rendered custom platform, "Load more" button, **no RSS/feed/sitemap**. |
| **Scrum.org job board** | X | ❌ | **Scrum.org has no job board** and never did. `/careers` = their own hiring. |
| **Scrum Alliance — AgileCareers** | E4 | ⚠️ DNS-blocked from probe | Live on `scrumalliance.careerwebsite.com` (YM Careers). Server-rendered, scrapeable. `?rss=1` is **not** the feed param — needs the real RSS URL from the site. |
| **Agile Alliance — Career Center** | E4 | ✅ | `careers.agilealliance.org` — ColdFusion, server-rendered HTML, no visible RSS. Scrape. |
| **PMI Career Central** | ⬜ | ⚠️ DNS-blocked from probe | `careers.pmi.org` — needs an external check (Naylor/YM platform, feed may exist). |
| **4dayweek.io** | E4 | ✅ | `4dayweek.io/remote-jobs` — server-rendered, ~7,500 jobs, no anti-bot, no API/RSS/sitemap. |
| **Jobgether** | E4/E5 | ✅ | Astro marketing + client app; no API/RSS; freemium match-score. |
| **DailyRemote** | E4 | ✅ | Server-rendered + JS filter; no RSS/API; has a Product Operations category page. |
| **Braintrust — Agile** | ⬜ | ⬜ | Marketing page at `usebraintrust.com/job-boards/agile`; jobs live on `app.usebraintrust.com` — **API not yet checked**. |
| **Dynamite Jobs** | E4 | ✅ | Server-rendered, no feed/API, partial login wall. |
| **Remote Rocketship** | E6 | ❌ | 403 bot-block. Next.js SPA, no API, partial paywall. |
| **`remote-es/remotes` (GitHub)** | E4 | ✅ | `raw.githubusercontent.com/remote-es/remotes/master/README.md` → 200, ~400 companies, plain markdown. Parse for careers-page links. |
| **Scrum League "vivier d'emplois"** | ⬜ | ⬜ | Not yet checked. |
| **FrenchProduit** | ⬜ | ⬜ | Not yet checked. |
| **Product-Led Alliance** | ⬜ | ⬜ | Not yet checked. |
| **Product School job board** | ⬜ | ⬜ | Not yet checked. |
| **Women in Product** | ⬜ | ⬜ | Not yet checked. |
| **Reforge job board** | ⬜ | ⬜ | Not yet checked (membership-gated; free "laid-off" community has a board). |

## 5. Hard-access boards — ⬜ NOT YET CHECKED

Whole section pending (Agent B stalled before reaching it):
LinkedIn Jobs · Indeed ES/FR · Glassdoor · Welcome to the Jungle · Wellfound · APEC ·
HelloWork · Cadremploi · jobs.ch / jobup.ch · SEPE/Empléate (is the unauthenticated Solr endpoint real?) ·
Manfred · JobFluent · Ticjob.
_Prior research (`MASTER.md` Tier 5) already rates these E6/E7 — this pass was to confirm current status._

## 6. BCN 500+ companies — 5 of ~70 resolved

| Company | ATS | Token/slug | Ease | Endpoint |
|---|---|---|---|---|
| **Typeform** | Greenhouse | `typeform` | E1 | `boards-api.greenhouse.io/v1/boards/typeform/jobs` |
| **Wallapop** | Greenhouse | `wallapop` | E1 | `boards-api.greenhouse.io/v1/boards/wallapop/jobs` (all Barcelona) |
| **New Relic** | Greenhouse | `newrelic` | E1 | `boards-api.greenhouse.io/v1/boards/newrelic/jobs` |
| **Glovo** (→ Delivery Hero) | SmartRecruiters | `DeliveryHero` | E1 | `api.smartrecruiters.com/v1/companies/DeliveryHero/postings` (983 postings) |
| **TravelPerk** (→ "Perk") | Ashby | `perk` | E1 | `api.ashbyhq.com/posting-api/job-board/perk` |

**Ruled out (obvious slugs don't work — need another look):** Factorial (not GH/Ashby `factorial`/`factorialhr`), Preply (not GH `preply`), Docplanner (not GH `docplanner`), Criteo (SmartRecruiters slug/case wrong).

**~65 companies still to check** — the ★★★/★★ rows of `bcn-500-companies.md`.

---

## What's left to verify

1. Niche boards: Scrum League, FrenchProduit, Product-Led Alliance, Product School, Women in Product, Reforge, Braintrust app API.
2. The entire **hard-access** section (§5) — confirm current E6/E7 status.
3. **~65 BCN companies** — ATS + token (§6).
4. From-a-real-client re-checks of the ⚠️ rows: RemoteOK, NoDesk, Tecnoempleo item feed, SmartRecruiters postings, jobs.scrumalliance.org RSS URL, careers.pmi.org.
5. Adzuna: register key, confirm real limits + whether `/history` is in the free tier + `max_days_old`.
6. France Travail: register, confirm rate limit + best ROME codes.
7. Bundesagentur für Arbeit: confirm the static key + `~1,000/hr` with a real header request.

<!-- probe-table-start -->
| name | kind | region | ease_hint | ease_actual | http_status | block_marker | robots | notes_probe | timestamp |
|---|---|---|---|---|---|---|---|---|---|
| adzuna | api | global | E2 | E2 | 400 |  | disallowed | 400 text/html | <!DOCTYPE html> <html> <!-- This file is man | 2026-09-07T10:31 |
| france_travail | api | fr | E2 | E2 | 401 |  | disallowed | 401  | 2026-09-07T10:31 |
| remoteok | api | global | E1 | E1 |  |  |  | live but probe IP 403 (cloudflare); attribution required | 2026-09-07T10:31 |
| remotive | api | global | E1 | E1 |  |  |  | <=4 pulls/day; no republishing to 3rd parties | 2026-09-07T10:31 |
| himalayas | api | global | E1 | E1 |  |  |  | cursor pagination; salary+timezone metadata | 2026-09-07T10:31 |
| jobicy | api | global | E1 | E1 |  |  |  | geo=europe filter; open-source repo | 2026-09-07T10:31 |
| arbeitnow | api | dach | E1 | E1 |  |  |  | only genuinely free DACH/EU feed | 2026-09-07T10:31 |
| themuse | api | global | E2 | E2 |  |  |  | ENDPOINT MOVED from /v2/jobs; 3600/hr with free key | 2026-09-07T10:31 |
| reed | api | uk | E2 | E2 |  |  |  | UK only; free HTTP-Basic key | 2026-09-07T10:31 |
| findwork | api | global | E2 | E2 |  |  |  | tech-only; free token header | 2026-09-07T10:31 |
| bundesagentur | api | dach | E2 | E6 | 403 | http-403 | no-robots | 403 text/plain | 2026-09-07T10:31 |
| landing_jobs | api | es | E1 | E1 |  |  |  | alive & free; Iberia + remote | 2026-09-07T10:31 |
| jooble | api | global | E2 | E6 | 403 | cf-challenge | allowed | 403 text/html; charset=UTF-8 | <!DOCTYPE html><html lang="en | 2026-09-07T10:31 |
| france_travail_rss | rss | fr | E3 | E3 |  |  |  | Rss_JobFamily/Rss_SalaryRange filters; FT own vacancies only | 2026-09-07T10:31 |
| weworkremotely_product | rss | global | E3 | E3 |  |  |  | also remote-management-and-finance-jobs.rss | 2026-09-07T10:31 |
| jobspresso | rss | global | E3 | E3 |  |  |  | WP feed; low volume | 2026-09-07T10:31 |
| nodesk | rss | global | E3 | E3 |  |  |  | feed maintained; probe IP 403 | 2026-09-07T10:31 |
| tecnoempleo | rss | es | E3 | E3 |  |  |  | landing page only; need role-city feed URL | 2026-09-07T10:31 |
| infojobs_feed | rss | es | E6 | X |  | confirmed-dead |  | HTTP 456 bot-block reproduced; use OAuth REST API instead | 2026-09-07T10:31 |
| working_nomads | api | global | X | X |  | confirmed-dead |  | no response; no feed link on site | 2026-09-07T10:31 |
| greenhouse | ats-pattern | global | E1 | E1 |  |  |  | URL template — use --ats <company> to probe a real slug | 2026-09-07T10:31 |
| lever | ats-pattern | global | E1 | E1 |  |  |  | URL template — use --ats <company> to probe a real slug | 2026-09-07T10:31 |
| ashby | ats-pattern | global | E1 | E1 |  |  |  | URL template — use --ats <company> to probe a real slug | 2026-09-07T10:31 |
| recruitee | ats-pattern | global | E1 | E1 |  |  |  | URL template — use --ats <company> to probe a real slug | 2026-09-07T10:31 |
| personio | ats-pattern | dach | E1 | E1 |  |  |  | URL template — use --ats <company> to probe a real slug | 2026-09-07T10:31 |
| teamtailor | ats-pattern | global | E3 | E3 |  |  |  | URL template — use --ats <company> to probe a real slug | 2026-09-07T10:31 |
| workable | ats-pattern | global | E1 | E1 |  |  |  | URL template — use --ats <company> to probe a real slug | 2026-09-07T10:31 |
| smartrecruiters | ats-pattern | global | E1 | E1 |  |  |  | URL template — use --ats <company> to probe a real slug | 2026-09-07T10:31 |
| typeform | ats-company | es | E1 | E1 |  |  |  | BCN; greenhouse token typeform | 2026-09-07T10:31 |
| wallapop | ats-company | es | E1 | E1 |  |  |  | BCN; greenhouse token wallapop; all Barcelona | 2026-09-07T10:31 |
| newrelic | ats-company | es | E1 | E1 |  |  |  | BCN eng hub; greenhouse token newrelic | 2026-09-07T10:31 |
| glovo_deliveryhero | ats-company | es | E1 | E1 |  |  |  | Glovo folded into Delivery Hero; 983 postings | 2026-09-07T10:31 |
| travelperk_perk | ats-company | es | E1 | E1 |  |  |  | TravelPerk rebranded Perk; ashby slug perk | 2026-09-07T10:31 |
| remote_es_list | scrape | es | E4 | E4 |  |  |  | ~400 companies; plain markdown; parse careers links | 2026-09-07T10:31 |
| mindtheproduct_jobs | scrape | global | E5 | E5 |  |  |  | JS-rendered; no RSS/feed/sitemap | 2026-09-07T10:31 |
| scrumalliance_agilecareers | scrape | global | E4 | E4 |  |  |  | YM Careers platform; DNS blocked from probe IP; find real RS | 2026-09-07T10:31 |
| agilealliance_careers | scrape | global | E4 | E4 |  |  |  | ColdFusion server-rendered; no RSS visible | 2026-09-07T10:31 |
| 4dayweek | scrape | global | E4 | E4 |  |  |  | ~7500 jobs; no anti-bot; no API/RSS | 2026-09-07T10:31 |
| remoterocketship | scrape | global | E6 | X |  | confirmed-dead |  | 403 bot-block; partial paywall | 2026-09-07T10:31 |
| productops_jobboard | scrape | global | X | X |  | confirmed-dead |  | The Product Ops Job Board Has Closed | 2026-09-07T10:31 |
| pallet_meta | scrape | global | X | X |  | confirmed-dead |  | Pallet shut job-board product 2024-04-27 | 2026-09-07T10:31 |
| scrum_org_board | scrape | global | X | X |  | confirmed-dead |  | Scrum.org has no job board | 2026-09-07T10:31 |
| scrum_league | community | fr | E4 | E4 | 206 |  | allowed | 206 text/html; charset=UTF-8 | <!DOCTYPE html> <!--[if IE 9  | 2026-09-07T10:31 |
| frenchproduit | community | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!doctype html> <html class=" | 2026-09-07T10:31 |
| reforge_jobs | community | global | E7 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="e | 2026-09-07T10:31 |
| linkedin_jobs | scrape | global | E6 | X | 999 | http-999 | disallowed | 999 text/html | <html><head> <script type="text/javascript"> | 2026-09-07T10:31 |
| indeed_es | scrape | es | E6 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html     dir | 2026-09-07T10:32 |
| wttj | scrape | fr | E6 | E4 | 202 |  | no-robots | 202 text/html; charset=UTF-8 | 2026-09-07T10:32 |
| apec | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html;charset=UTF-8 | <!doctype html> <html class="n | 2026-09-07T10:32 |
| jobs_ch | scrape | dach | E6 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!doctype html> <html lang="d | 2026-09-07T10:32 |
| sepe_empleate | scrape | es | E4 | E4 | 206 |  | allowed | 206 text/html | <!DOCTYPE html><html lang="es" id="ng-app" d | 2026-09-07T10:32 |
| manfred | scrape | es | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="es | 2026-09-07T10:32 |
| jobfluent | scrape | es | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="e | 2026-09-07T10:32 |
| infojobs_api | api | es | E2 | E2 | 401 |  | no-robots | 401 application/json | {"error":"102","error_description":"C | 2026-09-07T11:01 |
| keljob | rss | fr | E3 | X | 0 | ssl-error | no-robots | ssl-error: HTTPSConnectionPool(host='www.keljob.com', port=4 | 2026-09-07T11:01 |
| jobatus | rss | es | E3 | X | 0 | request-error | no-robots | error: HTTPSConnectionPool(host='www.jobatus.es', port=443): | 2026-09-07T11:02 |
| pmi_career_central | scrape | global | E4 | X | 0 | dns-failure | no-robots | DNS failure | 2026-09-07T11:02 |
| lennys_jobs | scrape | global | E6 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en | 2026-09-07T11:02 |
| dailyremote | scrape | global | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="e | 2026-09-07T11:02 |
| braintrust_agile | scrape | global | E5 | X | 403 | connection-error | no-robots | connection error: ('Connection aborted.', BadStatusLine('ips | 2026-09-07T11:02 |
| remotefr | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html | <!DOCTYPE html> <html lang="fr">   <head>    | 2026-09-07T11:02 |
| jobs_makesense | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!doctype html> <html data-n- | 2026-09-07T11:02 |
| dynamite_jobs | scrape | global | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="e | 2026-09-07T11:02 |
| product_school_jobs | scrape | global | E4 | X | 404 | http-404 | allowed | 404 text/html; charset=utf-8 | <!DOCTYPE html><html id="__ne | 2026-09-07T11:02 |
| glassdoor | scrape | global | E6 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="es | 2026-09-07T11:02 |
| wellfound | scrape | global | E6 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en | 2026-09-07T11:02 |
| hellowork | scrape | fr | E4 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="f | 2026-09-07T11:02 |
| cadremploi | scrape | fr | E4 | E4 | 206 |  | allowed | 206 text/html;charset=ISO-8859-15 | <!DOCTYPE html> <html la | 2026-09-07T11:02 |
| job_room_swiss | api | ch | E2 | E2 | 401 |  | allowed | 401 application/problem+json | {"type":"https://job-room.ch/ | 2026-09-07T11:02 |
| malt_es | scrape | es | E4 | E5 | 200 |  | allowed | 200 text/html;charset=utf-8 | <!DOCTYPE html><html  lang="es | 2026-09-07T11:02 |
| malt_fr | scrape | fr | E4 | E5 | 200 |  | allowed | 200 text/html;charset=utf-8 | <!DOCTYPE html><html  lang="fr | 2026-09-07T11:02 |
| free_work_fr | scrape | fr | E4 | X | 0 | dns-failure | no-robots | DNS failure | 2026-09-07T11:02 |
| shakers | scrape | es | E4 | E4 | 200 |  | allowed | 200 text/html | ï»¿<!DOCTYPE html> <html lang="en" xmlns="h | 2026-09-07T11:03 |
| freelancermap_rss | rss | global | E3 | X | 404 | http-404 | allowed | 404 text/html; charset=UTF-8 | <!DOCTYPE html> <html xmlns=" | 2026-09-07T11:03 |
| thiga | ats-company | fr | E1 | E1 | 200 |  | allowed | 200 application/json; charset=utf-8 | 2026-09-07T11:03 |
| hubvisory | ats-company | fr | E1 | X | 404 | http-404 | allowed | 404 application/json | {"status":404,"error":"Job not found" | 2026-09-07T11:03 |
| trovit | rss | es | E3 | E6 | 403 | http-403 | no-robots | 403 text/html | <!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 | 2026-09-07T12:03 |
| jobgether | scrape | global | E4 | E4 | 200 |  | allowed | 200 text/html | <!DOCTYPE html><html lang="en" class="scroll | 2026-09-07T12:03 |
| ticjob | scrape | es | E4 | E4 | 200 |  | allowed | 200 text/html;charset=UTF-8 | <!DOCTYPE html> <html lang="es | 2026-09-07T12:03 |
| working_nomads_rss | rss | global | E3 | E6 | 200 | captcha | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html>  <html lang=" | 2026-09-07T12:03 |
| kairosds | ats-company | es | E1 | E4 | 200 |  | allowed | 200 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="e | 2026-09-07T12:03 |
| paradigma_digital | scrape | es | E4 | E4 | 200 |  | allowed | 200 text/html | <!DOCTYPE html> <html lang="es">     <head>  | 2026-09-07T12:03 |
| sngular | scrape | es | E4 | X | 404 | http-404 | disallowed | 404 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="e | 2026-09-07T12:03 |
| preply | ats-company | es | E1 | X | 404 | http-404 | allowed | 404 application/json | {"status":404,"error":"Job not found" | 2026-09-07T12:03 |
| cabify | ats-company | es | E1 | X | 404 | http-404 | allowed | 404 application/json; charset=utf-8 | {"ok":false,"error":"D | 2026-09-07T12:03 |
| red_points | ats-company | es | E1 | X | 404 | http-404 | allowed | 404 application/json | {"status":404,"error":"Job not found" | 2026-09-07T12:03 |
| wallbox | ats-company | es | E1 | E1 | 200 |  | disallowed | 200 application/json; charset=utf-8 | 2026-09-07T12:03 |
| gitlab | ats-company | global | E1 | E1 | 200 |  | allowed | 200 application/json | 2026-09-07T12:03 |
| automattic | ats-company | global | E1 | X | 404 | http-404 | allowed | 404 application/json | {"status":404,"error":"Job not found" | 2026-09-07T12:03 |
| remote_com | ats-company | global | E1 | E1 | 200 |  | allowed | 200 application/json | 2026-09-07T12:04 |
| deel | ats-company | global | E1 | X | 404 | http-404 | allowed | 404 application/json | {"status":404,"error":"Job not found" | 2026-09-07T12:04 |
| n26 | ats-company | global | E1 | E1 | 200 |  | allowed | 200 application/json | 2026-09-07T12:04 |
| revolut | ats-company | global | E1 | X | 404 | http-404 | allowed | 404 application/json | {"status":404,"error":"Job not found" | 2026-09-07T12:04 |
| qonto | ats-company | fr | E1 | X | 404 | http-404 | allowed | 404 application/json | {"status":404,"error":"Job not found" | 2026-09-07T12:04 |
| dataiku | ats-company | fr | E1 | E1 | 200 |  | allowed | 200 application/json | 2026-09-07T12:04 |
| contentsquare | ats-company | fr | E1 | X | 404 | http-404 | allowed | 404 application/json | {"status":404,"error":"Job not found" | 2026-09-07T12:04 |
| aircall | ats-company | fr | E1 | X | 404 | http-404 | allowed | 404 application/json | {"status":404,"error":"Job not found" | 2026-09-07T12:04 |
| back_market | ats-company | fr | E1 | X | 404 | http-404 | allowed | 404 application/json; charset=utf-8 | {"ok":false,"error":"D | 2026-09-07T12:04 |
| doctolib | ats-company | fr | E1 | E1 | 200 |  | allowed | 200 application/json | 2026-09-07T12:04 |
| blablacar | ats-company | fr | E1 | X | 404 | http-404 | allowed | 404 application/json | {"status":404,"error":"Job not found" | 2026-09-07T12:04 |
| mirakl | ats-company | fr | E1 | E1 | 200 |  | allowed | 200 application/json | 2026-09-07T12:04 |
| payfit | ats-company | fr | E1 | X | 404 | http-404 | allowed | 404 application/json | {"status":404,"error":"Job not found" | 2026-09-07T12:04 |
| comet | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- This site | 2026-09-07T12:04 |
| lehibou | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html;charset=utf-8 | <!DOCTYPE html><html  lang="fr | 2026-09-07T12:04 |
| talent_com_fr | scrape | fr | E7 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="es | 2026-09-07T12:13 |
| jobijoba | scrape | fr | E7 | E4 | 200 |  | allowed | 200 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="f | 2026-09-07T12:13 |
| jobrapido_fr | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html; utf-8=;charset=UTF-8 | <!DOCTYPE html> <html  | 2026-09-07T12:13 |
| indeed_fr | scrape | fr | E6 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html     dir | 2026-09-07T12:13 |
| regionsjob | scrape | fr | E4 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="f | 2026-09-07T12:13 |
| chooseyourboss | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html> <head> | 2026-09-07T12:13 |
| lesjeudis | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="fr | 2026-09-07T12:13 |
| meteojob | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html xmlns=" | 2026-09-07T12:13 |
| jobteaser | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><html data-sta | 2026-09-07T12:13 |
| les_pepites_tech | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="f | 2026-09-07T12:13 |
| la_french_tech | community | fr | E4 | E4 | 206 |  | allowed | 206 text/html; charset=UTF-8 | <!doctype html> <html lang="f | 2026-09-07T12:13 |
| collective_work | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- Last Publ | 2026-09-07T12:13 |
| 404works | scrape | fr | E4 | E5 | 200 |  | allowed | 200 text/html; charset=UTF-8 | <!doctype html> <html lang="f | 2026-09-07T12:13 |
| cremedelacreme | scrape | fr | E5 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- Last Publ | 2026-09-07T12:13 |
| scrum_fr | community | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="f | 2026-09-07T12:13 |
| agile_france | community | fr | E4 | E4 | 206 |  | no-robots | 206 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="f | 2026-09-07T12:13 |
| meetup_cara_lyon | community | fr | E4 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en | 2026-09-07T12:13 |
| meetup_agile_paris | community | fr | E4 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en | 2026-09-07T12:13 |
| meetup_scrum_paris | community | fr | E4 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en | 2026-09-07T12:14 |
| meetup_safe_paris | community | fr | E4 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en | 2026-09-07T12:14 |
| licorne_society | agency | fr | E4 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!DOCTYPE html><html lang="fr | 2026-09-07T12:14 |
| lity | agency | fr | E4 | E5 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="fr | 2026-09-07T12:14 |
| wefiit | agency | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- Last Publ | 2026-09-07T12:14 |
| monsieur_guiz | agency | fr | E4 | X | 0 | ssl-error | no-robots | ssl-error: ('Connection aborted.', ConnectionResetError(1005 | 2026-09-07T12:14 |
| millenials_io | agency | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- Last Publ | 2026-09-07T12:14 |
| ageelink | agency | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="f | 2026-09-07T12:14 |
| hibyrd | agency | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html>  <html>  <hea | 2026-09-07T12:14 |
| urban_linker | agency | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=UTF-8 | <!doctype html> <html lang="f | 2026-09-07T12:14 |
| aravati | agency | fr | E4 | E4 | 206 |  | allowed | 206 text/html; charset=UTF-8 | <!doctype html> <html class=" | 2026-09-07T12:14 |
| getpro | scrape | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><html data-dpl | 2026-09-07T12:14 |
| hays_fr | agency | fr | E4 | E5 | 200 |  | allowed | 200 text/html;charset=UTF-8 | <!DOCTYPE html> | 2026-09-07T12:14 |
| robert_walters_fr | agency | fr | E4 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!DOCTYPE HTML> <html lang="f | 2026-09-07T12:14 |
| pagepersonnel_fr | agency | fr | E4 | E4 | 200 |  | allowed | 200 text/html; charset=UTF-8 | <!DOCTYPE html><html lang="fr | 2026-09-07T12:14 |
| jobscout24_ch | scrape | ch | E6 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!DOCTYPE html> <html lang=" | 2026-09-07T12:14 |
| joinup_ch | scrape | ch | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en | 2026-09-07T12:14 |
| swissdevjobs_ch | scrape | ch | E4 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!doctype html><html><head><t | 2026-09-07T12:14 |
| emploi_romandie | scrape | ch | E4 | E6 | 403 | http-403 | allowed | 403 text/html; charset=iso-8859-1 | <!DOCTYPE HTML PUBLIC "- | 2026-09-07T12:14 |
| epfl_jobs | scrape | ch | E4 | E4 | 200 |  | allowed | 200 text/html; charset=UTF-8 | <!doctype html> <html lang="e | 2026-09-07T12:14 |
| startupticker_ch | scrape | ch | E4 | E5 | 206 |  | allowed | 206 text/html; charset=UTF-8 | <!DOCTYPE html PUBLIC "-//W3C | 2026-09-07T12:14 |
| tietalent | scrape | ch | E6 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><html translat | 2026-09-07T12:14 |
| jobtic_ch | scrape | ch | E4 | E4 | 206 |  | allowed | 206 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="f | 2026-09-07T12:15 |
| jobup_ch | scrape | ch | E6 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!doctype html> <html lang="f | 2026-09-07T12:15 |
| jooble_fr | api | fr | E2 | E6 | 403 | cf-challenge | allowed | 403 text/html; charset=UTF-8 | <!DOCTYPE html><html lang="en | 2026-09-07T12:15 |
| usajobs | api | global | E2 | E2 | 401 |  | disallowed | 401 application/problem+json; charset=utf-8 | {"type":"https | 2026-09-07T12:15 |
| careerjet | api | global | E7 | E1 | 206 |  | disallowed | 206 text/plain; charset=UTF-8 | {"error":"missing param user | 2026-09-07T12:15 |
| whatjobs | scrape | global | E7 | E6 | 403 | cf-challenge | no-robots | 403 text/html; charset=UTF-8 | <!DOCTYPE html><html lang="en | 2026-09-07T12:15 |
| talroo | scrape | global | E7 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- Last Publ | 2026-09-07T12:15 |
| product_hunt_jobs | scrape | global | X | X |  | confirmed-dead |  | Product Hunt shut its jobs board years ago; not retrievable | 2026-09-07T12:15 |
| pangian | scrape | global | X | X |  | confirmed-dead |  | site redirects to farewell page; defunct community remote bo | 2026-09-07T12:15 |
| remote_co | scrape | global | E4 | X | 0 | request-error | no-robots | error: HTTPSConnectionPool(host='remote.co', port=443): Read | 2026-09-07T12:15 |
| agileeducation_org | scrape | global | E4 | E4 | 206 |  | allowed | 206 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="e | 2026-09-07T12:15 |
| thescrummaster_uk | community | uk | E4 | E6 | 403 | http-403 | no-robots | 403 text/html | <!DOCTYPE html> <html lang="en"> <head>      | 2026-09-07T12:15 |
| hands_on_agile | community | global | E4 | E4 | 200 |  | allowed | 200 text/html; charset=UTF-8 | <!doctype html>  <!--[if lt I | 2026-09-07T12:15 |
| agile_uprising | community | global | E4 | E6 | 403 | http-403 | no-robots | 403 text/html | <!DOCTYPE html> <html lang="en"> <head>      | 2026-09-07T12:16 |
| product_led_alliance | scrape | global | E4 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!DOCTYPE html> <html lang=" | 2026-09-07T12:16 |
| women_in_product | scrape | global | E4 | E4 | 200 |  | allowed | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="e | 2026-09-07T12:16 |
| germantechjobs_de | scrape | dach | E4 | E4 | 206 |  | allowed | 206 text/html; charset=utf-8 | <!doctype html><html><head><t | 2026-09-07T12:16 |
| roche_careers | ats-company | ch | E5 | E4 | 200 |  | allowed | 200 text/html; charset=UTF-8 | <!doctype html>  <html lang=" | 2026-09-07T12:16 |
| novartis_careers | ats-company | ch | E5 | E4 | 206 |  | allowed | 206 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="e | 2026-09-07T12:16 |
<!-- probe-table-end -->
