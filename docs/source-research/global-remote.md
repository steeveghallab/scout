# Global / remote-first job-posting sources — research catalogue

_Research date: 2026-09-06. For: Steeve Ghallab (Barcelona, fully remote, English working language, ~€50k+/yr floor). Target roles: Product Operations Manager, Delivery Operations / Delivery Excellence, Senior Scrum Master, Agile Coach (team level), Continuous / Process Improvement in a software/product context._

---

## 1. Summary

This catalogue lists **60+ distinct sources** across six groups. The strongest free, machine-readable options are a small cluster of **remote-job APIs that need no key at all** (RemoteOK, Remotive, Himalayas, Jobicy, Arbeitnow, Working Nomads) plus **key-gated but genuinely free aggregator APIs** (Adzuna, The Muse, Reed, Findwork, USAJobs). Jooble and Careerjet are free but partner-gated and quota-limited. The **ATS public JSON endpoints** (Greenhouse, Lever, Ashby, Recruitee, Workable widget, SmartRecruiters, Teamtailor XML, Personio XML) are the cheapest way to monitor dozens of individual company career pages — all unauthenticated, but you must know each company's board token/slug. Indeed's Publisher API and LinkedIn's Jobs API are **both dead to new/independent developers** (Indeed shut the Publisher API in 2023; LinkedIn followed the same arc — partner-only, sales-gated). For the 5 target roles specifically, the highest-signal niche sources are Mind the Product Jobs, Scrum.org's board, Scrum Alliance AgileCareers, the Product Ops HQ / Jenny Wanger Product Ops job board, Reforge's community job channel, and Lenny's Jobs — most of these have **RSS or a scrapeable Pallet backend** rather than a documented API. DACH coverage is thin on APIs: jobs.ch, swissdevjobs.ch and germantechjobs.de have no official public API (scrape or Apify only), Arbeitnow's free API is the one real DACH feed, and Roche/Novartis run Workday-backed portals that must be scraped.

**Relevance caveat:** almost none of the generic aggregators let you filter to "Product Operations" or "Agile Coach" server-side beyond a keyword string, so expect to pull broad and filter locally on title + salary + remote flag.

---

## 2. Free job APIs (Group A) — detailed

### No key / no signup (best)

| API | Base endpoint | Auth | Free-tier limits | Geo / coverage | Historical range | Notes for the 5 roles |
|---|---|---|---|---|---|---|
| **RemoteOK** | `https://remoteok.com/api` (JSON); `https://remoteok.com/remote-jobs.rss` | None | No auth; be polite (cache). CORS on. | Global remote, tech-leaning | Current live board only (~last few weeks) | `?tag=` / `?tags=dev,product` filter. First array element is legal/attribution boilerplate — skip it. Some Agile/PM roles under `project-management`, `product`, `operations` tags. Relevance: **med**. |
| **Remotive** | `https://remotive.com/api/remote-jobs` (JSON); RSS at `https://remotive.com/remote-jobs/rss-feed` (+ per-category) | None | No key. Hard rule: **max ~2 req/min**, and they ask you to poll **≤4×/day**. Excess = blocked. | Global remote | Live board only | `?category=` (e.g. `project-management`, `product`), `?search=`, `?limit=`. Has a `project-management` and `product` category — directly useful. Relevance: **med-high**. |
| **Himalayas** | Browse: `https://himalayas.app/jobs/api` (paginated JSON). Search: documented at `https://himalayas.app/docs/remote-jobs-api`. RSS: 100 most recent. MCP server too. | None | No key. Data cached / refreshed ~every 24h. | Global remote; strong on location- & timezone-restriction metadata | Live board only | Filter by keyword, country, company slug, seniority, employment type, timezone. Salary ranges included. Good remote-Europe filtering. Relevance: **med-high**. |
| **Jobicy** | `https://jobicy.com/api/v2/remote-jobs` (JSON); RSS at `https://jobicy.com/jobs-rss-feed`; MCP server | None for the public jobs endpoint & taxonomy | No key, no account | Global remote | Live board only | Params: `count`, `geo` (e.g. `usa`, `europe`), `industry`, `tag`. Smaller board; skews marketing/dev/support. Relevance: **low-med**. |
| **Arbeitnow** | `https://www.arbeitnow.com/api/job-board-api` (JSON, paginated); UK: `https://www.arbeitnow.co.uk/api/job-board-api` | None | No auth, "reasonable" rate limits, CORS on. Also mirrored on RapidAPI ("Arbeitnow Free Job Board"). | **Europe / DACH focus** + remote; sources from ATSs | Live board only | Postman docs: `documenter.getpostman.com/view/18545278/UVJbJdKh`. Fields incl. `remote`, `tags`, `job_types`, `location`. The one real free **DACH** feed. Relevance: **med** (some Agile/PM in DE tech). |
| **Working Nomads** | Public-ish JSON via internal endpoint — historically `https://www.workingnomads.com/api/exposed_jobs/` (full curated list); site frontend also calls an internal Elasticsearch `/jobsapi/_search` (POST). No formal docs. | None observed | Undocumented; treat as scrape-grade, cache hard | Global remote, curated from other boards | Live only | Has `management` and `development` categories. Endpoint stability not guaranteed — verify before relying. Relevance: **med**. |

### Free but key-gated (register, no payment)

| API | Base endpoint | Auth | Free-tier limits | Geo / coverage | Historical range | Notes |
|---|---|---|---|---|---|---|
| **Adzuna** | `https://api.adzuna.com/v1/api/jobs/{country}/search/{page}` | `app_id` + `app_key` query params (instant, free signup at `developer.adzuna.com`) | Free tier: low-hundreds of calls/day (commonly cited ~25/min, ~250/day, ~1,000/month; contact them to raise for commercial use). 9 endpoints incl. salary histogram, historical salary, categories, "top companies". | **~20 countries incl. Spain (`es`), UK, DE, FR, US, NL, CH** | **Yes — historical salary data endpoint** (`/history`) showing salary trends over time | `what`, `where`, `distance`, `salary_min`, `full_time`, `category`, `sort_by=date`, `max_days_old`. **Best all-round primary board for this project** — covers Spain + remote + salary filter natively. Relevance: **high**. Already in the tool's stack per CLAUDE.md. |
| **The Muse** | `https://www.themuse.com/api/public/v2/jobs` | Optional `api_key` query param (free key raises limits) | **No key: 500 req/hr. With free key: 3,600 req/hr.** `X-RateLimit-*` headers returned. 20 results/page. | Global; strong US, decent EU/remote | Live board only | `page`, `category` (e.g. "Project Management", "Operations"), `level` (e.g. "Senior Level", "Management"), `location`, `company`. Curated, mid/senior-heavy — **good fit**; has a "Project Management" category. Relevance: **med-high**. |
| **Reed.co.uk** | `https://www.reed.co.uk/api/1.0/search` (+ `/jobs/{id}` for detail) | HTTP Basic — free API key as username, blank password. Free key at `reed.co.uk/developers/jobseeker`. | Free; generous undocumented limits | **UK only** (incl. UK-based remote) | Live board only | `keywords`, `locationName`, `distanceFromLocation`, `minimumSalary`, `permanent`, `fullTime`. UK remote roles that accept EU-based workers are a minority — use as a secondary. Relevance: **med** (UK B2B SaaS Agile/Product roles). |
| **Findwork.dev** | `https://findwork.dev/api/jobs/` | `Authorization: Token <key>` header; free key after signup at `findwork.dev` | Free tier; light undocumented limits | Global, **tech-only** | `date_posted` filtering supported | `search`, `location`, `remote=true`, `employment_type`, `ordering=-date_posted`. Tech job search engine; some Scrum Master / delivery / product-ops roles. Relevance: **med**. |
| **USAJobs** | `https://data.usajobs.gov/api/search` | Two headers: `User-Agent` (your email) + `Authorization-Key` (free at `developer.usajobs.gov/apirequest`) | Free public service (US OPM). Rate-limited per `User-Agent`. Search API + Code List API + **historic/archived announcements endpoints**. | **US federal government only** | **Yes — archived announcements endpoints** | US-gov roles generally require US work authorization → **low relevance** for Steeve. Included per brief as note only. Relevance: **low**. |

### Free but partner-gated / hard quota

| API | Base endpoint | Auth | Free-tier limits | Geo | Notes |
|---|---|---|---|---|---|
| **Jooble** | `https://jooble.org/api/{key}` — HTTP **POST** with JSON body (not GET) | Personal key via a short request form (name, role, email, company site, phone); free | **~500 requests total, lifetime, per key.** **One key per country domain** (jooble.org key = US listings only; need a separate key per country incl. `es.jooble.org`). | 60+ countries | Very tight quota makes it a "spot check" source, not a poller. Relevance: **med** but impractical at volume. |
| **Careerjet** | `http://public.api.careerjet.net/search` (JSON/XML). Official Python/PHP clients. | `affid` (affiliate ID) — requires a **Careerjet partner account** (`careerjet.co.uk/partners`); free | Frequency limits, liftable after they review your site. Must pass `user_ip`, `user_agent`, `url` of the results page. | Global, ~90 country/locale sites incl. Spain, DE, CH, FR | `locale_code` (e.g. `en_GB`, `es_ES`), `keywords`, `location`, `contracttype`, `contractperiod`, `pagesize`, `sort`. Designed for affiliate sites that display results to end users. Relevance: **med**. |
| **Whatjobs** | "FeedAPI" — REST, JSON or XML | Publisher account via `whatjobs.com/affiliates` | CPC-affiliate model; API access tied to being a traffic-sending publisher | Global aggregator, 500+ partner network | Built for backfill/monetisation, not personal search. Relevance: **low**. |
| **Talroo / Jobs2Careers** | Search API — docs at `docs.talroo.com/api/search` | Partner ID + API key via Talroo Publisher Program | Performance/CPC affiliate program, approval required | Mostly **US**, frontline/hourly skew | Wrong geo + wrong seniority for this profile. Relevance: **low**. |

### Deprecated / not available to independent developers (notes)

| Source | Status |
|---|---|
| **Indeed Publisher API** | **Dead.** Indeed retired the Publisher API in 2023; old keys stopped working. What remains is employer/ATS-partner posting access only. Do not build on it. |
| **LinkedIn Jobs API** | **Not available.** Same arc as Indeed — job-search/listing access is partner-only and sales-gated (aimed at ATSs / staffing platforms). No self-serve. |
| **Google Cloud Talent Solution / Google Jobs** | Not a job-listings source — it's a paid infrastructure product for building your own search over jobs you already have. The consumer "Google Jobs" widget has no public API. |
| **Glassdoor API** | Effectively closed; legacy partner API deprecated, no new access. |
| **JSearch (RapidAPI)** | Not on the brief but worth noting: a popular paid RapidAPI aggregator that proxies Google-for-Jobs results (Indeed/LinkedIn/etc.). Small free tier (~200 req/mo), then paid. Useful stopgap if a single normalized feed is wanted. |

---

## 3. ATS public endpoints (Group B) — endpoint patterns

All of these are **unauthenticated GET** and return only a single company's **published** postings. You must maintain a list of company tokens/slugs. Great for monitoring specific target employers (logistics/supply-chain tech, medtech, fintech, travel, insurance B2B SaaS). No historical data — live board only. Rate-limited at the source; cache and space out requests.

| ATS | Public endpoint pattern | Auth | Format | Notes |
|---|---|---|---|---|
| **Greenhouse** | `https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs` — add `?content=true` for full description HTML + departments/offices. Single job: `.../jobs/{id}`. | None | JSON | `jobs[]` with `title`, `location.name`, `updated_at`, `absolute_url`, `metadata`. Also `/departments`, `/offices`. Most widely used ATS among scale-ups. Board token = the slug in `boards.greenhouse.io/<token>`. |
| **Lever** | `https://api.lever.co/v0/postings/{company}?mode=json` | None | JSON (or HTML via `Accept:` / `?mode=`) | Filters at source: `?team=`, `?department=`, `?location=`, `?commitment=`, `?level=`, `?skip=`, `?limit=`. Fields incl. `categories`, `hostedUrl`, `applyUrl`, optional salary. Docs: `github.com/lever/postings-api`. |
| **Ashby** | `https://api.ashbyhq.com/posting-api/job-board/{company}?includeCompensation=true` | None | JSON | No filtering/search — returns all published postings. Compensation optional via query param. Docs: `developers.ashbyhq.com/docs/public-job-posting-api`. Common at newer/AI startups. |
| **Workable** | Public widget: `https://apply.workable.com/api/v1/widget/accounts/{account}` (also `.../accounts/{account}?details=true`). Legacy: `https://{account}.workable.com/spi/v3/jobs` (this one needs a bearer token + `r_jobs` scope). | None (widget) / token (SPI v3) | JSON | Use the **widget** endpoint for public aggregation; no filtering. |
| **SmartRecruiters** | `https://api.smartrecruiters.com/v1/companies/{companyId}/postings` (+ `/postings/{postingId}`) | None **when the customer enables the public Posting API** (tier-dependent) | JSON | Params: `q`, `limit`, `offset`, `country`, `region`, `city`, `department`, `language`. Not every customer exposes it. |
| **Recruitee** | `https://{company}.recruitee.com/api/offers/` (+ `/api/offers/{id}`) | None | JSON | No token, no signup. Full description HTML in the list response. Filter by `department` / `tag`. Common with European SMBs. |
| **Teamtailor** | Career sites render at `https://{tenant}.teamtailor.com`; job data discoverable per-page. Official **XML feed** exists but the customer must switch it on and share the URL. Authenticated API: `https://api.teamtailor.com/v1/jobs` (EU) / `api.na.teamtailor.com` (NA) with `X-Api-Key` (a free "Public Read" key gives published-job access). | None (public XML, when enabled) / API key (JSON API) | XML / JSON:API | Big in the Nordics + wider EU. When the XML feed is off, fall back to scraping the static career site. |
| **Personio** | `https://{company}.jobs.personio.de/xml?language=en` (some tenants on `.com`) | None | **XML** | Every Personio recruiting customer has this. `language=` supports de/en/fr/es/nl/it/pt. Fields: `name`, `office`, `department`, `recruitingCategory`, `employmentType`, description blocks. Very common in **DACH** SMEs — useful for Steeve's DACH angle. Verify `.de` vs `.com` on the live career site. |

**Practical note:** third-party catalogues (fantastic.jobs, atsfeeds.com, jobspipe.dev/sources, jobo.world) publish partial lists of which companies use which ATS + their tokens — a shortcut for seeding the watch list. There are also open "ATS company token" lists on GitHub.

---

## 4. Full table — Groups C, D, E, F

| Name | URL | Group | Coverage (geo + roles) | API? (docs) | API access (free/key/paid, limits, history) | RSS / other feed? | Scrape feasibility & anti-bot | Relevance to 5 roles | Notes |
|---|---|---|---|---|---|---|---|---|---|
| **We Work Remotely** | weworkremotely.com | C | Global remote; broad. Roles: SM/Agile/Delivery under "Management & Finance" and "Product"; Product Ops rare | No public JSON API (partnerships via hello@weworkremotely.com) | n/a | **Yes — RSS.** All jobs: `weworkremotely.com/remote-jobs.rss`; per-category feeds incl. `/categories/remote-product-jobs.rss`, `/categories/remote-management-and-finance-jobs.rss` | Static HTML, easy; RSS makes scraping unnecessary | **med** | Biggest curated remote board. Category feeds are the integration path. **Free RSS — flag.** |
| **RemoteOK** | remoteok.com | C (+A) | Global remote, tech skew | **Yes** — `remoteok.com/api` | Free, no key; cache; CORS | **Yes** — `remoteok.com/remote-jobs.rss` | JSON feed removes need to scrape | **med** | See Group A. Tags: `product`, `project-management`, `operations`. **Free API + RSS — flag.** |
| **Remotive** | remotive.com | C (+A) | Global remote | **Yes** — `remotive.com/api/remote-jobs` | Free, no key; ≤2 req/min, ≤4 pulls/day | **Yes** — `remotive.com/remote-jobs/rss-feed` + per-category | Not needed — use API/RSS | **med-high** | Has `project-management` + `product` categories. **Free API + RSS — flag.** |
| **Working Nomads** | workingnomads.com | C (+A) | Global remote, curated | Informal JSON (`/api/exposed_jobs/`) | Undocumented, no key; treat as scrape-grade | Email digest; RSS not clearly published | Site is JS (AngularJS) → use the JSON endpoint | **med** | Has `management` + `development` categories. Verify endpoint before relying. |
| **NoDesk** | nodesk.co | C | Global remote; tech + ops. Categories incl. `operations`, `product` | No documented API | n/a | **Yes — RSS:** `nodesk.co/remote-jobs/index.xml` | Static, easy | **low-med** | Curated, lower volume. **Free RSS — flag.** |
| **Remote.co** | remote.co | C | Global remote, broad | No public API | n/a | Historically a WordPress `?feed` / job_listing feed; verify current (site redesigned, feed may be gone) | WordPress-style listing pages, scrapeable | **low-med** | Editorially curated; modest volume. |
| **Himalayas** | himalayas.app | C (+A) | Global remote; excellent timezone/location-restriction data | **Yes** — `himalayas.app/docs/remote-jobs-api` | Free, no key; ~24h cache; MCP server | **Yes** — RSS (100 most recent) | Not needed | **med-high** | Best for "remote, hireable from Spain/CET" filtering. **Free API + RSS — flag.** |
| **Jobspresso** | jobspresso.co | C | Global remote, tech/creative; some PM/ops | No API | n/a | **Yes — RSS:** `jobspresso.co/feed/?post_type=job_listing` | WP Job Manager site, easy | **low-med** | Curated, low volume. **Free RSS — flag.** |
| **JustRemote** | justremote.co | C | Global remote; "Project & Product Management" category | No API | n/a | **No RSS** (mailing list only) | HTML scrapeable; some content behind "PowerSearch" paywall | **low-med** | Has a Project/Product Management category but small. |
| **Dynamite Jobs** | dynamitejobs.com | C | Global remote-first companies; ops/PM present | No public API found | n/a | Not published | HTML scrapeable; JS-rendered | **low-med** | Run by the SafetyWing/Dynamite Circle crowd; remote-first cultures. Free to search. |
| **Wellfound (AngelList Talent)** | wellfound.com | C | Global startups, heavy US; remote filter. Product/Ops/PM common at startups | **No public API** (legacy AngelList API retired; GraphQL is internal). Third-party scrapers only (Apify etc.) | n/a (scrapers are paid) | No | **Hard.** Login-walled for most listings, Cloudflare, JS app → needs headless + auth. Anti-bot notable | **med** | Good role fit (startup Product Ops / delivery), poor access. Manual use or paid scraper. |
| **Welcome to the Jungle (formerly Otta)** | welcometothejungle.com / app.welcometothejungle.com | C | Europe + UK + US; curated tech/high-growth. Product & delivery roles well represented | **No official developer API.** Third-party APIs exist (Parse.bot, Mantiks.io — paid) | n/a | Company "Feed" pages exist but no open RSS | **Hard.** JS SPA, account-gated matching, anti-bot | **med-high** (role fit) | Otta merged into WTTJ Jan 2024. Strong for mid/senior product roles in EU. Access is the blocker. |
| **Jobgether** | jobgether.com | C | Global remote, 200k+ jobs aggregated from 40k+ companies; AI match score | No public API found | n/a | Not published | JS app; account needed for full company details + match score | **med** | Large aggregated remote index incl. senior roles; no programmatic access. Manual/alerts only. |
| **Pangian** | pangian.com | C | (was) global remote + community | — | — | Feed was `pangian.com/feed/?post_type=job_listing` | — | **n/a** | **Defunct** — site now redirects to a farewell page. Listed for completeness; do not use. |
| **Remote Rocketship** | remoterocketship.com | C | Global remote tech; excellent filters (title, timezone, country, visa, comp) | **No API** (explicitly none) | n/a | No | **Hard-ish.** JS app, some content behind paid tier; Apify scrapers exist (paid) | **med** | Great manual search UX (hide-keywords, timezone). No feed → manual or paid scrape. |
| **4dayweek.io** | 4dayweek.io | C | Global remote + reduced-hours; tech + some ops/PM | No documented public API | n/a | Not clearly published | Next.js site, scrapeable per-listing | **low-med** | Niche angle (4-day week / reduced hours). Small volume for these roles. |
| **Scrum.org — Job Board** | scrum.org (job board / "AgileCareers"-style listings) | D | Global; **directly** Scrum Master, Agile Coach, RTE, Product Owner | No API | n/a | Check for RSS on the board (not guaranteed) | Static-ish listing pages, scrapeable | **high** | Highest signal-to-noise for SM/Agile Coach. Also runs a large practitioner community + "Getting Hired as a Scrum Master" resources. |
| **Scrum Alliance — AgileCareers** | jobs.scrumalliance.org (also scrumalliance.careerwebsite.com / scrumalliance.jobs) | D | Global; CSM/CSPO-oriented — Scrum Master, Product Owner, Agile Coach | No API (runs on a YM Careers / careerwebsite.com platform) | n/a | careerwebsite.com platforms sometimes expose an RSS/XML job feed — verify | Platform pages scrapeable; some JS | **high** | Purpose-built for exactly Steeve's roles. Volume moderate, quality high. |
| **Agile Alliance — Career Center** | careers.agilealliance.org | D | Global; Agile roles incl. coach, SM, delivery | No API (also a careerwebsite.com/YM Careers site) | n/a | Possible RSS on the platform — verify | Scrapeable | **high** | New jobs posted regularly. Same platform family as Scrum Alliance. |
| **PMI — Career Central / Job Board** | pmi.org (Career Central); careers via `careers.pmi.org` | D | Global; project/program/delivery management, some Agile PM / RTE | No public API | n/a | Career Central (Naylor/YM) may expose a feed — verify | Scrapeable | **med** | More classic PM than Agile-coach, but Delivery Manager / RTE roles appear. |
| **Disciplined Agile (PMI)** | pmi.org/disciplined-agile | D | Global; DA-flavoured Agile roles funnel through PMI's board | No API | n/a | No | n/a | **low-med** | No standalone job board — folds into PMI Career Central. Certification ecosystem more than a source. |
| **ICAgile** | icagile.com/resources (article: "Where To Find Agile Jobs Online") | D | Global; pointer resource, not a board | No | n/a | No | n/a | **low** | ICAgile has **no job board** — it curates a list of others. Use its article as a lead-gen for more sources. |
| **Braintrust — Agile jobs** | usebraintrust.com/job-boards/agile | D | Global (remote-heavy, US skew); "Agile" tag incl. SM, coach, delivery | Braintrust is a Web3-ish talent network; no open job API | n/a | No | JS app; Talent network requires signup to apply | **med** | Free to browse/post. Decent volume of remote Agile contracts. Worth a manual watch. |
| **Hands-on Agile (Slack) + "Food for Agile Thought" newsletter** | age-of-product.com/hands-on-agile-on-slack/ | D | Global; ~15k+ Slack members, 42k+ newsletter subs; job/gig chatter in channels | No | n/a | Newsletter (weekly email) | Slack = manual monitoring of a `#jobs`-type channel | **med-high** | Run by Stefan Wolpers. High-quality Agile audience; roles shared ad hoc. Community, not a board. |
| **Agile Uprising (community + Slack/Discord)** | agileuprising.com | D | Global Agile practitioner network; job sharing in community spaces | No | n/a | Podcast RSS (not jobs) | Manual | **low-med** | Community/podcast; occasional role sharing. Low structured value. |
| **TheScrumMaster.co.uk community** | thescrummaster.co.uk | D | UK-centric Scrum community; some job sharing | No | n/a | Blog RSS | Manual | **low** | Small, UK-focused. |
| **scrummaster.jobs / agileeducation.org "Scrum Careers"** | agileeducation.org/scrum-careers-jobs/ | D | Global; SM / PO / Agile Coach listings | No API | n/a | Verify RSS | Scrapeable | **med** | Niche board tied to a training org; direct role match, modest volume. (A standalone `scrummaster.jobs` domain could not be confirmed live.) |
| **Mind the Product — Jobs** | mindtheproduct.com/jobs | E | Global; mid-to-senior **Product** roles; Product Ops appears regularly | No documented public API | n/a | Check `/jobs/feed` or WP feed — verify; historically a WP-backed board | WP-based, scrapeable; some JS | **high** | World's largest product community (150k+). Best single niche source for **Product Operations**. Also a 20k+ Slack. |
| **Product School — Job Board** | productschool.com (job board + newsletter mentions) | E | Global; Product roles, skew junior/mid; some Product Ops | No API | n/a | Newsletter (daily/weekly) | Scrapeable | **med** | Lower seniority on average; listings amplified via newsletters. |
| **Product-Led Alliance — job board** | productledalliance.com (jobs section) | E | Global; product-led / PLG roles, some Product Ops / RevOps-adjacent | No API | n/a | Verify RSS | Scrapeable | **med** | PLA runs a jobs section + community; Product Ops shows up in PLG orgs. |
| **Product Ops HQ / "The Product Ops Job Board" (Jenny Wanger)** | jennywanger.com/job-board/ | E | Global; **exclusively Product Operations** roles | No API | n/a | Verify RSS | Static/curated page, trivially scrapeable | **high** | The single most on-target source for "Product Operations Manager". Curated, low volume, zero noise. |
| **Reforge — community job board** | joinreforge.com / reforge.com (member community `#job-post` channel) | E | Global; senior Product/Growth roles incl. Product Ops | No API | Membership-gated (paid), though there's a free laid-off community at joinreforge.com with a private board | n/a | Community-gated → manual | **med-high** (role fit) | High-quality senior product audience. Access needs membership. |
| **Lenny's Jobs** | lennysjobs.com / lennys-jobs.pallet.com | E | Global; PM / eng / design / growth at vetted companies; senior skew | **Pallet-backed** — no official API, but Pallet boards share a common JSON backend that's scrapeable | n/a | Pallet boards often have a `/jobs.rss` or JSON endpoint — verify per board | Pallet SPA; JSON calls visible in network tab → scrapeable | **med-high** | Vetted (no ghost jobs / staffing spam). Product roles incl. some Ops. |
| **Women in Product — job board** | womeninproduct.com | E | Global; Product roles, D&I-focused employers | No API | Posting is paid ($199+); browsing free | Verify RSS | Scrapeable | **med** | Good employer quality; Product Ops appears. |
| **Product Hunt Jobs** | producthunt.com | E | (was) startup roles incl. product | Product Hunt has a GraphQL API but the **Jobs** product was discontinued | n/a | n/a | n/a | **low** | Product Hunt shut its jobs board years ago. Skip. |
| **Pallet (network / meta-source)** | pallet.com | E | Global; 450+ community-run boards incl. many product/creator communities (Product Teacher, Makerpad, Not Boring, etc.) | No unified public API; each board is a Pallet SPA with a discoverable JSON backend | n/a | Some boards expose RSS | One scraper pattern works across all Pallet boards → **high leverage** | **med** | Not a board itself — an infrastructure layer. Worth reverse-engineering once, then pointing at many community boards. |
| **jobs.ch** | jobs.ch | F | **Switzerland** (largest CH board, ~50k postings with jobup.ch); Agile/SM/Delivery/Product roles in Zurich/Basel, some English | **No official public API** | n/a | No public RSS | **Hard.** JS-heavy, anti-bot; Apify actors exist (paid). | **med** | Prime for CH life-sciences + fintech Agile roles, but access is scrape-only. |
| **jobup.ch** | jobup.ch | F | Suisse Romande (French-speaking CH); same operator as jobs.ch | No API | n/a | No | Same anti-bot as jobs.ch | **low-med** | Geneva/Lausanne. Fewer English roles. |
| **swissdevjobs.ch** | swissdevjobs.ch | F | Switzerland (+ sister sites DE/UK/US/CA/NL/FR); **salary-transparent** tech jobs; some SM/Agile/PM | No official API (community CLI + MCP server exist that wrap it; Apify scraper available) | n/a | No official RSS | Next.js site, reasonably scrapeable; sister-site network shares structure | **med** | Salary transparency is a big plus for the €50k filter. Sister site `germantechjobs.de` shares the platform. |
| **germantechjobs.de** | germantechjobs.de | F | **Germany**; salary-transparent tech jobs incl. some Agile/PM/SM | No official public API (Apify scrapers only) | n/a | No official RSS | Same platform as swissdevjobs → one scraper covers both; `/en/` locale available | **med** | English-language listings; salary ranges shown. Good DACH angle. |
| **Arbeitnow (DE)** | arbeitnow.com | F (+A) | **Germany / Europe** + remote; sourced from ATSs | **Yes** — `arbeitnow.com/api/job-board-api` | Free, no auth | Postman docs (JSON feed) | Not needed | **med** | The one genuinely free **DACH** API. Cross-listed in Group A. **Flag.** |
| **Roche — Careers** | careers.roche.com | F | Global incl. **Basel HQ**; pharma/GxP. Agile/SM/RTE/Delivery/Product Ops roles in Roche Informatics / Diagnostics | No public API (Workday-backed portal) | n/a | No | **Hard.** Workday CxS JSON exists (`/wday/cxs/roche/...`) but is undocumented/fragile; heavy JS | **med-high** (role + GxP fit) | Roche Informatics hires Agile/SAFe roles, often English, Barcelona/remote-EU sometimes. Worth a targeted Workday-endpoint watch. |
| **Novartis — Careers** | novartis.com/careers | F | Global incl. **Basel**; pharma/GxP. Agile/Scrum/Product Ops in Novartis Tech / DDIT | No public API (Workday-backed) | n/a | No | **Hard.** Same Workday CxS pattern; anti-bot | **med-high** (role + GxP fit) | Novartis has a Barcelona hub (DDIT) — directly relevant. Target the Workday `cxs` endpoint or scrape. |
| **Other Basel/Zurich life-sci (Lonza, CSL Behring, Alcon, Sandoz, Galderma, Roche Diagnostics)** | individual career sites | F | Switzerland life-sciences cluster; GxP; occasional Agile/Delivery/PMO | Mostly Workday / SuccessFactors / SmartRecruiters | Varies — **check for SmartRecruiters public Posting API** (Sandoz, some others use SmartRecruiters → free JSON!) | Rare | Workday/SF = hard; SmartRecruiters = easy | **med** | Where a company uses SmartRecruiters/Greenhouse/Lever, fold it into the Group B watch list instead of scraping. |

---

## 5. Top picks — free API or RSS (build against these first)

**Tier 1 — free, no key, structured, directly useful:**
1. **Adzuna API** (key but free & instant) — only source that natively does *Spain + remote + salary floor + category*. Primary board. Has historical salary data.
2. **RemoteOK API + RSS** — free, no key; `project-management` / `product` / `operations` tags.
3. **Remotive API + RSS** — free, no key; has `project-management` and `product` categories. Mind the ≤4 pulls/day rule.
4. **Himalayas API + RSS** — free, no key; best remote-from-CET/Spain filtering; salary ranges.
5. **Arbeitnow API** — free, no auth; the DACH/EU feed.
6. **Jobicy API + RSS** — free, no auth; smaller but zero friction.

**Tier 2 — free key, worth it:**
7. **The Muse API** — free key → 3,600 req/hr; curated, mid/senior, "Project Management" + "Operations" categories.
8. **Reed.co.uk API** — free key; UK only but strong for UK B2B SaaS Agile/Product.
9. **Findwork.dev API** — free key; tech-only, has `remote=true` + `employment_type`.

**Tier 3 — free RSS only (poll as feeds):**
10. **We Work Remotely** category RSS (`remote-product-jobs.rss`, `remote-management-and-finance-jobs.rss`).
11. **NoDesk** `index.xml`, **Jobspresso** `feed/?post_type=job_listing`.

**Tier 4 — free unauthenticated ATS JSON (per-company watch list):**
12. **Greenhouse, Lever, Ashby, Recruitee, Workable widget, SmartRecruiters (when enabled), Personio XML, Teamtailor XML** — point these at a curated list of ~30–100 target employers (logistics tech, medtech incl. Roche/Novartis suppliers, fintech, travel/mobility, insurance SaaS).

---

## 6. Needs a key / paid / gated

| Source | Barrier |
|---|---|
| Jooble API | Free key, but **500-request lifetime quota per key**, one key per country. Spot-use only. |
| Careerjet API | Free, but requires an approved **partner/affiliate account**; must send end-user IP/UA/URL. |
| Whatjobs FeedAPI | Requires **publisher/affiliate account**; built for backfill monetisation. |
| Talroo / Jobs2Careers | Requires **publisher program approval**; US/frontline skew. |
| USAJobs API | Free key, but **US-federal only** → needs US work authorisation. Low relevance. |
| JSearch / other RapidAPI aggregators | Small free tier (~200 req/mo) then **paid**. Proxies Google-for-Jobs. |
| Wellfound (AngelList) | **No API**; login-walled + anti-bot. Manual or paid scraper. |
| Welcome to the Jungle / Otta | **No official API**; paid third-party APIs (Mantiks, Parse.bot). |
| Remote Rocketship, Jobgether, Dynamite Jobs, 4dayweek.io | No API/RSS; manual or paid Apify scrapers. |
| Reforge community board | **Paid membership** (free laid-off community has a separate private board). |
| Mind the Product / Product School / PLA / Women in Product | Free to browse; **no API**; RSS uncertain — needs verification, else scrape. |
| jobs.ch / jobup.ch | **No API**, strong anti-bot; paid Apify actors only. |
| swissdevjobs.ch / germantechjobs.de | **No official API**; scrape (Next.js) or paid Apify. |
| Roche / Novartis careers | **No public API**; Workday `cxs` JSON undocumented & fragile; anti-bot. |
| Indeed / LinkedIn / Glassdoor / Google Jobs | **Closed.** Not obtainable by an independent developer. |

---

## 7. Open questions / to verify

1. **Adzuna exact free-tier numbers** — docs don't publish a hard figure; commonly cited as ~25 calls/min, ~250/day, ~1,000/month. Confirm on the live dashboard after registering, and check whether the historical-salary endpoint is included in the free tier.
2. **Working Nomads `/api/exposed_jobs/`** — still live? Undocumented; could break without notice. Test and have the Elasticsearch `/jobsapi/_search` POST as a fallback.
3. **RSS existence** for: Mind the Product Jobs, Product School, Product-Led Alliance, Women in Product, Scrum.org board, Scrum Alliance AgileCareers, Agile Alliance Career Center, PMI Career Central. Several run on WordPress or YM/Naylor Careers platforms that *usually* expose a feed — needs a per-site check.
4. **Pallet backend pattern** — confirm the JSON/RSS endpoint shape for `lennys-jobs.pallet.com` and whether one scraper generalises across all Pallet-powered community boards (Product Teacher, Makerpad, etc.).
5. **careerwebsite.com / YM Careers job feeds** — do Scrum Alliance / Agile Alliance boards expose a public XML/RSS job feed on that platform? If yes, that's three high-relevance sources for free.
6. **SmartRecruiters public Posting API** — which of Steeve's target employers actually have it *enabled* (it's tier-dependent). Build the list empirically by hitting `/v1/companies/{id}/postings`.
7. **Roche & Novartis Workday tokens** — capture the exact `/wday/cxs/{tenant}/{site}/jobs` POST payload for each; confirm whether Barcelona/remote-EU roles are filterable server-side.
8. **`scrummaster.jobs`** as a standalone domain — could not confirm it resolves to a live independent board; may be a redirect or defunct. Verify.
9. **Jobicy / Himalayas commercial-use terms** — both are free and open, but confirm attribution/redistribution clauses before storing listings long-term.
10. **Legal/ToS for scraping** jobs.ch, Wellfound, WTTJ, Roche/Novartis — all have restrictive terms; for a personal-use tool the risk is low but worth a note in the project.
11. **Otta/WTTJ** — since the 2024 merger, is there any partner/affiliate feed for the old Otta curated data? Worth an email.
12. **German public sources not yet checked:** Bundesagentur für Arbeit ("Arbeitsagentur") has an official **Jobsuche API** (`rest.arbeitsagentur.de`, free, needs a client-id header) — could add real German coverage; verify endpoint + terms. Also `StepStone.de`, `Xing Jobs`, `Kununu` — all closed APIs, scrape-only.
