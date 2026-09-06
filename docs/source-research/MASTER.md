# Scout — Master job-source list

_Consolidated from `spain.md` + `france.md` + `global-remote.md` (research 2026-09-06)._
_For: Steeve Ghallab — Barcelona on-site/hybrid **or** remote-from-anywhere, ~€50k+ floor._
_Roles: Product Operations Manager · Delivery Operations/Excellence · Senior Scrum Master · Agile Coach (team) · Continuous/Process Improvement (software/product)._

**~130 distinct sources** below, de-duplicated across the three regional files and grouped by how usable each is. Build order = Tier 1 → 2 → 3, then layer in 4–7.

> None of the generic aggregators filter server-side beyond a keyword string. Pull broad, then filter locally on **title + salary + remote/location**.

---

## Tier 1 — Free structured APIs (build against these first)

| Source | Endpoint | Auth | Free limits | Coverage | Role fit | Notes |
|---|---|---|---|---|---|---|
| **Adzuna** | `api.adzuna.com/v1/api/jobs/{country}/search/{page}` | free `app_id`+`app_key` (instant) | ~25/min · ~250/day · ~1k–2.5k/month (verify) | ES, FR, DE, CH, UK, US +others; aggregates many boards | **High** | Only source that natively filters *country + remote + salary_min + category*. Has historical-salary endpoint. Primary board. |
| **France Travail – Offres d'emploi v2** | `api.francetravail.io/partenaire/offresdemploi/v2/offres/search` | OAuth2 client_credentials (free) | ~3–10 req/s · ~1M/month | France (also ingests consenting partner boards) | **High** (SM/Agile strong) | Filters: `motsCles`, `codeROME`, `commune`, `salaireMin`, `publieeDepuis`, `origineOffre`. Ceiling ~1150 results/query → narrow by dept+date. |
| **RemoteOK** | `remoteok.com/api` (JSON) | none | be polite / cache | Global remote, tech skew | Med | Tags: `product`, `project-management`, `operations`. First array item is boilerplate — skip. Attribution required. |
| **Remotive** | `remotive.com/api/remote-jobs` | none | ≤2 req/min · ≤4 pulls/day | Global remote, curated | Med-High | Has `project-management` + `product` categories. |
| **Himalayas** | `himalayas.app/jobs/api` (docs `/docs/remote-jobs-api`) | none | ~24h cache | Global remote; best timezone/region metadata | Med-High | Filter by keyword, country, seniority, timezone. Salary ranges. Good "remote hireable from CET/Spain". |
| **Jobicy** | `jobicy.com/api/v2/remote-jobs` | none | none | Global remote | Low-Med | Params `count`, `geo` (`europe`), `industry`, `tag`. Smaller. |
| **Arbeitnow** | `arbeitnow.com/api/job-board-api` | none | "reasonable" | **Europe / DACH** + remote, sourced from ATSs | Med | The one genuinely free DACH feed. |
| **The Muse** | `themuse.com/api/public/v2/jobs` | optional free key | 500/hr no key · 3,600/hr with key | Global; US-heavy, some EU/remote | Med-High | Categories "Project Management", "Operations"; `level` filter. Curated, mid/senior. |
| **Reed.co.uk** | `reed.co.uk/api/1.0/search` | free key (HTTP Basic, key as user) | generous | **UK only** | Med | `minimumSalary`, `permanent`, `fullTime`. UK B2B SaaS Agile/Product. |
| **Findwork.dev** | `findwork.dev/api/jobs/` | free key (`Authorization: Token`) | light | Global, tech-only | Med | `remote=true`, `employment_type`, `ordering=-date_posted`. |
| **datos.gob.es apidata** | `datos.gob.es/es/accessible-apidata` | none | open | Spain — **labour stats only, no vacancies** | n/a | Market context only. |

**Free key but hard quota / partner-gated:** Jooble (`jooble.org/api/{key}`, POST — **~500 requests lifetime per key**, one key per country domain — spot-use only) · Careerjet (`public.api.careerjet.net/search` — needs approved partner account) · Talent.com (publisher XML/API — CPC-paid) · USAJobs (free key, US-federal only → low relevance).

---

## Tier 2 — Free RSS feeds (poll as feeds)

| Source | Feed | Coverage | Role fit | Notes |
|---|---|---|---|---|
| **Tecnoempleo** | `tecnoempleo.com/ofertas-empleo-rss.php` + per-saved-search feeds | Spain tech | **High** | Build one feed per (role × city), e.g. `/ofertas-trabajo/barcelona/scrum-master`. Salaries often shown. Best free structured Spanish source. |
| **InfoJobs** saved-search RSS | `infojobs.net/trabajos.feed?keyword=…&provinceIds=…` | Spain generalist (largest) | **High** | **Bot-blocks (HTTP 456) on naive fetch** — needs realistic headers + low frequency. |
| **France Travail** RSS | `recrute.francetravail.org/handlers/offerRss.ashx?LCID=1036&Rss_*` | France (FT's own vacancies) | Med | Filters: `Rss_JobFamily` (Conseil, Gestion de projet, SI…), `Rss_SalaryRange` (bands to €69k+), region. No auth. Complement to the API. |
| **We Work Remotely** | `weworkremotely.com/categories/remote-management-and-finance-jobs.rss` · `.../remote-product-jobs.rss` | Global remote | Med | Use the Management & Finance + Product category feeds. |
| **Working Nomads** | per-category RSS (Management) + `workingnomads.com/remote-spain-jobs` view | Global remote, curated | Med | Also an informal JSON at `/api/exposed_jobs/` (undocumented). |
| **NoDesk** | `nodesk.co/remote-jobs/index.xml` | Global remote; `operations`, `product` categories | Low-Med | Curated, low volume. |
| **Jobspresso** | `jobspresso.co/feed/?post_type=job_listing` | Global remote, tech/creative | Low-Med | WP Job Manager. |
| **Keljob** (FR, Figaro) | thematic RSS by job family & region | France generalist (~500k) | Med | One of the few mainstream FR boards with real RSS — **verify current URLs**. |
| **Jobatus.es / Trovit.es** | per-search RSS | Spain aggregators | Low-Med | Heavy overlap with InfoJobs/Tecnoempleo — dedupe hard. |
| **Telegram** `@tecnoempleo_remoto`, `@empleostech`, "Trabajo en Remoto" | via RSSHub bridge | Spain remote tech | Low-Med | Mirrors of Tecnoempleo/others; noisy. |
| **Meetup** per-group event RSS | `meetup.com/{group}/events/rss/` | hiring-adjacent networking signal | Low | Not jobs, but sponsor/organiser lists ≈ hiring companies. |

---

## Tier 3 — ATS public endpoints (per-company watch list)

All **unauthenticated GET**, return one company's published postings, no history. Maintain a list of company tokens/slugs. Cache and space requests.

| ATS | Public endpoint pattern | Format |
|---|---|---|
| **Greenhouse** | `boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true` | JSON |
| **Lever** | `api.lever.co/v0/postings/{company}?mode=json` (filters: `team`, `location`, `commitment`, `level`) | JSON |
| **Ashby** | `api.ashbyhq.com/posting-api/job-board/{company}?includeCompensation=true` | JSON |
| **Recruitee** | `{company}.recruitee.com/api/offers/` | JSON |
| **Workable** (widget) | `apply.workable.com/api/v1/widget/accounts/{account}?details=true` | JSON |
| **SmartRecruiters** | `api.smartrecruiters.com/v1/companies/{companyId}/postings` (only if customer enabled it — tier-dependent) | JSON |
| **Teamtailor** | per-company XML feed (customer must activate + share URL); or JSON API with free "Public Read" key | XML / JSON |
| **Personio** | `{company}.jobs.personio.de/xml?language=en` (some on `.com`) | XML |

**Shortcut:** third-party catalogues (fantastic.jobs, atsfeeds.com, jobspipe.dev/sources, GitHub "ATS company token" lists) publish which company uses which ATS + token.

### Seed company list (verify ATS + token for each)

**Barcelona HQ / Spain SaaS & marketplaces:** TravelPerk, Factorial, Typeform, Glovo, Wallapop, Red Points, Preply, Docplanner, SeQura, Adevinta, Wallbox, Cabify (Madrid), Idealista (Madrid), Amadeus (Madrid — Workday, hard).
**Spain Agile/Product consultancies (hire the 5 roles continuously):** Thiga (`api.lever.co/v0/postings/thiga`), Kairós DS, Paradigma Digital, Netmind (posts via InfoJobs), Sngular, Xsfera, Agilar, Improving, The Agile Monkeys, Runroom.
**Spain banking/pharma (SAFe shops, Workday/SF — hard):** CaixaBank Tech, BBVA, Santander Digital, Grifols, Almirall, Werfen, Roche Diagnostics (Sant Cugat), Novartis (Barcelona DDIT), Nestlé/Nespresso (BCN).
**France SaaS:** Dataiku, Contentsquare, Mirakl, Aircall, Payfit, Pennylane, Spendesk, ManoMano, Back Market, Ledger, Doctolib, Hubvisory (`boards-api.greenhouse.io/v1/boards/hubvisory/jobs`).
**France fintech/travel/logistics/insurance:** Qonto, Alma, Swan, BlaBlaCar, Shippeo, Sennder FR, Exotec, Alan, AXA (Workday), Société Générale (dedicated Agile/Scrum Master careers section).
**Remote-first (recur on `remote-es/remotes`):** GitLab, Automattic, Zapier, Remote.com, Deel, N26, Revolut, Qonto.
**DACH life-sciences (GxP fit — mostly Workday/SF/SmartRecruiters):** Roche (Basel), Novartis, Lonza, Sandoz (SmartRecruiters — check public feed), CSL Behring, Alcon, Galderma.

---

## Tier 4 — Niche role-specific boards & community job pools

| Source | URL | Access | Role fit | Notes |
|---|---|---|---|---|
| **Product Ops Job Board (Jenny Wanger)** | `jennywanger.com/job-board/` | scrape (static, curated) | **High** | 100% Product Operations. Zero noise. Single most on-target source for role #1. |
| **Mind the Product — Jobs** | `jobs.mindtheproduct.com` | scrape; RSS to verify | **High** | Largest product community; Product Ops appears regularly. |
| **Scrum.org — job board** | scrum.org | scrape | **High** | Best signal-to-noise for Scrum Master / Agile Coach. |
| **Scrum Alliance — AgileCareers** | `jobs.scrumalliance.org` | scrape (YM Careers platform — may expose XML feed, verify) | **High** | Purpose-built for SM / PO / Agile Coach. |
| **Agile Alliance — Career Center** | `careers.agilealliance.org` | scrape (same platform family) | **High** | Regular new postings. |
| **Scrum League — "vivier d'emplois agile"** | `scrum-league.org/…/vivier-demplois-agile/` | scrape (small site) | **High** | FR Agile community job pool — SM/PO/Coach, salaried + freelance. |
| **FrenchProduit** | `frenchproduit.com` + Meetup + Slack | community / newsletter | **High** | The French product community — best informal channel for Product Ops (FR). |
| **`remote-es/remotes` (GitHub)** | `raw.githubusercontent.com/remote-es/remotes/master/README.md` | parse markdown | **High** (as filter) | ~400 companies hiring fully-remote on **Spanish contracts**. Use to seed the Tier-3 watch list. Forks: mrmilu/remotes-es. |
| **PMI Career Central** | `careers.pmi.org` | scrape (Naylor/YM — feed to verify) | Med | Delivery Manager / RTE / program roles. |
| **Product-Led Alliance / Product School / Women in Product** | respective sites | scrape; newsletters | Med | Product Ops in PLG orgs; browse free, no API. |
| **Reforge** community `#job-post` | reforge.com | membership-gated (free laid-off community has a board) | Med-High | Senior product/growth incl. Product Ops. |
| **Lenny's Jobs** | `lennys-jobs.pallet.com` | Pallet SPA — JSON backend scrapeable | Med-High | Vetted, no ghost jobs. |
| **Pallet (meta)** | `pallet.com` | one scraper pattern → 450+ community boards | Med | Reverse-engineer once, point at many product/creator community boards. |
| **DailyRemote — Product Operations category** | `dailyremote.com/remote-product-jobs` | scrape | Low-Med | Has a dedicated Product Operations page. |
| **Braintrust — Agile jobs** | `usebraintrust.com/job-boards/agile` | scrape (JS) | Med | Remote Agile contracts, US skew. |
| **Hands-on Agile Slack + "Food for Agile Thought" newsletter** | age-of-product.com | manual / newsletter | Med-High | High-quality Agile audience (Stefan Wolpers). Roles shared ad hoc. |
| **RemoteFR** | `remotefr.com` | newsletter; RSS to verify | Med | 100% remote French tech roles. |
| **jobs_that_makesense** | `jobs.makesense.org` | scrape | Low-Med | Impact/health orgs; "transformation" category. |

---

## Tier 5 — High content, hard access (manual browse + saved email alerts)

| Source | Why blocked | Use |
|---|---|---|
| **LinkedIn Jobs** (ES/FR/global) | No public Jobs API (Talent Solutions partner-only); aggressive anti-bot; ToS | Densest pool for all 5 roles — especially Product Ops. Saved job alerts → email. |
| **Indeed** (ES/FR) | Publisher API killed 2023; Cloudflare + behavioural anti-bot | Browse + email alerts only. |
| **Glassdoor** | API closed | Browse; overlaps Indeed. |
| **Welcome to the Jungle** (incl. old Otta) | No official API; paid 3rd-party (Mantiks, Parse.bot); JS SPA + anti-bot | Best editorial coverage of FR/EU tech incl. Product Ops. Account alerts. |
| **Wellfound (AngelList)** | Legacy API retired; login wall + Cloudflare | Startup Product Ops / delivery. Manual or paid scraper. |
| **APEC** (FR cadres) | No public read API; XML export only "par convention"; ADEP is post-only | ~60k cadre offers — best FR mid/senior board. Scrape or licensed aggregator. |
| **HelloWork / RegionsJob / LesJeudis / ChooseYourBoss / Cadremploi / Meteojob** (FR) | No search API; recruiter feeds = own jobs only | Server-rendered, more scrapeable than WTTJ/Indeed. Check Cadremploi/RegionsJob for legacy RSS. |
| **jobs.ch / jobup.ch / JobScout24** (CH, JobCloud) | Partner/paid feed; ApplyWith SDK is apply-only; strong anti-bot | Primary CH / Suisse Romande boards. Scrape or licensed feed. |
| **Job-Room / arbeit.swiss** (CH gov) | API credentials on request; publication-oriented | Test `api.job-room.ch/jobAdvertisements/v1` for a read/search endpoint. |
| **SEPE / Empléate** (ES gov) | No API, no open vacancy dataset (stats only) | Scrape the portal (reported unauthenticated Solr endpoint — verify nationwide) or email alerts. |
| **Manfred, JobFluent, Landing.jobs, Ticjob, Domestika, itnig** (ES) | No public API (Landing.jobs had one — verify) | Low anti-bot — scrape listing pages. Manfred + JobFluent are high role-fit for BCN. |
| **Jobgether, Remote Rocketship, Dynamite Jobs, 4dayweek.io** | No API/RSS | Manual saved searches or paid Apify. |

---

## Tier 6 — Specialist recruiters / agencies (monitor their live-roles pages)

**Spain:** Kairós DS · Paradigma Digital · Netmind · Sngular · Thiga (Lever) · Xsfera · Agilar · Krell Consulting · Grupo Digital · Michael Page ES · Hays ES · Robert Walters ES · Talent Search People · Between Technology / Aubay / Amaris / Sopra Steria / Minsait.

**France:** WeFiiT (explicit Product Ops practice) · Millenials.io (Agile Coaches/SM/PO) · Ageelink (Agile-first) · Licorne Society (all Product incl. Ops) · Lity · Monsieur Guiz (agile coaching + ops) · Hubvisory (Greenhouse board) · HiBYRD · Urban Linker · Aravati · getpro.co · Hays / Robert Walters / Michael Page / Fed IT / Expectra (contract Delivery/Transformation/PMO).

Many Spanish recruiter roles are **already captured via Tecnoempleo/InfoJobs**; several French agencies run on Greenhouse/Lever → fold into Tier 3.

---

## Tier 7 — Communities / Slack / Telegram / Meetup (manual, high-signal, low-volume)

**Slack:** BcnEng `#hiring-job-board` (~11k, Barcelona — best local channel) · Agile-Spain (`#barcelona`, job channels) · Mind the Product Slack · Hands-on Agile Slack · Agile France mailing list/Slack · Startup BCN (now paid).
**Telegram (via RSSHub bridge):** `@tecnoempleo_remoto` · `@empleostech` · "Ofertas de Teletrabajo" · "Trabajo en Remoto".
**Meetup (per-group event RSS — networking signal, Meetup API is Pro-gated):** Lean Agile Barcelona · Agile Coaches & Practitioners Unite Barcelona · Barcelona SAFe Meetup · ProductTank Barcelona · Agile Paris · Scrum et Agilité à Paris · Paris SAFe Meetup · FrenchProduit Lyon · CARA Lyon.
**Events (sponsor list ≈ hiring shortlist):** CAS (Conferencia Agile Spain) · Agile France conference · Product at Heart / ProductCamp Barcelona.

---

## Freelance / independent track (for the €70k independent option — inbound, not scraping)

Malt (ES + FR — primary) · Shakers (ES) · Free-Work (FR — dedicated "Agile Scrum" category, strong) · Comet · Collective.work · LeHibou · Crème de la Crème · 404Works · Freelancermap (RSS on project search) · Circular (→ Manfred, referral pool).

---

## Dead ends — do NOT build against these

Indeed Publisher API (killed 2023) · LinkedIn Jobs API (partner-only) · Glassdoor API (closed) · Google Cloud Talent / "Google Jobs" (no listings API) · Product Hunt Jobs (discontinued) · Pangian (site defunct) · Meetup REST/JSON/CSV feeds (retired; only per-group event RSS survives) · SEPE vacancy open-data (statistics only, no vacancies) · `getManfred/offers` GitHub wiki (deprecated, moved on-platform).

---

## Consolidated open questions (for the next research / verification pass)

1. **Adzuna** free-tier real numbers + whether historical-salary endpoint is in the free tier (verify on dashboard after signup).
2. **France Travail**: real rate limit (10 vs 3 req/s), exact monthly quota vs current CGU, and best ROME code(s) for the 5 hybrid roles (candidates `M1402`, `M1805`, `M1806`, `M1503` — keyword search may beat ROME).
3. **InfoJobs**: is new API-app registration still open in 2026, real quotas, does it expose full job search? And which headers/rate avoid the RSS HTTP 456 block + which query params `trabajos.feed` still honours.
4. **Tecnoempleo**: exact URL pattern for a role×city RSS feed vs only via the alert system.
5. **SEPE / Empléate**: is the reported unauthenticated Solr endpoint still live nationwide? ToS on automated access?
6. **RSS existence** to confirm per site: Mind the Product Jobs, Product School, Product-Led Alliance, Women in Product, Scrum Alliance AgileCareers, Agile Alliance Career Center, PMI Career Central, Keljob, Cadremploi, RegionsJob, Free-Work, RemoteFR, jobs.ch legacy.
7. **Pallet backend** JSON/RSS shape for `lennys-jobs.pallet.com` — does one scraper generalise across all Pallet community boards?
8. **SmartRecruiters public Postings API**: which target employers actually have it *enabled* (tier-dependent) — build the list empirically.
9. **Roche / Novartis** Workday `cxs` endpoints — capture exact POST payload; are Barcelona/remote-EU roles server-side filterable?
10. **Working Nomads** `/api/exposed_jobs/` — still live? Elasticsearch `/jobsapi/_search` POST as fallback.
11. **Bundesagentur für Arbeit "Jobsuche" API** (`rest.arbeitsagentur.de`, free, client-id header) — unverified lead for real German coverage.
12. **Job-Room / arbeit.swiss v1 API** — does it expose a usable read/search endpoint (not just publication)? What does "credentials on request" involve for a personal project?
13. **Landing.jobs API** — does `landing.jobs/api` still return data, free?
14. **Consultancy / scaleup ATS tokens** — resolve actual ATS + board token for Kairós DS, Sngular, Paradigma, Netmind, TravelPerk, Factorial, Typeform, Glovo, Preply, Wallapop, Cabify, BlaBlaCar, Qonto, etc.
15. **Jobicy / Himalayas** commercial-use / attribution terms before storing listings long-term.
16. **Dedup strategy** — France Travail already ingests partner boards; Adzuna/Jooble aggregate the same FR/ES boards. Need canonical-URL + (company+title+location) hashing before adding more aggregators.
17. **robots.txt / ToS** position for every scrape target (InfoJobs, SEPE, LinkedIn, Indeed, WTTJ, jobs.ch, Roche/Novartis) — record per source; keep the tool on the safe ones.
