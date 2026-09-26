# E20 — Make every source return jobs

## Goal

Every full run already runs all 55 sources (`run_jobs.py` excludes nothing by tier; browser
sources run when Playwright can launch Chromium). This session makes each source actually
**return jobs**: run a full run, find every source that fails, returns nothing, or never reaches
`jobs_master.json`, and fix them one by one. The user needs every source working — a failing
source is fixed, not dropped.

Not in scope: keyword coverage (E21), new JobSpy boards (E22).

## Setup steps

- Read root `CLAUDE.md`, `src/discovery/CLAUDE.md`, `docs/dead-sources.md`, `scripts/CLAUDE.md`,
  `docs/update-checklist.md`.
- Work on `main`. Never stage the user's uncommitted `data/raw_jobs/jobs_2026-09-17.json` and
  `data/raw_jobs/jobs_2026-09-23.json`.
- Playwright + Chromium work on the main laptop (checked 2026-09-24). The second laptop may need
  `pip install playwright && playwright install chromium`.

## Exact behaviour

1. **Baseline.** Ask the user before starting: one full `python scripts/run_jobs.py --profile <name>` (`--profile` is required; it calls every
   real site; Adzuna uses ~50 of its 250/day; InfoJobs spends Apify credit). Record per source:
   OK / SUSPECT / ERR, jobs, seconds. Fill the Output tracker.
2. **Triage** every source that is ERR, SUSPECT, or returns jobs that never reach
   `jobs_master.json`. Present the list to the user in plain words, ordered by how many relevant
   jobs the source is likely to bring, and agree the order.
3. **Fix, one source at a time:** show the error, propose the fix, get the user's OK, fix, re-test
   with `--source <name>`. Known starting points:
   - **LinkedIn** (`linkedin.py`): 0 jobs ever in `jobs_master.json`; handles HTTP 429 by returning
     0. Find out whether it's blocked or broken. E22 may replace it with JobSpy — coordinate.
   - **Indeed ES/FR**: the JobSpy README says for Indeed "Only one from this list can be used in a
     search: hours_old, job_type & is_remote, easy_apply", but both plugins pass `is_remote=True`
     and `hours_old=72`. Keep `hours_old`; Scout's keep filter already handles remote/Barcelona.
   - **Careerjet / InfoJobs**: both run, yet neither has any job in `jobs_master.json`. Replaying
     their cached 2026-09-17 responses keeps 1 and 5 jobs. Part of the cause is known: a
     `--source infojobs_api` run on 09-17 overwrote that day's file (fixed — `run_jobs.py` now
     merges into today's file), and its 5 jobs were restored into `jobs_2026-09-17.json`, so the
     next merge should add them. Confirm, then find where Careerjet's job is lost. Careerjet
     returns mostly UK locations — check for a locale/country parameter. Read the 2026-09-17 daily
     file but don't modify it.
   - **Wellfound**: Cloudflare-protected (E8 notes); check it still works in a full run.
   - **Missing descriptions**: 2,407 of 4,111 jobs in `jobs_master.json` have an empty
     `description` (top sources: greenhouse 465, dailyremote 425, jobgether 293, arbeitnow 247,
     findwork 200). That breaks the rule that every record has a description, and those jobs can then
     only be found by their title. Find why per source (e.g. greenhouse's `content=true`,
     detail pages not fetched) and fix; descriptions for jobs already collected can be filled on
     their next sighting.
   - **Truncated descriptions (Adzuna)**: Adzuna's API returns only the first 500 characters
     of each description, and `adzuna.py` stores that snippet as the description (251 of its
     jobs end in "…"; France Travail and Reed have 2 each). Fetch the full text from the job's
     detail page (`redirect_url`, an adzuna.es/details link — check it isn't blocked, and that
     each detail fetch costs a request, not an API call), keep the snippet as fallback.
   - **Truncated descriptions (Careerjet)**: the API returns a snippet of about 200 characters,
     stored as the description. The job link (`jobviewtrack.com/v2/…`) redirects to an
     opcionempleo.com page that answers a script with a Cloudflare / captcha page (checked
     2026-09-26), so the full text is not reachable today. Re-check; if it stays blocked, the
     snippet stays and the job's URL is the record.
   - **licorne_society**: fetches nothing (`jobs.licornesociety.com` does not resolve; the main site
     is the active-track source). Re-probe it live. ageelink and working_nomads were rebuilt on
     2026-09-25 (ageelink: 70 jobs over 12 pages, 3 fully remote; working_nomads: 58 remote jobs) —
     confirm both in the baseline.
   - **Slow sources and TIMEOUT.** In the 2026-09-25 `SGManager` full run (limit then 300 s, now
     900 s) these hit the limit: dailyremote, dynamite_jobs, findwork, fourday_week, jobup_ch, reed,
     tecnoempleo, usajobs, wellfound, and jobs_ch (ran 1 h 52 min until killed by hand).
     Already changed the same day: `BaseSource._fetch_description` reuses descriptions saved in
     `jobs_master.json` / today's file; `BaseSource.run()` loads detail pages only for jobs that pass
     the keep filter; the log prints `detail pages: N loaded, M reused`. Results: hellowork 217 s →
     1 s (list cached), tecnoempleo fixed (JobPosting JSON: 278 of 280 descriptions, 229 s → 94 s),
     dailyremote rebuilt (paywalled description → skill tags, company size and industry in `tags`
     and `raw_data["detail"]`; 408 s → 4 s), usajobs (500 jobs with descriptions, 369 s first run) and
     jobs_ch (2 kept of 437, 2 s; was 1 h 52 min). Still to re-run with `--source` and measure:
     - **jobup_ch**: 403 jobs in 231 s (2026-09-25); 59 of 403 detail pages answer `403 Forbidden`, so
       342 of 401 saved jobs have a description. Try `DETAIL_DELAY_SECONDS` (e.g. 1 s) and see
       whether the 403s drop.
     - **jobs_ch title parsing**: 1 of 3 cached records tested on 2026-09-25 came out with the title
       "Last week" (a date label, not the job title); its description text also includes page noise.
     - **reed**: 431 jobs in 842 s on 2026-09-25 (limit 900 s). It has its own `_fetch_full_description`, so
       the reuse does not cover it: make it reuse saved descriptions, or it will hit the limit.
     - **findwork**: cold run 391 s. Description selector fixed 2026-09-25 (was 80 of 378 with a
       description, mostly 300–1,000-character fragments; the new selector gives 780–12,000
       characters on 6 of 6 empty pages tested). Jobs already saved with a short fragment are reused
       as is — run `--source findwork --refresh` once to replace them. It loads its detail pages
       inside `fetch()`, so the keep-filter-first change does not cover it (reuse does).
     - **dynamite_jobs** (browser source): a cold run on 2026-09-25 (limit 900 s) was still running after
       1 h 25 min, no result and no TIMEOUT line, and was killed by hand. So the in-process time
       limit does not fire for it (browser sources run Playwright inside the timed thread). Cause
       of the slowness not found: it renders up to 20 listing pages (25 s wait each) and then loads a
       detail page per job with plain `requests`, which cannot see a JS-rendered page.
     - **wellfound** (browser source): not yet re-tested; expect the same time-limit problem.
     - **The time limit itself is not reliable**: it fired at 823 s instead of 300 s while abandoned
       sources kept running in their threads, and the shell's `timeout` cannot kill a native Windows
       Python process. Make `run_jobs.py` start each source as a subprocess with its own timeout.
   - **Stale cache from an abandoned run** (found 2026-09-25): a source that hit the time limit keeps
     running in its thread and can still write its cache file later. findwork's `cache/passive/`
     file dated 11:41 came from such a run (400 records, none with a description) and was then
     served as a valid cache, so a later run returned 378 jobs in 0 s without fetching anything.
     Make sure a real run always fetches: never let an abandoned or failed run write a cache file
     (write it only after the source finished inside its limit), and print `served from cache`
     in the log when it is used. Decide with the user how the cache should treat records whose
     detail data is missing.
   - **apec_fr**: returned 0 records in 1 s (2026-09-25), so it was served from cache and
     everything was dropped. Find whether the keep filter or the parsing drops them.
   - **Keep filter and empty locations**: ageelink kept 63 of 70 jobs although only 3 are remote;
     61 of its jobs have an empty `location`. Read `BaseSource._matches_profile` and confirm
     whether an empty location passes; tell the user, they decide whether that is wanted.
   - **Careerjet** returns `403 Unauthorized access from IP <address>`: the outgoing IP must be added
     in the Careerjet publisher dashboard (whitelist). Once the user has done it, test with
     `--source careerjet`: the plugin now sends `locale_code` (default `es_ES`), the profile's location
     and one query per keyword (it sent no locale before, hence the UK jobs); check the `site` field
     of the results for InfoJobs.
4. **Page-loop protection, then a higher ceiling.** These paginating sources stop on an empty
   page but have no guard against a site that ignores the page number and repeats page 1:
   careerjet, dailyremote, job_room_swiss, jobup_ch, landing_jobs, remote_es_list,
   themuse, tecnoempleo (checked 2026-09-24 — confirm each). Add "stop when a page brings no new
   job ids" to each, test with `--source`, then propose raising `network.max_pages_per_source`
   (default 20) — the user wants as many pages as possible.
5. **Revival — TieTalent** (retired, plugin deleted; see `docs/dead-sources.md`): it needs a login.
   Ask the user whether they have an account and want to use it; if yes, propose how to store the
   credentials in `config.yaml` (never committed) and rebuild it.
6. **Re-run** a full run at the end and compare with the baseline.
7. **Left to do** (status 2026-09-25, in this order). Everything else in this prompt is done or
   recorded in the Output tracker.
   1. **A time limit that really kills.** The in-process limit did not fire for browser sources
      (dynamite_jobs ran 1 h 25 min against a 900 s limit; fourday_week 823 s against 300 s). Make
      `run_jobs.py` start each source as its own process and kill the process and its browser when
      `network.max_seconds_per_source` is reached. Show the plan to the user first.
   2. **dynamite_jobs and wellfound** (browser sources, never finished a cold run): read the code,
      cap listing pages and waits, and do not load detail pages with plain `requests` on a
      JS-rendered site. Test each with `--source`.
   3. **Always fetch fresh.** No cache file from an abandoned or failed run; print `served from
      cache` in the log when a cache is used; propose a `--from-cache` flag for re-processing.
   4. **reed**: reuse saved descriptions (it took 842 of 900 s).
   5. **The 8 sources with 0 records**: apec_fr, france_travail, paradigma_digital, talent_com_fr
      (unexplained); careerjet (IP whitelist — the user is checking); workable, swissdevjobs_ch,
      licorne_society (expected).
   6. **Decisions for the user**: does the keep filter let an empty location through (ageelink kept
      63 of 70 jobs); TieTalent account; how the cache treats records with missing details.
   7. **Data checks**: do LinkedIn, InfoJobs and Careerjet jobs reach `jobs_master.json` after
      `consolidate_jobs.py`; recount the empty descriptions; Adzuna's 500-character snippets; the
      jobs_ch "Last week" title; `--source findwork --refresh` once to replace short descriptions.
   8. **Page-loop guards and a higher ceiling** (step 4; arbeitnow is done, hellowork hit the
      20-page ceiling with 400 jobs).
   9. **Final full run** with the default profile, `consolidate_jobs.py`, and a comparison with the
      baseline. Push: commits `e1aeff1` and `67c058f` and later ones are local only.

## Rules

- Propose the plan and wait for the user's OK before editing code (root CLAUDE.md rule 5).
- Every fix is shown and agreed before it's applied (rule 13) — but the aim is to fix, not to drop.
- Never remove a source or add an exclusion. If something truly can't work, explain why in plain
  words and let the user decide.
- Never write test data to the real `data/scout.db` (rule 16). Note: `run_jobs.py` records Adzuna
  quota rows even when plugins are stubbed — point `db.DB_PATH` at a copy for any simulation.
- Live runs hit real sites: no `--refresh` loops; one test run per fix.

## Reference data

- As of 2026-09-24, sources with jobs in `jobs_master.json`: 33 of 55 (see `src/discovery/CLAUDE.md`).
- Page ceiling: `network.max_pages_per_source` default 20; sources stop on an empty page.

## Output format

Same record schema as `normalize()` today — no new fields.

## What NOT to build

- No keyword changes (E21), no new JobSpy boards (E22).

## Test

- `pytest tests/`.
- `python scripts/run_jobs.py --source <name>` after each fix; final full run vs baseline.

## Output tracker

| Source | Baseline status | Jobs | Seconds | Problem found | Fix agreed | Jobs after |
|---|---|---|---|---|---|---|
| working_nomads | stub (paywall) | 0 | — | public JSON API works | rebuilt | 58 |
| ageelink | stub | 0 | — | 12 listing pages, detail pages, 3 fully remote | rebuilt | 63 kept of 70 |
| arbeitnow | ERR | 0 | 12 | 429 at page 15, all pages lost | pause + retry + keep partial | 227 |
| hellowork | ERR | 0 | 373 | connection reset lost everything; detail page per job | retry, filter first, reuse | 145 (1 s cached) |
| tecnoempleo | TIMEOUT | 0 | 300 | no description found on the page | JobPosting JSON + selector | 280 (229 s, then 94 s) |
| dailyremote | TIMEOUT | 0 | 300 | description paywalled, detail page per job | tags and company facts kept | 600 (408 s, then 4 s) |
| usajobs | TIMEOUT | 0 | 300 | detail page per job | limit 900 s | 500 (369 s) |
| jobs_ch | killed | 0 | 6,720 | detail pages of jobs that get dropped | filter first | 2 (2 s) |
| findwork | TIMEOUT | 0 | 300 | description selector missed most pages | selector fix | 378 (391 s) |
| fourday_week | TIMEOUT | 0 | 823 | 429 on detail pages | 1 s pause, retry, stop on 429 | 215 (401 s) |
| jobup_ch | TIMEOUT | 0 | 300 | 403 on 15% of detail pages | none yet | 403 (231 s; 342 with description) |
| reed | TIMEOUT | 0 | 300 | own detail fetch, no reuse | limit 900 s | 431 (842 s) |
| dynamite_jobs | TIMEOUT | 0 | 300 | cold run 1 h 25 min, limit did not fire | open (left to do 1, 2) | — |
| wellfound | TIMEOUT | 0 | 300 | not read | open (left to do 2) | — |
| apec_fr | SUSPECT | 0 | 1 | 0 records, cause not read | open | — |
| france_travail | SUSPECT | 0 | 16 | 0 records, cause not read | open | — |
| paradigma_digital | SUSPECT | 0 | 5 | 0 records (docs said 14) | open | — |
| talent_com_fr | SUSPECT | 0 | 28 | 0 records (docs said 20) | open | — |
| careerjet | SUSPECT | 0 | 1 | 403, IP not whitelisted | user checks the dashboard | — |
| workable, swissdevjobs_ch, licorne_society | SUSPECT | 0 | 1–114 | no openings / Swiss-office jobs dropped / dead site | none, expected | 0 |

## Standing rules

- Update: `src/discovery/CLAUDE.md` (per-source status), root `CLAUDE.md` ("Known gaps"),
  `docs/dead-sources.md` if a retired source is revived; add this session to
  `docs/session-prompts/README.md`'s index.
- Run `python scripts/check_docs.py` and `pytest tests/` before reporting done.
- Commit only after the user confirms, staging files by name. Do not push.

## Reference

```
python scripts/run_jobs.py                  # full run — every source
python scripts/run_jobs.py --source linkedin
```
