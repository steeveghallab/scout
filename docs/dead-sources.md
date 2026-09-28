# Dead Sources

Sources that do not work for job search. **Do not rebuild one without a new, specific reason to
believe the site changed** — re-probe it live first.

---

## RETIRED — plugin file deleted

| Plugin (deleted) | Why dead | Usable as a company source? |
|---|---|---|
| wttj.py | Public job search replaced by a profile-matching funnel; the Algolia key expires on every WTTJ JS deploy | No — bot challenge |
| jobtic_ch.py | Headless detection defeats Playwright; "job" links are social-share buttons | No content |
| joinup_ch.py | Domain 404s on all paths | No content |
| jobteaser.py | HTTP 403 | Blocked |
| lesjeudis.py | Login required to view any job | Login wall |
| meteojob.py | CAPTCHA/DataDome on all listing pages | Blocked |
| regionsjob.py | Redirects to hellowork.com (covered by hellowork.py) | Same company |
| jobijoba_fr.py | Content never renders, even with Playwright | No content |
| jobrapido_fr.py | Job cards are `onClick`-only, no `href` | No content |
| scrum_league.py | AWS WAF bot challenge | Blocked |
| frenchproduit.py | Vue SPA, "JS required" even under Playwright | No content |
| cadremploi.py | Cloudflare challenge | Blocked |
| hibyrd.py | Connection timeout | Unreachable |
| wefiit.py | HTTP 404 | No content |
| millenials_io.py | HTTP 404 | No content |
| lehibou.py | HTTP 404, parking page | Parked |
| cremedelacreme.py | HTTP 404 | No content |
| shakers.py | shakers.com is a restaurant | — |
| women_in_product.py | Domain parked / for sale | Parked |
| agile_france.py | Domain for sale | Parked |
| chooseyourboss.py | HTTP 403; no job cards without an account | Blocked |
| getpro.py | Connection timeout | Unreachable; agency, anonymizes clients |
| robert_walters_fr.py | HTTP 403 + anti-bot | Agency, anonymizes clients |
| aravati.py | HTTP 404 | No content |
| urban_linker.py | `urbanlinker.com` is a client-rendered SPA shell | Boutique agency, no client list |
| comet.py | Staffing consultancy, no job postings | No client references published |
| talroo.py | B2B employer ad platform, not a job board | No named-employer directory |
| reforge_jobs.py | Jobs page removed (acquired by Miro) | No public directory |
| product_led_alliance.py | productled.com/jobs returns 404 | Member directory is gated |
| tietalent.py | B2B recruitment-data SaaS, no candidate job board | `/en/companies` is marketing only |
| la_french_tech.py | No jobs section | Replaced by active `frenchtech120.py` |

---

## Dead for job search, kept for the active track

| Passive plugin | Status | Active plugin |
|---|---|---|
| `licorne_society.py` | `jobs.licornesociety.com` does not resolve. The main site has a live job board at `www.licornesociety.com/jobs` (categories incl. Product Manager, Product Owner, Chief of Staff; a 100% remote filter at `/jobs/teletravail`) that no plugin reads | `active/licorne_society.py` — startup lists |

---

## Not a job board (never built)

| Source | URL | Reason |
|---|---|---|
| scrum_fr | https://www.scrum.fr/ | Training/certification site |
| agileeducation_org | — | One curated job link |
| les_pepites_tech | — | Jobs 3+ years old |
| agilealliance_careers | — | JS-loaded shell |
| scrumalliance_agilecareers | — | 2 jobs, wrong category |
| sepe_empleate | — | Landing page only |
