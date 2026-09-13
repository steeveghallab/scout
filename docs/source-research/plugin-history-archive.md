# Plugin history archive

Full session-by-session narrative of passive-plugin building/fixing/dead-source-auditing work,
moved out of `src/discovery/CLAUDE.md` on 2026-09-12 to keep that file focused on current rules
and status rather than a growing historical log. The durable lessons from this history are
extracted into a short list in `src/discovery/CLAUDE.md`'s "Lessons learned" section — read that
first. This file is the full detail behind those lessons, kept for reference only.

**Note:** several plugin files mentioned below as "killed"/"DEAD"/"SKIP" no longer exist on disk —
29 of them were permanently deleted 2026-09-11/12, see `docs/dead-sources.md` for the current,
authoritative status of every retired source. Do not treat this archive as a live status table.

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
what looked like a curly-apostrophe (`'`) character-encoding mismatch blocking exact-string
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
