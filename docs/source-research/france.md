# Job-posting sources — France & French-language (incl. French-speaking Switzerland)

_Research date: 2026-09-06. Roles targeted (mid–senior IC): Product Operations Manager, Delivery Operations / Delivery Excellence Manager, Senior Scrum Master, Agile Coach (team level), Continuous / Process Improvement in a software-product context. Candidate: native French speaker, Barcelona-based, open to full remote (France, French-speaking Switzerland), min ~€50k salaried / ~€70k independent._

## 1. Summary

The single best free, structured source for the French market is the **France Travail "Offres d'emploi" API** (ex-Pôle emploi): a real, official REST API with OAuth2 client-credentials auth, ~1 million free calls/month, real-time data, keyword + ROME + commune + salary + date filters, and a companion set of **public RSS feeds** on `recrute.francetravail.org` that need no auth at all. Beyond that, genuinely open programmatic access is scarce: **Adzuna** (free key, aggregates many French boards incl. a lot of Product/Agile roles) and **Jooble FR** (free key per country domain) are the other two "just get a key" options; **Talent.com** has an XML/API publisher programme but it is CPC/partner-oriented. Most flagship French boards — **Welcome to the Jungle, HelloWork, Indeed FR, LinkedIn FR, APEC, Cadremploi, Meteojob** — have **no public read API**; they expose feeds only to recruiters posting their own jobs, or via paid partner/ATS integrations, so they must be scraped (WTTJ, Indeed and LinkedIn are heavily anti-bot; the HelloWork/Figaro family are more tractable). The richest *targeted* pickings are (a) niche Agile/Product communities — **Scrum League's "vivier d'emplois", FrenchProduit, Agile Paris, Paris SAFe Meetup** — and (b) a dozen French recruitment agencies specialised in Product / Agile / Delivery (**WeFiiT, Millenials.io, Ageelink, Licorne Society, Lity, Monsieur Guiz, Hubvisory**). For company career pages, monitoring is easiest where the employer uses an ATS with a public JSON/XML endpoint — **Greenhouse, Lever, SmartRecruiters (public postings), Teamtailor, Welcome to the Jungle / Welcome Kit** — which covers a large share of French SaaS/fintech/health scale-ups. For **French-speaking Switzerland**, `jobup.ch` / `jobs.ch` (JobCloud) are dominant but API-locked (partner/paid); the Swiss federal **Job-Room / arbeit.swiss** API exists but is publish-oriented; `joinup.ch`, `swissdevjobs.ch`, `emploi-romandie.ch` and the EPFL board are scrape targets. In total this document catalogues ~60 distinct sources.

---

## 2. France Travail "Offres d'emploi" API — deep dive

**Why it matters:** the only large, official, free, real-time, filterable REST API for the French job market. France Travail also ingests offers from consenting partner job boards, so a single query reaches well beyond France Travail's own postings (commonly cited as 300k+ live offers).

### Registration & access
- Portal: **https://francetravail.io** — data/API catalogue entry: https://francetravail.io/data/api/offres-emploi ; shared-products catalogue: https://francetravail.io/produits-partages/catalogue/offres-emploi
- Create a free account (`https://francetravail.io/inscription`), create an "application", then **subscribe the application to the "Offres d'emploi v2" API**. You receive a `client_id` / `client_secret` pair.
- Also referenced on data.gouv.fr / api.gouv.fr as **"API Offres d'emploi"** (access level: *Ouvert* / open). data.gouv.fr dataservice id `672cf68826b31834a945cefe`.
- **Cost: free.** No paid tier required for read access. Part of the French open-data initiative; you must accept the CGU. Partner-sourced offers appear only where the partner consented to redistribution.

### Authentication (OAuth2)
- Flow: **OAuth2 `client_credentials`** (machine-to-machine — no redirect URI, no refresh token).
- Token endpoint: `POST https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=/partenaire`
- Body (`application/x-www-form-urlencoded`): `grant_type=client_credentials`, `client_id=…`, `client_secret=…`, `scope=api_offresdemploiv2 o2dsoffre` (scope string must include the API scope plus `o2dsoffre`).
- Returns a bearer token (`access_token`, `expires_in` ≈ 1499 s / ~25 min). Send as `Authorization: Bearer <token>` on API calls.

### Endpoints (base URL `https://api.francetravail.io/partenaire/offresdemploi/v2/`)
| Endpoint | Purpose |
|---|---|
| `GET /offres/search` | Multi-criteria search, paginated. Returns `resultats[]` + `filtresPossibles[]` (facet aggregations). |
| `GET /offres/{id}` | Full detail for one offer (title, description, company, contract, salary, location, ROME code, competences, etc.). |
| `GET /referentiel/{type}` | Reference data: `communes`, `departements`, `regions`, `pays`, `naturesContrats`, `typesContrats`, `niveauxQualifications`, `metiers` (ROME), `themes`, `langues`, `permis`, `domaines`. |

### Pagination
- `range` query param (or `Range` header), e.g. `range=0-149`.
- **Max 150 results per call.** Max start offset ~**1000**; effective ceiling ~**1150 offers per distinct query** (`0-149`, `150-299`, … `1000-1149`). Narrow queries (keyword + department + date window) to stay under the ceiling.
- Response carries `Content-Range` / `Content-Range`-style total count.

### Rate limits & availability
- Sources disagree: the official data.gouv.fr dataservice page states **10 calls/second**; widely-used community wrappers enforce **3 requests/second**; community write-ups cite **~1,000,000 calls/month** on the free tier. Treat **3 req/s, ~1M/month** as the safe working assumption.
- Advertised availability **99.8%**. Data described as real-time (`en temps réel`).

### Key search filters (`/offres/search`)
`motsCles` (keywords — works for "Scrum Master", "Product Operations", "Coach Agile", "amélioration continue"), `codeROME` (one or many), `commune` (INSEE code), `distance` (km radius around commune), `departement`, `region`, `typeContrat` (`CDI`, `CDD`, `MIS`…), `natureContrat`, `experience`, `qualification`, `dureeHebdo`, `tempsPlein` (true/false), `salaireMin` (+ `typeSalaire`, e.g. Annuel), `minCreationDate` / `maxCreationDate` (ISO-8601), `publieeDepuis` (1/3/7/14/31 days), `origineOffre` (1 = France Travail, 2 = partenaires), `partenaires`, `entreprisesAdaptees`, `sort`.

### Fit for Steeve's 5 roles
- **High.** Keyword search reliably surfaces Scrum Master / Agile Coach / "chef de projet agile" postings; Product Ops and "Delivery Manager" are thinner in the France Travail index than on WTTJ/LinkedIn but present, especially via partner-sourced offers. `salaireMin=50000` + `typeSalaire=A` enforces the salary floor. `publieeDepuis` makes incremental polling trivial.
- **Open question:** which ROME code(s) best bracket these roles — candidates: `M1402` (Conseil en organisation et management d'entreprise), `M1805` (Études et développement informatique), `M1806` (Conseil et maîtrise d'ouvrage en systèmes d'information), `M1503` (Management des ressources humaines). Keyword search is more reliable than ROME for these hybrid roles.

### Companion: France Travail RSS feeds (no auth, free)
- Portal: **https://recrute.francetravail.org/offre-de-emploi/tous-les-flux-rss.aspx** (this is France Travail's own recruiter/career site, ex `pole-emploi.org`).
- Feed handler pattern: `https://recrute.francetravail.org/handlers/offerRss.ashx?LCID=1036&<filters>` where `LCID=1036` = French.
- Filter params: `Rss_CustomCodeTableItem` (filière), `Rss_Contract` (CDI/CDD/alternance/stage…), `Rss_JobFamily` (20+ families incl. *Conseil*, *Gestion de projet*, *Systèmes d'information*), `Rss_Profile` (specific job titles), `Rss_SalaryRange` (bands up to €69,000+), `Rss_JobCountry` (region), `Rss_JobRegion` (department).
- No documented pagination, auth, or rate limit. Scope is France Travail's own vacancies (narrower than the API) but zero-friction for a cron + feed parser.

---

## 3. Full source table

Legend for **Relevance**: High = routinely posts several of the 5 target roles; Med = posts some, or adjacent; Low = occasional / mostly out of scope.

| Name | URL | Type | Coverage (geo + roles) | API? (docs) | API access | RSS / other feed | Scrape feasibility & anti-bot | Relevance | Notes |
|---|---|---|---|---|---|---|---|---|---|
| **France Travail – API Offres d'emploi** | https://francetravail.io/data/api/offres-emploi | gov | France (all 5 roles; SM/Agile strong, Product Ops thinner) | **Yes** — francetravail.io + api.gouv.fr | **Free**, OAuth2 client_credentials, ~1M calls/mo, ~3–10 req/s | — (API only) | N/A (use API) | **High** | Flagship. Also ingests consenting partner boards. ~1150-result ceiling per query. |
| **France Travail – RSS feeds** | https://recrute.francetravail.org/offre-de-emploi/tous-les-flux-rss.aspx | gov | France (FT's own vacancies; consulting / project-mgmt families) | No | **Free, no auth** | **Yes** — `offerRss.ashx?LCID=1036&Rss_*` filterable feeds | N/A | Med | Zero-friction complement to the API; narrower catalogue. |
| **APEC** | https://www.apec.fr | board (cadres) | France, executives — all 5 roles well represented at cadre level | No public read API. ADEP API (recruiter multiposting, from 28 Jan 2026) + standardised XML export "par convention de partenariat" | Partner agreement / paid; ADEP is for posting, not harvesting | Search-widget embed; partner XML feed (agreement only) | Moderate — server-rendered listing pages, pagination in URL; no known aggressive anti-bot | **High** | ~60k live cadre offers. Best single board for mid–senior Product/Agile/Delivery in France. Scrape or use a licensed aggregator. |
| **Adzuna (FR)** | https://www.adzuna.fr — dev: https://developer.adzuna.com | aggregator | France (+19 countries). Aggregates many FR boards; strong Product/PM/Agile volume | **Yes** — developer.adzuna.com | **Free key** (instant App ID/Key). Limits ~25/min, 250/day, 1000/week, 2500/month | JSON REST (search, salary stats, categories, histogram) | N/A (use API) | **High** | Easiest legitimate aggregate API for FR. Daily/weekly cap is the main constraint — filter tightly. |
| **Jooble (FR)** | https://fr.jooble.org — https://jooble.org/api/about | aggregator | France (aggregator). Each country domain = its own key | **Yes** — jooble.org/api/about | **Free key**, per-domain (register on `fr.jooble.org`). Simple POST REST (keywords, location, salary, page) | JSON REST | N/A | Med | Good breadth, shallow metadata. Free key granted on request. |
| **Talent.com (FR)** | https://www.talent.com/fr — https://www.talent.com/publishers | aggregator | France (+79 countries), 30M+ jobs | **Yes** — publisher programme (XML feed + real-time API) | **Partner / CPC (paid-style)** — you supply/consume an XML feed; crawled on schedule. Not a free open key | Publisher XML feed; job-seeker email alerts | Moderate — listing pages render server-side | Med | Aggregates FR boards. API access is via publisher onboarding, monetisation-oriented. |
| **Jobijoba** (HelloWork group) | https://www.jobijoba.com | aggregator | France + 14 countries; ~370 sources aggregated | No public API found | Partner / contact `contact@jobijoba.io`; multiposting XML in | — | Moderate | Med | Was Pôle emploi's technical partner. Big aggregate index; no self-serve API. |
| **Jobrapido** | https://fr.jobrapido.com | aggregator | France + global | No public API | Employer partner integration only | — | Moderate | Low–Med | Aggregator; buy-side integrations, no dev API. |
| **Welcome to the Jungle** | https://www.welcometothejungle.com/fr | board / community | France (primary), some EU/remote. Strong Product Ops / Agile / Delivery in tech & scale-ups | **No official public API** (3rd-party APIs exist: Mantiks, Parse.bot — paid). Widget/API via partnership | Partner only; 3rd-party resellers paid | Per-company pages exist but no documented site-wide RSS | **Hard** — JS-heavy SPA, Cloudflare/anti-bot, rate-limited | **High** | Best editorial coverage of French tech roles incl. Product Ops. Also an ATS vendor (see Welcome Kit below). |
| **HelloWork** (ex RegionsJob merger) | https://www.hellowork.com | board | France, all sectors/regions. Agile/Scrum category exists | No public search API. Recruiter **JSON feed** of *your own* posted offers only | Recruiter account (own jobs); 70+ ATS partners | Recruiter JSON feed (own jobs); historically thematic RSS | Moderate — server-rendered, pagination in URL | Med | Umbrella over RegionsJob, LesJeudis, ChooseYourBoss (via HelloWork Group / Figaro overlaps). Apify scraper exists. |
| **Indeed (FR)** | https://fr.indeed.com | aggregator / board | France, huge volume; all 5 roles | **Publisher API retired (2023); Job Search API closed to new devs.** No open endpoint | None for new users; 3rd-party job-data APIs only | Legacy per-search RSS mostly deprecated | **Very hard** — aggressive anti-bot, CAPTCHAs, IP bans | **High** (content) / Low (access) | Use a licensed 3rd-party job-data provider if Indeed coverage is essential. |
| **LinkedIn Jobs (FR)** | https://fr.linkedin.com/jobs | board | France + remote; densest Product Ops / Agile Coach / Delivery Manager pool | **No public Jobs API** (Talent Solutions = closed partner programme) | Partner only | Legacy `/jobs/…?format=rss`-style feeds largely dead | **Very hard** — auth-walled, strong anti-scrape, legal history (hiQ) | **High** (content) / Low (access) | Realistically a manual / saved-search channel, not automatable cleanly. |
| **Cadremploi** (Figaro Classifieds) | https://www.cadremploi.fr | board (cadres) | France, executives. Product/Delivery/Transformation roles | No public API | XML multiposting in; partner distribution (20+ partners) | Historically thematic RSS | Moderate | Med | Figaro family with Keljob, ChooseYourBoss, Viadeo. |
| **Keljob** (Figaro) | https://www.keljob.com | board | France, generalist (~500k offers) | No | — | **Yes — RSS feeds**, incl. thematic feeds by job family & region | Moderate | Med | One of the few mainstream FR boards with real, filterable RSS. Verify current feed URLs. |
| **RegionsJob** | https://www.regionsjob.com | board | France by region; now under HelloWork | No public API | Recruiter feeds (own jobs) | Historically regional RSS | Moderate | Med | Regional coverage useful for non-Paris / remote-from-region roles. |
| **ChooseYourBoss** (Figaro) | https://www.chooseyourboss.com | board (niche) | France, IT/dev/ops/data profiles | No public API | — | Check for RSS | Moderate | Med | Tech-focused; some Agile/Delivery in engineering orgs. |
| **LesJeudis** (HelloWork) | https://www.lesjeudis.com | board (IT) | France, IT/tech. Scrum Master / Agile in eng teams | No public API | Recruiter feeds | Check for RSS | Moderate | Med | IT-specialist board; SM/Agile Coach roles attached to engineering. |
| **Meteojob** (CleverConnect) | https://www.meteojob.com | board | France, generalist, matching-based | No public API | Recruiter / ATS (CleverConnect) integrations | Blog RSS; job RSS unclear | Moderate | Med | Matching engine; decent generalist volume. |
| **RemoteFR** | https://remotefr.com | board | France, **100% remote** tech roles incl. operations / manager | No documented API | — | Email newsletter (weekly); check for RSS | Easy–Moderate — small site | Med | Explicitly full-remote FR; small but on-target for remote-from-Spain. |
| **jobs_that_makesense** | https://jobs.makesense.org | board (impact) | France (+FR-speaking), impact/ESS; 10k+ offers. Some process-improvement / ops / transformation | No public API found | Recruiter posting; contact for partner | Check for RSS / alerts | Moderate | Low–Med | Relevant if targeting health / sustainability orgs; "transformation d'entreprise" category. |
| **Jobteaser** | https://www.jobteaser.com | board | France/EU, grads + young professionals | Partner API for universities/employers | Partner only | — | Moderate | Low | Mostly junior; occasional junior Scrum Master / PMO. |
| **Wellfound** (ex AngelList Talent) | https://wellfound.com | board (startups) | Global incl. FR startups; remote-friendly | Historic API now heavily restricted | Effectively partner/none | — | Hard — SPA, auth wall | Low–Med | Barcelona/France startups; more eng/PM than Product Ops. |
| **Les Pépites Tech** | https://lespepitestech.com | community / aggregator | France, curated French startups; aggregated jobboard | No public API | — | Check feed | Moderate | Med | Aggregates startup career pages; good discovery layer for target-company monitoring. |
| **La French Tech job boards** (national + regional) | https://lafrenchtech.com ; regional: lafrenchtech-est.fr, frenchtechbordeaux.com, lafrenchtechbfc.fr, lafrenchtech-stl.com, lespepitestech.com | community / gov-backed | France by region; startup/scale-up roles incl. Product/Agile | Per-board; mostly none | Free to browse; no API | Some regional boards have alerts | Easy–Moderate (small sites) | Med | Fragmented; each regional board is a separate small scrape. Mission French Tech central startup-jobs portal also exists. |
| **Malt** | https://www.malt.fr | freelance marketplace | France/EU; freelance missions incl. Agile Coach / Scrum Master / Delivery / PMO | **No public API** (inbound: clients contact your profile) | Profile-based; no dev access | — | **Hard** — auth wall, anti-bot | **High** (for independent track ≥€70k) | Primary FR freelance platform for these roles. Channel = maintain a strong profile, not scraping. |
| **Free-Work** (ex Freelance-info / Carriere-info, GFI) | https://www.free-work.com/fr/tech-it | freelance + CDI (IT) | France, IT. Dedicated **"Agile Scrum"** job category | No public API found | Free to browse | RSS historically requested by users; current availability unclear (verify) | Moderate — structured listing pages | **High** | `/fr/tech-it/jobs/agile-scrum` lists SM/Agile Coach freelance + permanent missions. Strong for both tracks. |
| **Comet** | https://www.comet.co | freelance (IT/data) | France; curated freelance tech/data missions | No public API | Vetted profile; client-side matching | — | Hard | Med | More dev/data than Agile/Product, but delivery/PMO missions appear. |
| **Collective.work** | https://www.collective.work | freelance (collectives) | France/EU; freelancer collectives bidding on projects | No public API | Profile / collective membership | — | Moderate | Low–Med | Team-based freelancing; occasional delivery-lead / agile roles. |
| **404Works** | https://www.404works.com | freelance marketplace | France; clients post briefs, freelancers bid. 0% freelancer commission | No public API found | Free registration (opt. €9.99/mo visibility) | Check for brief RSS | Moderate — since 2009, simpler stack | Low–Med | Generalist briefs; lighter on Agile/Product but worth a keyword watch. |
| **LeHibou** | https://www.lehibou.com | freelance (consultant intermediary) | France; 70k+ consultants, SME→CAC40 clients | No public API | Vetted profile; recommendation-based matching | — | Hard — auth wall | Med | Enterprise consulting missions incl. transformation / PMO / agile coaching. |
| **Crème de la Crème** | https://www.cremedelacreme.io | freelance (premium) | France; premium freelance tech/product | No public API | Profile-based | — | Hard | Low–Med | Premium positioning; some product / delivery missions. |
| **Scrum League** | https://scrum-league.org/tribune/a-la-une/vivier-demplois-agile/ | community | France; **"vivier d'emplois" for agilists** — SM, PO, Agile Coach, freelance + salaried, all sectors | No API | Free; community-curated pool | Check for feed | Easy–Moderate — small site | **High** | First French-speaking Agile community with an explicit job pool. Directly on-target. |
| **Scrum.fr** (Scrum France) | https://www.scrum.fr | community | France; events, training, community. Job board limited | No API | Free | Newsletter | Easy | Med | Community hub; jobs mostly via events/newsletter/partners. |
| **Agile France** | https://agile-france.org | community / conference | France; annual conference + year-round network | No API | Free; network | — | Easy | Med | Coaching/SM opportunities circulate via the network and Slack/mailing list. |
| **Club Agile Rhône-Alpes (CARA)** | https://www.meetup.com/cara-lyon/ | community (Meetup) | Lyon / Auvergne-Rhône-Alpes | Meetup API (see below) | Meetup OAuth (paid tiers) | Meetup events feed | Easy | Med | Regional agile hiring signal. |
| **Agile Paris** | https://www.meetup.com/agileparismeetup/ | community (Meetup) | Paris; ~since 2009 | Meetup GraphQL API | Meetup account / OAuth; API now gated | Event listings | Easy | Med | Large; recruiters announce roles at/around events. |
| **Scrum et Agilité à Paris — Scrum Alliance user group** | https://www.meetup.com/Scrum-et-Agilite-a-Paris-Scrum-Alliance-User-group/ | community (Meetup) | Paris; SM/PO/Coach audience | Meetup API | Meetup OAuth | Event listings | Easy | Med | On-target audience; job shout-outs common. |
| **Paris SAFe / Scaled Agile Framework Meetup** | https://www.meetup.com/Paris-Scaled-Agile-Framework-SAFe-Meetup | community (Meetup) | Paris; SAFe, RTE, scaled agile | Meetup API | Meetup OAuth | Event listings | Easy | **High** | Directly relevant to RTE / Delivery / scaled Agile Coach roles. |
| **FrenchProduit** (national + Lyon) | https://www.meetup.com/fr-fr/frenchproduit-lyon/ ; https://www.frenchproduit.com | community | France; Product Managers, **Product Ops**, Owners, Leaders | No API (community site) | Free; Slack/newsletter | Newsletter; check job channel | Easy | **High** | The French product community — best informal channel for Product Operations roles. |
| **Meetup (platform)** | https://www.meetup.com | community platform | Global; use for all FR agile/product groups above | **Yes** — GraphQL API | OAuth 2.0; **API access now largely on paid Meetup Pro / partner** | iCal per group; some RSS legacy | Easy–Moderate | Med | One integration covers many groups if API tier is affordable; otherwise scrape group event pages. |
| **Licorne Society** | https://www.licornesociety.com/recrutement/product | agency | France (Paris, Lyon, Bordeaux, remote); **all Product roles incl. Product Ops** | No API | — | Job page; newsletter | Easy–Moderate | **High** | Product-specialist recruiter; monitor their live roles. |
| **Lity** | https://lity.so/cabinet/product/ | agency | France (Paris); Product Management talent pool | No API | — | Job page | Easy–Moderate | **High** | Product recruitment + consulting; candidate pool model. |
| **WeFiiT** | https://www.wefiit.com | agency | France; "purest" product specialist — 5 poles incl. **Product Ops** | No API | — | Job page | Easy–Moderate | **High** | Explicit Product Ops practice. Priority to monitor. |
| **Monsieur Guiz** | https://www.monsieurguiz.com | agency | France; product management, product design, **DesignOps & agile coaching** | No API | — | Job page | Easy–Moderate | **High** | Covers agile coaching + ops-flavoured product roles. |
| **Millenials.io** | https://www.millenials.io | agency (search) | France; digital ecosystem — **Agile Coaches, Scrum Masters, POs**, up to top management | No API | — | Job page | Easy–Moderate | **High** | Explicitly recruits the target Agile roles. |
| **Ageelink** | https://ageelink.com | agency | France; **Agile recruitment for digital profiles** | No API | — | Job page | Easy–Moderate | **High** | Name says it — Agile-first recruiter. |
| **HiBYRD** | https://www.hibyrd.fr/nos-expertises/agilite.html | consultancy | France; organisational agility consulting — hires coaches/facilitators | No API | — | Careers page | Easy–Moderate | Med–High | Consulting firm; roles are employee agile-coach positions. |
| **Hubvisory** | https://www.hubvisory.com ; board: https://job-boards.eu.greenhouse.io/hubvisory | product consultancy | France; Product Management / Product Ops / delivery consultants | **Greenhouse public board JSON** | Free public endpoint (`boards-api.greenhouse.io/v1/boards/hubvisory/jobs`) | Greenhouse JSON | Easy (public API) | **High** | Product consultancy hiring on-target roles, with a machine-readable board. |
| **Urban Linker** | https://www.urbanlinker.com | agency | France (Paris, Lyon, Toulouse, Bordeaux); digital/tech incl. delivery & agile | No API | — | Job page | Easy–Moderate | Med | Broad digital recruiter; SM/Delivery roles among dev-heavy listings. |
| **Aravati** | https://www.aravati.fr | agency | France; digital project management / product / acquisition | No API | — | Job page | Easy–Moderate | Med | Digital PM & product roles. |
| **getpro.co** | https://www.getpro.co | recruitment platform | France; incl. product-role desk | Possible internal API (unverified) | — | Job page | Moderate | Med | Tech-enabled recruiter; product & ops roles. |
| **Generalist agencies with Agile/Delivery desks** (Hays, Robert Walters, Michael Page / PageGroup Technology, Fed IT, Expectra, Hunteed) | e.g. https://www.pagepersonnel.fr , https://www.hays.fr , https://www.robertwalters.fr | agency | France + CH; contract & permanent transformation / delivery / PMO / agile | Mostly none; some (Hunteed) API for partners | — | Job pages; some RSS/alerts | Moderate | Med | High volume of Delivery Manager / Transformation Lead / Agile Coach contract roles. |
| **jobup.ch** | https://www.jobup.ch | board | **French-speaking Switzerland** (#1); all 5 roles at Geneva/Lausanne/Vaud | **No public read API.** JobCloud partner feed (all-jobs or personalised); ApplyWith SDK (OAuth) is apply-only | Partner / paid (`client@jobcloud.ch`, Geneva); ApplyWith key `applywith@jobcloud.ch` | No public RSS | **Hard** — JobCloud anti-bot; Apify scrapers exist as workaround | **High** | Primary Romandie board. Access is commercial; scrape or licensed feed. |
| **jobs.ch** | https://www.jobs.ch | board | Switzerland-wide (#1); Romandie coverage too | Same JobCloud situation as jobup.ch. `@jobcloud/applywith-sdk` on GitHub | Partner / paid; test OAuth env available for ApplyWith | Legacy per-search RSS historically existed — **verify** | Hard | **High** | Same operator (JobCloud) as jobup.ch and JobScout24. |
| **JobScout24.ch** | https://www.jobscout24.ch | board | Switzerland; JobCloud network | Same JobCloud partner programme | Partner / paid | — | Hard | Med | Third JobCloud property; overlapping inventory. |
| **Job-Room / arbeit.swiss** (SECO — Swiss public employment service) | https://www.job-room.ch ; API: https://api.job-room.ch/jobAdvertisements/v1 (docs: https://test-api.job-room.ch/api-docs/jobAdvertisements/v1/) | gov | Switzerland (federal); all sectors incl. FR-speaking cantons | **Yes** — Job-Room Jobs API v1 | **Credentials on request.** Primarily an *employer publication* channel (Stellenmeldepflicht reporting duty); search/read scope more limited | OpenAPI spec published; 3rd-party scrapers (Apify) filter by canton / workload / date | Moderate — official portal, scrapers exist | Med | Swiss equivalent of France Travail but publish-oriented. Worth testing the v1 API for read/search endpoints. |
| **Joinup (joinup.ch)** | https://joinup.ch | board (startups) | Switzerland; largest CH startup job platform, active in Lausanne & Geneva | No public API found | Free to browse | Check for feed | Easy–Moderate — smaller site | Med | Startup roles incl. product/ops/delivery in Romandie. |
| **Swiss Dev Jobs (swissdevjobs.ch)** | https://swissdevjobs.ch | board (IT) | Switzerland; CS/engineering roles incl. some Scrum Master / Agile | Possible JSON endpoint (unverified) | Free to browse | Check for RSS/JSON | Easy–Moderate — modern, lighter stack | Med | Tech board; SM/Agile roles attached to eng teams. Salaries listed. |
| **emploi-romandie.ch** | https://www.emploi-romandie.ch | board | French-speaking Switzerland (Vaud, Genève, Neuchâtel) | No public API found | Free to browse | Check for RSS | Moderate | Med | Romandie-specific generalist board. |
| **EPFL Job Board** | https://jobs.epfl.ch (career centre) | career page / board | Lausanne; tech/engineering, some agile/PM | No public API | Free to browse | Check for feed | Moderate | Low–Med | EPFL-affiliated roles; occasional delivery/agile in spin-offs. |
| **Startupticker.ch jobs** | https://www.startupticker.ch/en/jobs | community board | Switzerland; startup ecosystem | No public API | Free | Newsletter/feed | Easy–Moderate | Low–Med | Startup-ecosystem job listings + funding news (target-company discovery). |
| **TieTalent** | https://tietalent.com | board (tech, matching) | Switzerland + EU; tech incl. some agile/PM | Partner API (employers) | Partner only | — | Hard — auth wall | Low–Med | Candidate-matching model; more dev than agile/product. |
| **jobtic.ch / jobwinner.ch** | https://www.jobtic.ch , https://www.jobwinner.ch | board | Switzerland, generalist | No public API | Free to browse | Some RSS historically | Moderate | Low–Med | Secondary CH generalist boards; long-tail coverage. |

### Company career pages worth monitoring (ATS with machine-readable feeds)

Monitoring is trivial where the employer's ATS exposes a public endpoint. Common patterns:
- **Greenhouse:** `https://boards-api.greenhouse.io/v1/boards/<token>/jobs` (public JSON, no auth).
- **Lever:** `https://api.lever.co/v0/postings/<company>?mode=json` (public JSON, no auth).
- **SmartRecruiters:** `https://api.smartrecruiters.com/v1/companies/<companyId>/postings` (public JSON, no auth — **only if the customer's plan tier has the public Postings feed enabled**).
- **Teamtailor:** per-job-board XML feed, regenerated ~3×/day, URL issued to the partner by the customer (customer must activate it). Client API (JSON) needs a token.
- **Welcome to the Jungle / Welcome Kit:** company profile pages + embeddable widgets; jobs also fan out to Greenhouse/Lever/Workable where connected. No documented open site-wide API.
- **Workday / SuccessFactors (large corporates):** JSON search endpoints exist per tenant but are undocumented and rate-limited.

| Industry | Companies (France) — likely ATS in parentheses | Notes |
|---|---|---|
| **SaaS B2B** | Dataiku (Greenhouse), Contentsquare (Greenhouse), Mirakl (Lever/Greenhouse), Aircall (Greenhouse), Payfit (Lever), Pennylane (Ashby/Lever), Spendesk (Greenhouse), Pigment, ManoMano (SmartRecruiters/Greenhouse), Back Market (Lever), Ledger (Lever), Doctolib (WTTJ/Greenhouse), Swile, Qonto (see fintech) | These hire Product Ops, Delivery/Program Managers, Agile Coaches most consistently. Check each ATS token once, then poll JSON. |
| **Logistics / supply-chain tech** | Shippeo, Sennder FR (ex-Everoad), FretLink, Exotec, Scallog, Forto | Delivery/Ops-heavy orgs; "Delivery Operations" and process-improvement roles appear. |
| **Health / medtech / pharma** | Doctolib, Withings, Owkin, Alan (insurtech-health), Sanofi (Workday), Servier, bioMérieux, Ipsen | Mix of scale-ups (ATS feeds) and pharma (Workday tenants). GxP/regulated context matches candidate profile. |
| **Fintech / banque** | Qonto (Greenhouse), Younited, Alma (Lever), Shine, Swan (Lever), Lydia/Sumeria, October, BNP Paribas (Taleo/Workday), Société Générale (careers site has a dedicated Agile/Scrum Master section) | SG explicitly recruits Agile Master / Scrum Master — monitor `careers.societegenerale.com`. |
| **Travel / mobility** | BlaBlaCar (Lever/Greenhouse), Amadeus (Sophia Antipolis; Workday), Voyage Privé, Getaround, Vinci/Ulys, FREE NOW FR | BlaBlaCar regularly posts Product Ops / Delivery / Agile roles. |
| **Assurance** | AXA (Workday), Alan, Luko, +Simple, Wakam, Stonly, Descartes Underwriting | Digital/insurtech transformation roles = Agile Coach / Delivery Excellence. |

---

## 4. Top picks — free API or RSS feed (build these first)

1. **France Travail – API Offres d'emploi** — free, OAuth2, ~1M calls/mo, real-time, full filters incl. salary & ROME & date. *The* primary source. `https://francetravail.io/data/api/offres-emploi`
2. **France Travail – RSS feeds** — no auth, filterable by family/region/salary band. Zero-friction complement. `https://recrute.francetravail.org/offre-de-emploi/tous-les-flux-rss.aspx`
3. **Adzuna FR API** — free instant key; aggregates many French boards; good Product/Agile volume. Watch the 250/day cap. `https://developer.adzuna.com`
4. **Jooble FR API** — free key per country domain; simple REST. `https://fr.jooble.org` → `jooble.org/api/about`
5. **Greenhouse / Lever / SmartRecruiters public board endpoints** — free, no-auth JSON per company. Covers a large share of French SaaS/fintech/health scale-ups (Hubvisory, Dataiku, Contentsquare, BlaBlaCar, Qonto, Aircall, Payfit, …).
6. **Keljob RSS** — one of the few mainstream FR boards with genuine thematic RSS (by job family & region). Verify current feed URLs. `https://www.keljob.com`
7. **Teamtailor XML feed** — free but requires the target company to activate and share the feed URL (partner-gated, not open).

## 5. Needs a key / paid / partner-only

- **APEC** — partner agreement for XML export; ADEP API is post-only. High value, so pursue a data-partnership or scrape.
- **Talent.com** — publisher XML/API is CPC/monetisation onboarding, not a free key.
- **Jobijoba / Jobrapido** — partner/contact only; no dev API.
- **Welcome to the Jungle** — no official API; third-party resellers (Mantiks, Parse.bot) are paid; partnership otherwise.
- **HelloWork** — JSON feed only for a recruiter's own posted jobs; no search API.
- **Indeed FR** — Publisher API retired, Job Search API closed to new devs; only via paid third-party job-data providers.
- **LinkedIn FR** — no public Jobs API; Talent Solutions is a closed paid partner programme.
- **jobup.ch / jobs.ch / JobScout24.ch (JobCloud)** — partner/commercial feed; ApplyWith SDK is apply-only (needs an access key).
- **Job-Room / arbeit.swiss** — API credentials on request; publication-oriented.
- **Malt / LeHibou / Comet / Crème de la Crème** — no public API; access is via maintaining a strong freelancer profile (inbound model).
- **Meetup API** — GraphQL API now effectively gated behind paid Meetup Pro / partner tiers.

## 6. Open questions

1. **France Travail rate limit:** official page says 10 req/s, community wrappers assume 3 req/s — confirm the real ceiling and the exact monthly quota against the current CGU.
2. **France Travail ROME mapping:** which ROME code(s) best bracket Product Ops / Delivery Manager / Agile Coach / Scrum Master / Continuous Improvement? (Likely `M1402`, `M1805`, `M1806`, `M1503` — but keyword search may outperform ROME filtering for these hybrid roles.)
3. **Keljob / Cadremploi / RegionsJob RSS:** are the historic thematic RSS feeds still live in 2026, and what are the current URL templates?
4. **Free-Work RSS:** does Free-Work still expose RSS for mission/job listings (users asked for it historically)? If not, is the listing HTML stable enough to parse?
5. **jobs.ch legacy RSS:** jobs.ch historically offered per-search RSS — verify whether any RSS survives under JobCloud, or whether everything is now partner-feed only.
6. **Job-Room v1 API:** does `jobAdvertisements/v1` expose a usable *search/read* endpoint (not just publication), and what does "credentials on request" involve for a personal project?
7. **SmartRecruiters public postings:** which specific French target companies have the public Postings feed enabled on their plan tier (it is tier-dependent and off by default on lower plans)?
8. **APEC data partnership:** what are the terms / minimum volume for the standardised XML export "par convention de partenariat"? Is an individual eligible or only recruiters/job boards?
9. **Welcome to the Jungle:** is there any lightweight per-company JSON (e.g. `api.welcometothejungle.com`) that is tolerated for low-volume polling, or is scraping the only route?
10. **Aggregator overlap / dedup:** France Travail already ingests consenting partner boards, and Adzuna/Jooble aggregate many of the same French boards — need a dedup strategy (canonical URL + company+title+location hash) before adding more aggregators.
11. **Meetup access:** is a paid Meetup tier justified, or is scraping the ~6 target FR agile/product groups' event pages sufficient for hiring signal?
