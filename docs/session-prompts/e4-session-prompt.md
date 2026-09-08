# E4 Session Prompt — HTML Scrapers
Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## What E4 covers

HTML scrapers using BeautifulSoup + lxml. No API keys. Some sources may need Playwright (mark `NEEDS_BROWSER=True`). Covers ~60 sources from `docs/source-research/feasibility.csv` where `ease_actual=E4`, plus 3 carry-over plugins from E3 that need to be rewritten from dead RSS skeletons to real HTML scrapers.

---

## Baseline — what already exists (do not rebuild, do not touch)

### Plugin files already in `src/discovery/sources/passive/`

**E1 — 14 plugins, all working:**

| File | Tier | Status |
|---|---|---|
| remoteok.py | core | OK (~100) |
| remotive.py | core | OK (~34) |
| himalayas.py | core | OK (~100) |
| jobicy.py | core | OK (~10) |
| arbeitnow.py | core | OK (~113) |
| greenhouse.py | core | OK (~441) — ATS; tokens: typeform, wallapop, newrelic, gitlab, remotecom, n26, dataiku, doctolib, mirakl |
| smartrecruiters.py | core | OK (~22) — ATS; tokens: DeliveryHero, Wallbox |
| lever.py | core | OK (19) — ATS; tokens: qonto, aircall, contentsquare, ledger, swile, pigment, doctrine, agicap, malt |
| ashby.py | core | OK (0 jobs, tokens valid) — ATS; tokens: perk, preply, docplanner, alan, spendesk, pennylane, backmarket, voodoo, sorare, kaizen |
| landing_jobs.py | best_effort | OK (~11) |
| recruitee.py | best_effort | OK (~9) — ATS; token: holded |
| workable.py | best_effort | OK (0 jobs, tokens valid) |
| personio.py | best_effort | OK (1) — tokens: fever, preply |
| careerjet.py | best_effort | SKIPPED — needs free affid from careerjet.com/partners/ |
| wttj.py | experimental | NEEDS_BROWSER — Next.js SPA, no data in server HTML (as of E1 probe) |
| working_nomads.py | experimental | NEEDS_BROWSER — AngularJS SPA |

**E2 — 8 plugins built 2026-09-07, UNVERIFIED (need API keys in config.yaml):**

| File | Tier | Key(s) needed |
|---|---|---|
| adzuna.py | core | adzuna.app_id + adzuna.app_key — 1,000 calls/month |
| france_travail.py | core | france_travail.client_id + client_secret — OAuth2; also returns FT's own employer vacancies |
| themuse.py | best_effort | none — public API |
| reed.py | best_effort | reed.api_key |
| findwork.py | best_effort | findwork.api_key |
| infojobs_api.py | best_effort | apify.api_key — Apify actor for Spain |
| usajobs.py | best_effort | usajobs.api_key + usajobs.user_agent |
| job_room_swiss.py | best_effort | apify.api_key — same Apify key as infojobs |

**E3 — 5 plugins built + tested 2026-09-08:**

| File | Tier | Status |
|---|---|---|
| weworkremotely.py | best_effort | OK (91) — all-jobs RSS; title format "Company: Title" |
| teamtailor.py | best_effort | OK (3+) — JSON Feed format (not JSON:API); default slugs: schibsted, softonic |
| jobspresso.py | experimental | BROKEN placeholder — RSS dead; **rewrite in E4** |
| nodesk.py | experimental | BROKEN placeholder — no RSS, JS-rendered; **rewrite in E4** |
| tecnoempleo.py | experimental | BROKEN placeholder — no RSS; **rewrite in E4** |

`france_travail_rss.py` was created and deleted — France Travail has no RSS; their jobs are already returned by `france_travail.py` (E2). Do not recreate it.

---

### Key source files to read before writing anything

**`src/discovery/base.py`** — the base class every plugin extends. Critical: a `_src_name()` method was added in E3 to fix a bug where `self.SOURCE_NAME` always resolved to `""` (the base class default) because plugins define `SOURCE_NAME` at module level, not as a class attribute. This caused all plugins to share a single cache file in multi-source runs. The fix uses `sys.modules` to look up `SOURCE_NAME` from the plugin's own module. **Do not touch `base.py`.**

Key methods available in every plugin:
- `self._load_cache()` → `list[dict] | None` — returns cached records if < 24h old
- `self._save_cache(records)` — writes only if `len(records) >= 1`
- `self._src_name()` — returns the correct SOURCE_NAME for this plugin
- `self._norm(text)` — lowercase + strip punctuation + collapse whitespace
- `self._detect_language(text)` → `"en" | "fr" | "es"`
- `self._matches_profile(normalized, profile)` — keep filter (called by `run()`, not by `normalize()`)
- `self.timeout_scraper` — 15s (from config)
- `self.timeout_api` — 10s (from config)
- `self.max_pages` — from `network.max_pages_per_source` (default 5)
- `self.config` — full config dict

Scraper delay: `self.config.get("network", {}).get("scraper_delay_seconds", 2)`

**`src/discovery/CLAUDE.md`** — authoritative source list with per-source status. Update the E4 table here after each plugin is built.

**`config/config.example.yaml`** — update when adding new config keys.

---

### Current state of the 3 E3 carry-over files (full content)

**`src/discovery/sources/passive/jobspresso.py`**
- RSS at `https://jobspresso.co/job-listings/feed/` returns valid XML but 0 `<item>` elements — the feed is broken server-side
- Site has ~20 live remote jobs at `https://jobspresso.co/remote-jobs/` in plain HTML
- **Rewrite `fetch()` and `normalize()` as a BeautifulSoup scraper. Keep `SOURCE_NAME="jobspresso"`, `SOURCE_TIER="experimental"`, class name `JobspressoSource`. Remove `feedparser` import.**

**`src/discovery/sources/passive/nodesk.py`**
- All RSS paths (`/remote-jobs/feed/`, `/feed/`, `/jobs.rss`) return 404
- Site blocks plain UAs — existing file already has a browser-like User-Agent header
- Site appears JS-rendered — no job data found in server HTML during E3
- **Fetch `https://nodesk.co/remote-jobs/` and inspect. If no job data: set `NEEDS_BROWSER=True`, rewrite as Playwright scraper, keep `SOURCE_TIER="experimental"`. If server HTML has data: write BeautifulSoup scraper.**

**`src/discovery/sources/passive/tecnoempleo.py`**
- All RSS URL patterns tried returned 404
- Spain's largest tech job board; server HTML returns 200
- **Rewrite as BeautifulSoup scraper. Start with `https://www.tecnoempleo.com/ofertas-trabajo/`. Inspect pagination before coding. `posting_language="es"`.**

---

## Plugin pattern (mandatory — every new plugin must follow this exactly)

```python
SOURCE_NAME = "source_name"          # snake_case, unique, module-level (NOT a class attribute)
SOURCE_TIER = "core"|"best_effort"|"experimental"
MIN_EXPECTED_RESULTS = N             # a run returning fewer logs SUSPECT
NEEDS_BROWSER = False                # True = Playwright required; plugin skipped if unavailable

from discovery.base import BaseSource

class XxxSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached
        # ... fetch, scrape, paginate ...
        self._save_cache(records)    # only if len(records) >= 1
        return records

    def normalize(self, raw: dict) -> dict:
        return {
            "source": SOURCE_NAME,
            "external_id": str(...),
            "title": ...,
            "company_name": ...,
            "company_domain": None,   # domain string if known, else None
            "url": ...,
            "location": ...,
            "remote": True|False,     # True only if explicitly stated in the posting
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "posting_language": self._detect_language(title),  # or hardcode "fr"/"es"
            "date_posted": ...,       # ISO date string or None
            "date_found": date.today().isoformat(),
            "tags": [],
            "raw_data": raw,          # always the full raw dict, never trimmed
        }
```

Scraping rules:
- `verify=False`, `timeout=self.timeout_scraper` on every request
- `User-Agent: scout-job-tool/1.0` — switch to browser-like UA if the site blocks it
- Pagination: respect `self.max_pages`; call `time.sleep(scraper_delay_seconds)` between pages to the same domain
- No retry on 403/404 — log warning, return what you have. 1 retry on timeout/5xx only
- Parse with `BeautifulSoup(html, "lxml")`
- Everything stored in `raw_data` must be JSON-serializable (strings, lists, dicts — no BS4 Tag objects)
- `posting_language`: for FR-only boards hardcode `"fr"`; for ES-only boards hardcode `"es"`; otherwise `self._detect_language(title)`

---

## Priority 1 — E3 carry-overs (rewrite existing files)

See "Current state of the 3 E3 carry-over files" above for full context on each.

Test each with `scout search --source <name> --test --refresh` before moving to the next.

---

## Priority 2 — Straightforward server-rendered scrapers

All confirmed 200 text/html, no known anti-bot. Build as best_effort unless noted.

| Plugin file | SOURCE_NAME | Region | URL | Notes |
|---|---|---|---|---|
| fourday_week.py | fourday_week | global | https://4dayweek.io/remote-jobs | ~7500 jobs; paginate via `?page=N`; remote=True |
| dailyremote.py | dailyremote | global | https://dailyremote.com/remote-product-jobs | Product-focused remote board |
| dynamite_jobs.py | dynamite_jobs | global | https://www.dynamitejobs.com | Remote jobs |
| jobgether.py | jobgether | global | https://jobgether.com | Global remote |
| jobfluent.py | jobfluent | es | https://www.jobfluent.com/jobs-barcelona | BCN-focused; language=es |
| manfred.py | manfred | es | https://www.getmanfred.com | Spanish tech community board; language=es |
| ticjob.py | ticjob | es | https://ticjob.es | Spanish IT; language=es |
| shakers.py | shakers | es | https://www.shakers.eu | Spanish freelance/project platform |
| paradigma_digital.py | paradigma_digital | es | https://www.paradigmadigital.com/empleo/ofertas/agile-coach/ | Single agile-roles page |
| kairosds.py | kairosds | es | https://jobs.kairosds.com | Spanish tech consultancy careers |
| remotefr.py | remotefr | fr | https://www.remotefr.com | French remote board; language=fr |
| jobs_makesense.py | jobs_makesense | fr | https://jobs.makesense.org | Impact/social board; language=fr |
| les_pepites_tech.py | les_pepites_tech | fr | https://lespepitestech.com | French tech community job section; language=fr |
| scrum_fr.py | scrum_fr | fr | https://www.scrum.fr | Scrum community job listings section; language=fr |
| agileeducation_org.py | agileeducation_org | global | https://agileeducation.org/scrum-careers-jobs/ | Agile/Scrum niche |
| agilealliance_careers.py | agilealliance_careers | global | https://careers.agilealliance.org/ | ColdFusion server-rendered |
| scrumalliance_agilecareers.py | scrumalliance_agilecareers | global | https://scrumalliance.careerwebsite.com/jobseeker/search/results/ | YM Careers platform — probe was blocked from prober IP; test in-session first |
| sepe_empleate.py | sepe_empleate | es | https://www.empleate.gob.es | Spanish government board; language=es |
| germantechjobs_de.py | germantechjobs_de | dach | https://germantechjobs.de | DACH tech |
| joinup_ch.py | joinup_ch | ch | https://joinup.ch | Swiss jobs |
| swissdevjobs_ch.py | swissdevjobs_ch | ch | https://swissdevjobs.ch | Swiss dev jobs |
| jobtic_ch.py | jobtic_ch | ch | https://www.jobtic.ch | Swiss IT |

---

## Priority 3 — French job boards

| Plugin file | SOURCE_NAME | URL | Notes |
|---|---|---|---|
| apec.py | apec | https://www.apec.fr | French executive jobs; language=fr; find keyword+location search URL |
| cadremploi.py | cadremploi | https://www.cadremploi.fr | French cadres; language=fr |
| hellowork.py | hellowork | https://www.hellowork.com | French board; language=fr |
| lesjeudis.py | lesjeudis | https://www.lesjeudis.com | French IT; language=fr |
| meteojob.py | meteojob | https://www.meteojob.com | French; language=fr |
| regionsjob.py | regionsjob | https://www.regionsjob.com | French regional; language=fr |
| chooseyourboss.py | chooseyourboss | https://www.chooseyourboss.com | French; language=fr |
| jobteaser.py | jobteaser | https://www.jobteaser.com | French; language=fr |
| jobijoba.py | jobijoba | https://www.jobijoba.com | French aggregator; language=fr |
| jobrapido_fr.py | jobrapido_fr | https://fr.jobrapido.com | French; language=fr |

---

## Priority 4 — French agencies and freelance platforms

Low volume but on-target (product/agile niche in France). `SOURCE_TIER="best_effort"` unless the page is fragile.

| Plugin file | SOURCE_NAME | Kind | URL |
|---|---|---|---|
| licorne_society.py | licorne_society | agency | https://www.licornesociety.com/recrutement/product |
| wefiit.py | wefiit | agency | https://www.wefiit.com |
| urban_linker.py | urban_linker | agency | https://www.urbanlinker.com |
| aravati.py | aravati | agency | https://www.aravati.fr |
| ageelink.py | ageelink | agency | https://ageelink.com |
| millenials_io.py | millenials_io | agency | https://www.millenials.io |
| hibyrd.py | hibyrd | agency | https://www.hibyrd.fr/nos-expertises/agilite.html |
| robert_walters_fr.py | robert_walters_fr | agency | https://www.robertwalters.fr |
| pagepersonnel_fr.py | pagepersonnel_fr | agency | https://www.pagepersonnel.fr |
| getpro.py | getpro | scrape | https://www.getpro.co |
| comet.py | comet | freelance | https://www.comet.co |
| lehibou.py | lehibou | freelance | https://www.lehibou.com |
| collective_work.py | collective_work | freelance | https://www.collective.work |
| cremedelacreme.py | cremedelacreme | freelance | https://www.cremedelacreme.io |

---

## Priority 5 — Communities and niche sources

Before building a community plugin, fetch the page and confirm it actually has job listings. If no listings exist, create a skeleton with `NEEDS_VERIFICATION=True` + `SOURCE_TIER="experimental"` that returns `[]` with a warning — do not skip entirely.

| Plugin file | SOURCE_NAME | URL | Notes |
|---|---|---|---|
| scrum_league.py | scrum_league | https://scrum-league.org/tribune/a-la-une/vivier-demplois-agile/ | FR Scrum community job section; language=fr |
| frenchproduit.py | frenchproduit | https://www.frenchproduit.com | French product community |
| agile_france.py | agile_france | https://agile-france.org | French agile community |
| la_french_tech.py | la_french_tech | https://lafrenchtech.com | French tech ecosystem |
| product_led_alliance.py | product_led_alliance | https://productledalliance.com | PLG community job section |
| women_in_product.py | women_in_product | https://womeninproduct.com | WiP job board |
| reforge_jobs.py | reforge_jobs | https://www.reforge.com | Product community — check if jobs section is public |
| talroo.py | talroo | https://www.talroo.com | Job aggregator |
| meetup_agile_paris.py | meetup_agile_paris | https://www.meetup.com/agileparismeetup/ | Only build if page has a job listings section |
| meetup_scrum_paris.py | meetup_scrum_paris | https://www.meetup.com/Scrum-et-Agilite-a-Paris-Scrum-Alliance-User-group/ | Same check |
| meetup_safe_paris.py | meetup_safe_paris | https://www.meetup.com/Paris-Scaled-Agile-Framework-SAFe-Meetup | Same check |
| meetup_cara_lyon.py | meetup_cara_lyon | https://www.meetup.com/cara-lyon/ | Same check |

---

## Priority 6 — High-risk / experimental (build last, expect failures)

Known for aggressive anti-bot. Build as `SOURCE_TIER="experimental"`. If blocked, keep the skeleton with `NEEDS_VERIFICATION=True` — do not delete.

| Plugin file | SOURCE_NAME | URL | Risk |
|---|---|---|---|
| indeed_es.py | indeed_es | https://es.indeed.com | Aggressive anti-scraping; try browser-like UA |
| indeed_fr.py | indeed_fr | https://fr.indeed.com | Same |
| glassdoor.py | glassdoor | https://www.glassdoor.com | Extreme anti-bot |
| wellfound.py | wellfound | https://wellfound.com/jobs | Anti-bot |
| lennys_jobs.py | lennys_jobs | https://www.lennysjobs.com | Next.js — check if server HTML has data first |
| jobs_ch.py | jobs_ch | https://www.jobs.ch | Large Swiss board — check rendering |
| tietalent.py | tietalent | https://tietalent.com | Check rendering |
| jobup_ch.py | jobup_ch | https://www.jobup.ch | Check rendering |
| talent_com_fr.py | talent_com_fr | https://www.talent.com/fr | Check rendering |

**Note on `wttj.py`:** already exists as `experimental / NEEDS_BROWSER`. Before leaving it unchanged, fetch `https://www.welcometothejungle.com/fr/jobs` and check if server HTML now contains job data — `feasibility.csv` reclassified it as E4 (easier than originally thought). If server HTML has data, rewrite as BeautifulSoup scraper and drop `NEEDS_BROWSER`. If not, leave unchanged.

---

## Special case — remote_es_list

`https://raw.githubusercontent.com/remote-es/remotes/master/README.md` is a GitHub markdown file listing ~400 Spanish remote-first companies with links to their careers pages. **This is not a job board.** It is a company directory.

Two approaches — confirm before building:
1. **Active-track feeder** — parse the markdown, extract company names + career URLs, upsert into `companies` + `active_targets`. No `jobs` records. Simpler, immediately useful.
2. **Meta-plugin** — parse the list and dispatch to known ATS patterns (Greenhouse, Lever, etc.) for each company. More complex, higher yield.

Create a placeholder file with `NEEDS_VERIFICATION=True` and a comment explaining the two options. Do not build until the approach is confirmed.

---

## Files to update after building

**After each plugin:**
- `src/discovery/CLAUDE.md` — add a row to the E4 table (same format as E1/E2/E3 tables already there)

**After the session ends:**
- `~/.claude/projects/c--Users-steeve-ghallab-ProjectPerso-scout/memory/project_plugin_progress.md` — update E4 section with final status per plugin
- `config/config.example.yaml` — add any new config keys introduced

**Do NOT touch:**
- `src/discovery/base.py` — `_src_name()` fix is already there; do not revert
- Any E1/E2/E3 plugin except the 3 carry-overs being rewritten
- `src/run.py`, `src/cli.py` — orchestration is stable

---

## Execution order within the session

1. Read `src/discovery/base.py` and `src/discovery/CLAUDE.md` to confirm current state
2. Fix the 3 E3 carry-overs — test each with `scout search --source <name> --test --refresh` before moving on
3. Build Priority 2 — probe each URL before writing the scraper; if JS-rendered/broken, log it and move on
4. Build Priority 3 (French boards)
5. Build Priority 4 (agencies/freelance)
6. Build Priority 5 (communities — check for job listings section before coding)
7. Build Priority 6 (high-risk experimental) — if session time allows
8. Update `src/discovery/CLAUDE.md` E4 table and memory file

---

## Standing rules (carried from all prior sessions)

- `verify=False` on all requests
- Test with `--test` before any real run
- Wrong output → stop, discuss, do not auto-fix
- Soft fail per source — exception per plugin, never abort the whole run
- Never delete a broken plugin — demote to experimental + `NEEDS_VERIFICATION=True`
- 0 records on a 200 response = log `SUSPECT`, not `OK: 0 new`
- `raw_data` is never optional, never trimmed
- Do not build E5+ sources (lity, 404works, hays_fr, malt_es/fr are E5 — skip them)
- After every task: update `src/discovery/CLAUDE.md` and memory
