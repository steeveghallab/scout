# Scout audit — requirements

What Scout must do, what the audit checks, how it is run and what it hands back. The audit covers
the whole passive track: the profiles, the code that passes the profile to the plugins, every
plugin, the run, the keep filter, the merge into the database. Output: one report document that
proves every part and every plugin was checked (section 7).

---

## 1. How Scout must work

1. **The profile defines the search** (section 2). Nothing about a person's search is written in
   the code.
2. **Every plugin builds its search from the profile it is run with:** one search per keyword, for
   each location and work mode of the profile, every page, every contract type. The country,
   board, city filter and remote filter are worked out from the profile.
3. **A site with no search** (company job board, full feed) is fetched completely.
4. **Every run starts from the last one:** each source fetches what was published since its last
   complete run for that profile. First run of a source for a profile: one month back.
5. **The keep filter** keeps a job when its place and work mode match the profile, it is open to
   someone living in the profile's country, and its language is one of the profile's languages.
   Nothing else drops a job — not its title, salary, contract type, seniority or time zone.
6. **Every plugin stays under its site's rate limit.** The limits are in one list, in one place.
7. **Plugins are independent and built the same way**, so they can run in parallel.
8. **Every run reports**, per source, what was searched and whether everything was fetched. Nothing
   is cut silently.
9. **Daily file → master file → database → HTML viewer.** The user filters the rest there.

---

## 2. The profile

| Setting | What it says |
|---|---|
| **Keywords** | The jobs to search for |
| **Locations** | The cities where the person can work, and the places around them. The first city is where the person lives |
| **Work mode** | Remote, hybrid, on-site — which ones are accepted. Remote = every site in the world |
| **Languages** | The posting languages the person reads |

- **Country of residence** is worked out from the locations (Barcelona → Spain). The run prints it
  ("Profile SG: lives in Barcelona, Spain"). An ambiguous or unknown city is asked once, never
  guessed. Only a profile with no city (remote only) states its country.
- **Regions** containing that country (Spain → EU, Europe, EMEA, Schengen) come from one general
  table in the code, the same for every profile.
- **Never a filter:** salary (fetched, the user checks it), contract type (permanent, fixed-term,
  freelance, internship), job title, seniority, time zone.
- **First-run depth:** one month back by default; the person is asked when the profile is created
  whether to go further.

---

## 3. What is dropped, and only this

| Case | Result |
|---|---|
| Place and work mode match the profile | Kept |
| Remote, open to the profile's country or a region containing it ("EU only", "EMEA") | Kept |
| Remote, restricted to countries or regions without the profile's country ("US only", "must live in Germany") | Dropped |
| Remote, restriction unknown | Kept |
| Posting language in the profile's languages | Kept |
| Posting language not in the profile's languages (German for SG) | Dropped |
| Language cannot be detected | Kept |
| Time-zone requirement ("US hours") | Ignored — kept |

---

## 4. Special sources

| Source | Limit | Handling |
|---|---|---|
| Adzuna | 250 calls/day, 1,000/week, 2,500/month | Counter in the database (`api_quota_usage`, `quota_status.py`) |
| InfoJobs through Apify | Free account: $5 credit/month, blocked once used | Spend logged (`spend_log`) |

Both are recorded by the audit as they are; their rules are set later.

---

## 5. What the audit checks

### Part A — The profiles

- A1. Every profile in `config/config.yaml` has keywords, locations, work mode and languages.
  Report each setting that is missing, or held somewhere else (a global config key, a plugin).
- A2. `config/config.example.yaml` and `config/CLAUDE.md` describe the same settings.
- A3. Country of residence and regions: is there code that works them out? Where, and how?

### Part B — From the profile to the plugins

- B1. `src/config.py` and `scripts/run_jobs.py`: what each plugin receives from the profile.
- B2. `src/discovery/base.py`: which shared helpers exist for keywords, locations and work mode,
  dates since the last run, rate limits, the keep filter — and which are missing.
- B3. Global config keys that hold search values instead of the profile (`adzuna.countries`,
  `careerjet.locale_code` and any other).

### Part C — Every plugin (requirements R1–R13 below)

### Part D — The run (`scripts/run_jobs.py`, `scripts/daily.py`)

- D1. Parallelism: sources run at once, one process each; two sources on the same site never
  together; one browser source at a time; time limit per source.
- D2. Rate limits: where the list of site limits is, and whether the runner and the plugins use it.
- D3. Dates: `source_runs` / `since_date` — which plugins use them; the first-run rule.
- D4. Status per source: `OK` / `SUSPECT` / `ERR` / `TIMEOUT`, page limit reached, partial fetch.
- D5. Cache: per profile, 24 h, never a partial or empty result cached as complete.

### Part E — The keep filter

- E1. `BaseSource._matches_profile`, `discovery/work_mode.py`, every plugin override: checked
  against section 3.
- E2. Language: is a job dropped for its language? Checked against section 3.
- E3. Remote restricted to other countries: is it detected? Checked against section 3.

### Part F — Merge, database, viewer

- F1. `scripts/consolidate_jobs.py`: dedup, latest date wins — nothing dropped silently.
- F2. `scripts/build_jobs_db.py`, `scripts/generate_viewer.py`: every job of the profile reaches
  the database and the viewer.

### Part G — Docs

- G1. Root `CLAUDE.md`, `src/discovery/CLAUDE.md`, `config/CLAUDE.md`, plugin docstrings: each
  statement about search, filters, limits and status matches the code.

---

## 6. Requirements for every plugin (Part C)

Checked **per profile**: a plugin that passes for one profile can fail for another.

### R1 — Keywords: all of them, from the profile

- Every search term comes from the profile's keywords. No search term, category, tag, role slug
  or profession list written in the plugin.
- One search per keyword, every keyword. No `[:N]` slice; no keywords glued into one query unless
  the site's own syntax ORs them and that is checked live.
- Exception: Adzuna and InfoJobs/Apify (section 4) — recorded as they are.
- A site with no keyword search passes only if the plugin fetches everything the site lists.

Fail examples: `"keywords": "product manager"`, `_SEARCH_URL = ".../product-manager..."`,
`_CATEGORIES = [...]`, `keywords[:3]`, `keywords[0]`.

### R2 — Locations and work mode: all of them, from the profile

- Every city and nearby place of the profile is searched on each site that filters by place.
- Remote jobs are searched when the profile accepts remote; hybrid and on-site jobs in the
  profile's places when it accepts them.
- Fail: only the first city searched; remote-only on a site that also lists jobs in the profile's
  places (when the profile accepts hybrid or on-site); a city-only filter that misses remote jobs
  listed under another city; a city, country, province, locale or remote filter written in the
  code.
- A remote-only board passes for a profile that accepts remote; `N/A` for one that doesn't.

### R3 — Languages

- No language or locale written in the plugin that limits what the site returns.
- Jobs are dropped for language only as section 3 says.

### R4 — Every contract type

- No contract-type filter in the request, no job dropped for its contract type.

### R5 — Every page

- Fetches until the site says there is nothing more, up to `network.max_pages_per_source`.
- Reaching the page limit (raw count = pages × page size) is reported by the run.
- A plugin reading one page only ("load more" is JavaScript) is `UNKNOWN` until the page's own
  network requests are checked live for a JSON endpoint or page parameter.
- Page 2 returns different jobs from page 1.

### R6 — No cap on results

- `limit`, `count`, `results_wanted`, `maxItems`, `per_page` are the site's maximum per request, with
  pagination on top — never a total cap. Exception: Apify (section 4).

### R7 — Dates from the last run

- Where the site offers a "published since" filter, the plugin uses the last complete run's date
  (`since_date`), first run one month back. No fixed window (`hours_old=72`).

### R8 — The site does what the plugin asks

- Raw records match the request: category, remote filter, keyword. Two different requests do not
  return the same records. A parameter the site ignores is a failure (checked live with and
  without it).

### R9 — Keep or drop decided from the job itself

- Work mode comes from the job's own data or words. `remote: True` for every record only on a
  remote-only board.
- Country restrictions on remote jobs are read from the job (section 3).
- An override of `_matches_profile` does not drop a job the profile accepts.

### R10 — No silent failure

- An error, a 429, a block or an empty answer prints a clear line and ends `ERR` / `SUSPECT` —
  never `OK` with fewer jobs. A partial fetch is reported and not cached as complete.
  `except Exception: return []` without a printed reason fails.

### R11 — Rate limit

- The plugin waits between requests to the same site as that site's limit requires, from the
  shared list — not its own number, not none.

### R12 — Independent, safe to run in parallel

- No shared state with other plugins, no writes outside its own cache, a known site (domain) so the
  runner never runs two plugins on the same site together, finishes within the time limit.

### R13 — Built like the others

- Uses the shared helpers of `base.py` for keywords, locations and work mode, dates, rate limit,
  detail pages, keep filter — no own copy of the same logic. Where no shared helper exists yet,
  record it (Part B2).

---

## 7. How the audit is run

### Rules

- **Read-only.** No change to any file during the audit. Fixes come after, one source at a time
  (root `CLAUDE.md` rule one).
- **Every file read completely**, not a search excerpt.
- **Evidence for every verdict:** `file:line`; counts from `cache/passive/<source>_<profile>_<date>.json`
  and `cache/passive/run_status_<date>_<profile>.json`; exact URL and parameters for a live check.
- **How each verdict was reached:** `code`, `cache` or `live`. A verdict about what a site does,
  from code alone, is `UNKNOWN` until checked live.
- **Suspect the code first** (root `CLAUDE.md` rule 0). A docstring or a doc line is not evidence.
- **Live checks:** one request at a time, `network.scraper_delay_seconds` between requests to the
  same site, legitimate routes only. No call to Adzuna, InfoJobs or Apify.

### Who does what

- **Agent 1 — plugins, first half (27):** adzuna, ageelink, apec_fr, arbeitnow, ashby, careerjet,
  collective_work, dailyremote, dynamite_jobs, findwork, fourday_week, france_travail,
  germantechjobs_de, glassdoor, greenhouse, hellowork, himalayas, indeed_es, indeed_fr,
  infojobs_api, job_room_swiss, jobfluent, jobgether, jobicy, jobs_ch, jobspresso, jobup_ch.
- **Agent 2 — plugins, second half (27):** kairosds, landing_jobs, lennys_jobs, lever, linkedin,
  manfred, nodesk, pagepersonnel_fr, paradigma_digital, personio, recruitee, reed, remote_es_list,
  remotefr, remoteok, remotive, smartrecruiters, swissdevjobs_ch, talent_com_fr, teamtailor,
  tecnoempleo, themuse, usajobs, wellfound, weworkremotely, workable, working_nomads.
- **Agent 3 — reviewer:** checks the work of agents 1 and 2 (below). Starts when both are done.
- **Main session:** Parts A, B, D, E, F, G; merges the results into the report.
- Before starting, count the files in `src/discovery/sources/passive/`. A plugin in neither list
  is added to the report and checked.

### Review by agent 3

Agent 3 checks, for every plugin of agents 1 and 2:

- **Coverage:** every plugin of the list has a row, for every profile; the plugin was read
  completely.
- **Evidence:** every verdict has its evidence and its method (`code` / `cache` / `live`); each
  `file:line` quoted exists and says what the row claims (agent 3 opens it).
- **Nothing missed:** agent 3 searches every plugin itself for search terms, categories, slugs,
  locations, locales, remote-only filters, `[:N]` slices, page and result caps, fixed date
  windows, contract filters and `except …: return []` — every hit must be in a row.
- **Same issue, same verdict** across plugins.
- **Clear for the user:** every `FAIL` says in plain words which jobs are missed or wrongly kept.
  Every `UNKNOWN` names the live check that settles it.

Anything wrong, missing or unclear goes back to the agent that did it, with the exact list. That
agent checks again and answers; agent 3 reviews again. At most 3 rounds; what is still disputed
after that goes into the report under "Disputed", with both positions.

---

## 8. After the audit — sources with a limit

No change is made. The report ends with a proposal, with numbers, for each limited source:

- **Adzuna** (250 calls/day, 1,000/week, 2,500/month): keywords rotate day by day (the next
  keywords each day, until the whole list is covered, then again), and a daily call budget set as
  a small share of the daily quota (the user suggested about 1%). For each share proposed: calls
  per day, keywords per day, days to cover every keyword of each profile, and the week and month
  totals against the limits. The counter already exists (`api_quota_usage`, `quota_status.py`).
- **InfoJobs through Apify** (free account, $5 credit/month): the same, against the monthly credit
  and the measured cost per job in `spend_log`.

### The report: `docs/source-audit-report.md`

1. **Coverage** — proof that everything was checked:
   - every profile, with its four settings as found;
   - every plugin (all of them, by name), with: read completely yes/no, profiles checked,
     live checks done;
   - every part A–G, with the files read.
2. **Parts A, B, D, E, F, G** — one finding per line: requirement, `PASS` / `FAIL` / `UNKNOWN`,
   evidence.
3. **Plugins** — one table per profile, one row per plugin, sorted by severity:

   | Plugin | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 | R9 | R10 | R11 | R12 | R13 | Severity | Evidence |
   |---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|

   Each cell `PASS`, `FAIL`, `UNKNOWN` or `N/A`, then `(code)`, `(cache)` or `(live)`.
   **Severity:** **High** — jobs the profile accepts are never fetched; **Medium** — part of them
   is missed; **Low** — wrong jobs kept, not built like the others, docs out of date.
4. **Every `UNKNOWN`**, with the live check that would settle it.
5. **Review** — agent 3's rounds: what was sent back, what changed, what is still disputed.
6. **Sources with a limit** — the proposal of section 8.
