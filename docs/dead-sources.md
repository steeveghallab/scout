# Dead / Skipped Sources — All Sessions

Updated 2026-09-13. **Verify URLs in a browser before building — site structure changes without warning.**

---

## RETIRED 2026-09-11 — plugin file deleted, do not rebuild or re-audit

These 29 were re-confirmed genuinely dead/blocked for job search in a full live-probe re-audit
(2026-09-11), then separately checked for a completely different use — repurposing as an
active-track company/contact-discovery source instead of a job board. Neither use survived: each
one is either a bot-wall/login-wall/dead-domain that blocks all extraction equally, or a live
recruitment agency / B2B ad platform that anonymizes its actual clients (no browsable
named-employer list found on any of them). **Plugin files deleted. Do not recreate these without a
new, specific reason to believe the underlying site has changed.**

| Plugin (deleted) | Why dead | Active-track check |
|---|---|---|
| wttj.py | Public job search replaced by profile-matching funnel (2026); Algolia workaround needs a manually-extracted key that expires on every WTTJ JS deploy — not viable unattended | Bot-challenge blocks this too |
| jobtic_ch.py | Headless detection defeats even Playwright; "job" links are repeated social-share buttons | No real content of any kind |
| joinup_ch.py | Domain 404s on all paths including homepage | No real content |
| jobteaser.py | HTTP 403 as of 2026-09-11 (was working before) | Blocked equally |
| lesjeudis.py | Account login required to view any job | Login wall blocks equally |
| meteojob.py | CAPTCHA/DataDome block on all listing pages | Blocked equally |
| regionsjob.py | Acquired by HelloWork — all URLs redirect to hellowork.com (covered by hellowork.py) | N/A — same company, same coverage |
| jobijoba_fr.py | Dynamic content never renders even after 8s Playwright wait | No real content |
| jobrapido_fr.py | Job cards are `onClick`-only, no `href`; re-probed with Playwright — only nav/legal links exist | No real content |
| scrum_league.py | AWS WAF "Human Verification Error" bot-challenge | Blocked equally |
| frenchproduit.py | Vue.js SPA, SSR fully disabled — "JS required" message renders even under full Playwright | No real content |
| cadremploi.py | Cloudflare IUAM challenge, cannot be dismissed without a paid proxy/CAPTCHA service | Blocked equally |
| hibyrd.py | Connection timeout on its own configured domain | Site unreachable |
| wefiit.py | HTTP 404 on its own configured URL | No real content |
| millenials_io.py | HTTP 404 on its own configured URL | No real content |
| lehibou.py | HTTP 404, 196-byte parking-page-sized response | Parked, nothing to extract |
| cremedelacreme.py | HTTP 404 on its own configured URL | No real content |
| shakers.py | shakers.com is now literally a Virginia restaurant | N/A |
| women_in_product.py | Domain parked/for sale, redirects to a near-empty parking page | Parked, nothing to extract |
| agile_france.py | Domain for sale (Dovendi broker) | Parked, nothing to extract |
| chooseyourboss.py | HTTP 403; no job cards render without an account | Blocked equally |
| getpro.py | Connection timeout on its own domain | Agency site unreachable; would anonymize clients anyway |
| robert_walters_fr.py | HTTP 403 + Playwright `networkidle` timeout — active anti-bot | Recruitment agency — anonymizes clients even when live |
| aravati.py | HTTP 404 on its own configured URL | No real content |
| urban_linker.py | Real domain is `urbanlinker.com` (no hyphen) but it's a pure client-rendered SPA shell, zero server-side links | Also just a boutique recruitment agency — no client-logos/case-study page found |
| comet.py | Root domain alive but is a B2B staffing/transition-management consultancy (portage salarial) — no individual job postings anywhere | Searched for client references/case studies — none published |
| talroo.py | Live B2B employer ad platform for frontline/hourly workers, not a consumer job board | Only generic case studies, no browsable named-employer directory |
| reforge_jobs.py | Acquired by Miro, jobs page removed (redirects to /not-found) | Alumni/client base is real (Workday, Xero, SAP, etc. cited in press) but no public browsable directory exists — only marketing mentions |
| product_led_alliance.py | productled.com/jobs returns 404 | Root site has a real 13,000-member community, but the member directory is explicitly members-only/gated — fails the "actually accessible" bar |
| tietalent.py | Fully pivoted to a B2B "data layer for recruitment" SaaS, no candidate-facing job board | Checked `/en/companies` live 2026-09-13 — pure marketing page, 9 client logos as testimonials, no browsable directory, nothing to scrape. Confirmed dead end, not just marginal. |

---

## Resolved — passive dead ends that led to a built ACTIVE-track source

Two of the three "kept, worth a closer look" leads from 2026-09-11/12 turned into real, working
active-track plugins (2026-09-13) — see `src/discovery/sources/active/`. The *passive* plugins of
the same/similar name stay dead for job search (kept on disk, not retired, since they're the
reason these active sources exist) — don't confuse the two files.

| Passive dead end | Led to | Active plugin | Status |
|---|---|---|---|
| `la_french_tech.py` — WelcomeKit domain dead end, own "job offers" link points back to itself | `frenchtech120.numeum.fr` (French Tech 120/Next40/Green20 directory) | `src/discovery/sources/active/frenchtech120.py` | **Built 2026-09-13.** Server-rendered despite looking JS-heavy — plain `requests` works, no Playwright needed. 263 companies across 8 pages, each with name, description, **website URL** (solves the domain-resolution question), and program/tech tags. |
| `licorne_society.py` — `jobs.` subdomain DNS-dead | Root site's public startup lists | `src/discovery/sources/active/licorne_society.py` | **Built 2026-09-13.** Static HTML, scrapes the "French unicorns" list (30 companies: name, valuation, description). No domain per entry — name-only dedup. Other list pages on the same site (Web3, Made in France, Impact 40/120) not yet added. |

Run both via `python scripts/run_companies.py` — see `scripts/CLAUDE.md`.

---

## Do NOT touch — ToS risk (unchanged; policy applies to company data too, not just jobs)

| Plugin | URL | Reason |
|---|---|---|
| indeed_es.py | https://www.indeed.es/jobs | ToS prohibits automation; Publisher API returns 403 |
| indeed_fr.py | https://fr.indeed.com/jobs | Same as indeed_es |
| glassdoor.py | https://www.glassdoor.com/Job/jobs.htm | Developer API dead; GraphQL auth-gated; ToS prohibits. Would have rich company/culture data if this policy ever changes |
| wellfound.py | https://wellfound.com/jobs | No public API (dead since 2023); Cloudflare anti-bot; ToS risk. Fundamentally a startup/company directory (team, funding, hiring signals) — the most valuable of the four if the policy ever changes, but same legal-risk reasoning applies to scraping it for company data as for jobs |

---

## Fixed and currently live (for reference — not dead)

| Plugin | What changed |
|---|---|
| hellowork.py | Correct URL found + rebuilt (2026-09-11); absorbs regionsjob's former coverage |
| pagepersonnel_fr.py | Was already fixed by a prior session, just never marked done; two real bugs (salary regex, missing description) fixed 2026-09-11 |
| lennys_jobs.py | Site came back online after a DNS-dead period; rebuilt as a Playwright plugin (2026-09-11) |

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
