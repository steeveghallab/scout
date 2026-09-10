# Dead / Skipped Sources — All Sessions

Updated 2026-09-10 (E13). **Verify URLs in a browser before building — site structure changes without warning.**

---

## Fixed in E13 (2026-09-10)

| Plugin | What changed | Result |
|---|---|---|
| [wttj.py](../src/discovery/sources/passive/wttj.py) | Rewrote as Algolia API (key from config `wttj.algolia_key`) | **500 jobs** |
| [hellowork.py](../src/discovery/sources/passive/hellowork.py) | New URL + Playwright rebuild; absorbs regionsjob | **25 jobs** |
| [la_french_tech.py](../src/discovery/sources/passive/la_french_tech.py) | New domain `la-french-tech.welcomekit.co` + Algolia API | **277 jobs** |
| [pagepersonnel_fr.py](../src/discovery/sources/passive/pagepersonnel_fr.py) | New URL `/jobs/chef-de-produit/france` + Playwright | **55 jobs** |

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

Domain gone, platform shut down, model changed to login-only, or hard-blocked. Plugin stays as SKIP stub.

| Plugin | URL | Why dead |
|---|---|---|
| [working_nomads.py](../src/discovery/sources/passive/working_nomads.py) | https://www.workingnomads.com/ | Paywall — premium subscription required on all product management URL patterns (confirmed E13 2026-09-10) |
| [robert_walters_fr.py](../src/discovery/sources/passive/robert_walters_fr.py) | https://www.robertwalters.fr/ | 403 on all listing URLs — Cloudflare/IP block (confirmed E13 2026-09-10) |
| [meteojob.py](../src/discovery/sources/passive/meteojob.py) | https://www.meteojob.com/ | CAPTCHA anti-bot block on all listing pages (confirmed E13 2026-09-10) |
| [licorne_society.py](../src/discovery/sources/passive/licorne_society.py) | https://jobs.licornesociety.com/ | DNS dead — NameResolutionError (confirmed E13 2026-09-10) |
| [urban_linker.py](../src/discovery/sources/passive/urban_linker.py) | https://www.urban-linker.com/ | DNS dead — NameResolutionError (confirmed E13 2026-09-10) |
| [hibyrd.py](../src/discovery/sources/passive/hibyrd.py) | https://www.hibyrd.com/ | SSL EOF error — site not reachable (confirmed E13 2026-09-10) |
| [getpro.py](../src/discovery/sources/passive/getpro.py) | https://www.getpro.com/ | Connection timeout (confirmed E13 2026-09-10) |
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
| [regionsjob.py](../src/discovery/sources/passive/regionsjob.py) | https://www.regionsjob.com/ | Acquired by HelloWork — all URLs redirect; covered by hellowork.py |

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
