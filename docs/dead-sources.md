# Dead / Skipped Sources — All Sessions

Updated 2026-09-10. Restructured by action priority.
**Verify URLs in a browser before building — site structure changes without warning.**

---

## HIGH ROI — Fix in E13 (priority 1)

| Plugin | Current status | Correct approach | Expected value |
|---|---|---|---|
| [wttj.py](../src/discovery/sources/passive/wttj.py) | SKIP — public UI removed in 2026 | **Algolia API**: `POST https://csekhvms53-dsn.algolia.net/1/indexes/*/queries`; App ID `CSEKHVMS53`; index `wk_cms_jobs_production`; public key (store in `wttj.algolia_key` config); no browser needed | 30–50 K jobs in index |
| [hellowork.py](../src/discovery/sources/passive/hellowork.py) | SKIP — URL was wrong (404) | **New URL**: `https://www.hellowork.com/fr-fr/emploi/metier_product-manager.html`; 650+ jobs confirmed Sep 2026; Playwright required. Also absorbs regionsjob (which now redirects here). | 650+ jobs |
| [working_nomads.py](../src/discovery/sources/passive/working_nomads.py) | SKIP — old category URL paywalled | **New URL**: `/remote-product-management-jobs` (also try `/remote-product-manager-jobs`, `/remote-product-owner-jobs`); old `/?category=product-management` is paywalled; new clean URLs appear login-free — **confirm before building** | 100+ remote PM jobs |
| [la_french_tech.py](../src/discovery/sources/passive/la_french_tech.py) | SKIP — `jobs.lafrenchtech.com` DNS dead | **New domain**: `https://la-french-tech.welcomekit.co/` — public WelcomeKit board, confirmed live Sep 2026, French Tech startup jobs across all sectors | French Tech startup jobs |

---

## MEDIUM ROI — Fix in E13 (priority 2)

| Plugin | Current status | Correct approach |
|---|---|---|
| [robert_walters_fr.py](../src/discovery/sources/passive/robert_walters_fr.py) | SKIP — homepage URL had no jobs | **New URL**: `https://www.robertwalters.fr/expertise/marketing-et-commercial/offres-d-emploi-chef-de-produit.html`; confirmed live Sep 2026 |
| [meteojob.py](../src/discovery/sources/passive/meteojob.py) | SKIP — cookie wall blocks page | **Cookie dismissal in Playwright**: try `#didomi-notice-agree-button`, `#onetrust-accept-btn-handler`, `button[id*='accept']` before waiting for job cards; Apify scraper confirms the site IS scrapable once consent is dismissed |
| [pagepersonnel_fr.py](../src/discovery/sources/passive/pagepersonnel_fr.py) | SKIP — wrong URL (0 job links) | **New URL**: `https://www.pagepersonnel.fr/jobs/chef-de-produit/france`; JS-rendered, Playwright required |

---

## RE-PROBE — Connection errors (possibly transient)

These were probed once in E4 (2026-09-08) and returned connection errors — not 404s. A single probe is not definitive. Re-probe with `requests.get(url, timeout=15)` before writing them off.

| Plugin | URL | Last probe result | Action |
|---|---|---|---|
| [licorne_society.py](../src/discovery/sources/passive/licorne_society.py) | https://jobs.licornesociety.com/ | Connection error 2026-09-08 | `requests.get` re-probe |
| [urban_linker.py](../src/discovery/sources/passive/urban_linker.py) | https://www.urban-linker.com/offres-emploi | Connection error 2026-09-08 | `requests.get` re-probe |
| [hibyrd.py](../src/discovery/sources/passive/hibyrd.py) | https://www.hibyrd.com/jobs | Connection error 2026-09-08 | `requests.get` re-probe |
| [getpro.py](../src/discovery/sources/passive/getpro.py) | https://www.getpro.com/candidats/jobs | Connection error 2026-09-08 | `requests.get` re-probe |

---

## DIFFICULT — Low ROI (leave as SKIP)

Technically reachable but too fragile or too complex to extract reliably. Not worth building.

| Plugin | Problem | Why not worth building |
|---|---|---|
| [cadremploi.py](../src/discovery/sources/passive/cadremploi.py) | Cloudflare blocks on 2nd request | IUAM challenge — cannot be dismissed without paid proxy or CAPTCHA service; unreliable |
| [frenchproduit.py](../src/discovery/sources/passive/frenchproduit.py) | Vue.js SPA — "JS required" even in Playwright | SSR fully disabled; no DOM content after render; no public API found |
| [jobrapido_fr.py](../src/discovery/sources/passive/jobrapido_fr.py) | Job cards use `onClick` only — no `href` | Would require simulating a click per card → capturing navigation → parsing URL; unreliable at scale |
| [chooseyourboss.py](../src/discovery/sources/passive/chooseyourboss.py) | Keyword search → generic IT redirect | No way to filter PM roles without an account; no job cards render without login |
| [jobijoba_fr.py](../src/discovery/sources/passive/jobijoba_fr.py) | Results never appear after 8s Playwright wait | Dynamic loading never completes; no selector/timeout combination works |

---

## CONFIRMED DEAD — No fix

Domain gone, platform shut down, or model changed to login-only. Plugin stays as SKIP stub.

| Plugin | URL | Why dead |
|---|---|---|
| [shakers.py](../src/discovery/sources/passive/shakers.py) | https://www.shakers.com/en/jobs | Domain taken by a Virginia restaurant; Spanish freelance platform gone |
| [joinup_ch.py](../src/discovery/sources/passive/joinup_ch.py) | https://www.joinup.ch/jobs | Domain 404 on all paths including homepage |
| [jobtic_ch.py](../src/discovery/sources/passive/jobtic_ch.py) | https://www.jobtic.ch | Headless detection — JS never executes; all pages fail |
| [agile_france.py](../src/discovery/sources/passive/agile_france.py) | https://www.agilefrance.fr/ | Domain for sale (Dovendi broker) |
| [product_led_alliance.py](../src/discovery/sources/passive/product_led_alliance.py) | https://productled.com/jobs | HTTP 404 — page removed |
| [reforge_jobs.py](../src/discovery/sources/passive/reforge_jobs.py) | https://www.reforge.com/jobs | Acquired by Miro March 2026; jobs page removed; not a board anymore |
| [talroo.py](../src/discovery/sources/passive/talroo.py) | https://www.talroo.com/ | B2B employer ad platform for frontline workers — not browsable as a job seeker |
| [wefiit.py](../src/discovery/sources/passive/wefiit.py) | https://wefiit.com/offres | HTTP 404 |
| [aravati.py](../src/discovery/sources/passive/aravati.py) | https://www.aravati.fr/offres-emploi | HTTP 404 |
| [millenials_io.py](../src/discovery/sources/passive/millenials_io.py) | https://millenials.io/offres | HTTP 404 |
| [cremedelacreme.py](../src/discovery/sources/passive/cremedelacreme.py) | https://cremedelacreme.io/fr/jobs | HTTP 404 |
| [lehibou.py](../src/discovery/sources/passive/lehibou.py) | https://www.le-hibou.com/missions | HTTP 404 |
| [comet.py](../src/discovery/sources/passive/comet.py) | https://www.comet.co/ | Job listing page 404 |
| [lennys_jobs.py](../src/discovery/sources/passive/lennys_jobs.py) | https://jobs.lennysnewsletter.com/jobs | DNS dead — `net::ERR_NAME_NOT_RESOLVED` |
| [scrum_league.py](../src/discovery/sources/passive/scrum_league.py) | https://scrum.org/resources/jobs | AWS WAF "Human Verification Error" — headless browser blocked |
| [women_in_product.py](../src/discovery/sources/passive/women_in_product.py) | https://www.womenin.co/product-management-jobs | Domain parked/for sale on GoDaddy |
| [lesjeudis.py](../src/discovery/sources/passive/lesjeudis.py) | https://lesjeudis.com/emplois | Site rebuilt — account login required to view any jobs |
| [regionsjob.py](../src/discovery/sources/passive/regionsjob.py) | https://www.regionsjob.com/... | Acquired by HelloWork — all URLs redirect; covered by HelloWork fix in E13 |

---

## Do NOT touch — ToS risk

| Plugin | URL | Reason |
|---|---|---|
| [indeed_es.py](../src/discovery/sources/passive/indeed_es.py) | https://www.indeed.es/jobs | ToS prohibits automation; Publisher API returns 403 |
| [indeed_fr.py](../src/discovery/sources/passive/indeed_fr.py) | https://fr.indeed.com/jobs | Same as indeed_es |
| [glassdoor.py](../src/discovery/sources/passive/glassdoor.py) | https://www.glassdoor.com/Job/jobs.htm | Developer API dead; GraphQL auth-gated; ToS prohibits |
| [wellfound.py](../src/discovery/sources/passive/wellfound.py) | https://wellfound.com/jobs | No public API (dead since 2023); Cloudflare anti-bot; ToS risk |
| [tietalent.py](../src/discovery/sources/passive/tietalent.py) | https://app.tietalent.com/ | Pivoted to B2B; candidate listings require account |

---

## Skipped — not a job board (no plugin ever built)

| Source | URL | Reason |
|---|---|---|
| scrum_fr | https://www.scrum.fr/ | Training/certification site — no job listings |
| agileeducation_org | — | Manually curated 1 job link — not a board |
| les_pepites_tech | — | Jobs are 3+ years stale |
| agilealliance_careers | — | JS-loaded /jobs/ returns 5 KB shell |
| scrumalliance_agilecareers | — | Only 2 jobs, wrong category (clinical/healthcare) |
| sepe_empleate | — | Only 8 KB landing page — no job listings |
