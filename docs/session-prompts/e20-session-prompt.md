# E20 — Make every source return jobs

## Goal

Every full run runs all 54 sources. This session makes each source actually **return jobs**: find
every source that fails, returns nothing, or never reaches `jobs_master.json`, and fix it. A
failing source is fixed, not dropped.

Not in scope: keyword coverage (E21), new JobSpy boards (E22).

## Setup steps

- Read root `CLAUDE.md`, `src/discovery/CLAUDE.md`, `docs/dead-sources.md`, `scripts/CLAUDE.md`,
  `docs/update-checklist.md`.
- Work on `main`. Never stage the user's files under `data/raw_jobs/<profile>/`.
- The second laptop may need `pip install playwright && playwright install chromium`.

## Rules

- Propose each fix and wait for the user's OK before editing code (root rules 5 and 13).
- Never remove a source or add an exclusion. If something truly can't work, explain why in plain
  words and let the user decide.
- Smallest test first: one keyword, 1–2 pages, direct plugin call. Then `--source <name>`.
- Never write test data to the real `data/scout.db` — `SCOUT_DB_PATH` on a copy (rule 16).
- No full run without the user's yes (calls every real site, ~50 Adzuna calls, possible Apify credit).

## Status

### Done

| Source | Problem found | Fix | Result |
|---|---|---|---|
| working_nomads | stub (paywall) | rebuilt on the public JSON API | 58 |
| ageelink | stub | rebuilt: listing + detail page per job | 63 kept of 70 |
| arbeitnow | 429 at page 15, all pages lost | pause + retry + keep partial pages | 227 |
| hellowork | connection reset lost everything | retry, keep-filter first, description reuse | 145 |
| tecnoempleo | no description found | `JobPosting` JSON + selector | 280 (~90 s warm) |
| dailyremote | description paywalled, slow | skill tags + company facts kept and reused | 600 (~4 s warm) |
| usajobs | slow (detail page per job) | limit 900 s, description reuse | 500 |
| jobs_ch | detail pages of dropped jobs (1 h 52 min) | keep-filter first | 2 kept (~2 s) |
| findwork | description selector missed most pages | new selector | 378 |
| fourday_week | 429 on detail pages | 1 s pause, retry, stop on 429 | 215 |
| apec_fr | `page.goto` waited for `networkidle`, never reached | `domcontentloaded` + Didomi consent selector | 0–4 (French on-site roles dropped by the keep filter) |
| france_travail | none — 0 was the single keyword "Manager" that day | none needed | 11 with SG keywords |
| paradigma_digital | location/remote hardcoded; listing page shows only part of the jobs | sitemap + listing, `JobPosting` JSON-LD, `<title>` for titles | 18 listed, 0 kept (one Madrid office, no remote flag) |
| talent_com_fr | site has no remote filter; `l=` ignores non-French cities | none possible | 0 kept for a Barcelona/Remote profile |
| workable | only 3 hard-coded companies, all with 0 openings | cross-company search API | 40 (1 keyword, 2 pages) |
| careerjet | no locale (UK jobs), stopped at page 10, 403 IP | `locale_code`, `offset` paging, IP whitelisted by the user | 299 of 299 hits in a live test ("administrativa", Barcelona); none in SG's master yet |
| infojobs_api | — | official API route + Apify route with last-run window | 5 jobs in `SG/jobs_2026-09-17.json`, not merged into the master (see Missing 1) |
| swissdevjobs_ch | `?page=N` repeats page 1: only 15 jobs read, none remote | read `/jobs/all/remote`, skip the newsletter advert | 7 kept (small test) |
| dynamite_jobs | never finished a cold run: the cookie-banner loop in `browser.py` cost ~55 s per page; the listing also shows finished jobs whose pages are gone | one 5 s banner wait for all selectors (all browser sources); read the site's Algolia index directly, open jobs only (`status == "published"`), internal test entries skipped | 1,044 kept, all with description and date (~20 s) |
| wellfound | never finished a cold run (cookie-banner loop, ~60 s per page); remote flag lost when "Remote •" was stripped from the location (26 of 39 jobs dropped); job pages 403 → no description | read jobs from the page's `__NEXT_DATA__` data | 85 kept of 85 (2 pages, 14 s), all with description |
| reed | `remote=true` is ignored by Reed: every job (mostly hybrid/on-site UK) was marked remote; own job-page loader ignored the keep/drop pass and saved descriptions; promoted jobs duplicated; a failed page kept the snippet forever; day/hour rates stored as yearly salary; hidden ("negotiable") amounts stored | `workingOption=remote` + per-job `workingOption`; loader under `BaseSource._fetch_description`; dedup by job id; snippet-only jobs retried; salary period and hidden amounts from Reed's codes | 24 truly remote (3 SG keywords, 2 pages, 24 s); salary and remote match the live pages 24/24 |
| jobup_ch | every search looped on a redirect (crash); `onlyremote` ignored but every job marked remote; all 17 keywords sent as one phrase | site's search service, one search per keyword, cookie session; job page `JobPosting` data; full remote vs hybrid from the ad's words, hybrid kept (user decision) | 10 kept of 57 (1 remote, 9 hybrid), each checked on its live page |
| jobs_ch | 8 of 21 titles were date labels ("Last month"); all keywords sent as one phrase; remote only from the word "remote" in title or city | jobup_ch's class with the jobs.ch addresses (same platform) | 6 kept of 20 ("Manager", 1 page, all hybrid), each checked on its live page; no date-label titles |
| indeed_es / indeed_fr | JobSpy drops `is_remote` when `hours_old` is set: FR searched all of France (0 of 15 remote live); Indeed's remote flag also covers hybrid ads | FR: remote-only search, no date limit; ES: `hours_old=72` only; work mode from the ad's words, hybrid kept (`work_mode.py`, shared with jobup_ch/jobs_ch; negated phrases ignored) | FR 12 kept of 12 live (8 remote, 4 hybrid); ES 53 of the saved 278 (4 remote, 14 hybrid, 35 Barcelona); phrases checked on the live pages |
| findwork (cache) | a failed search page still cached the half list for the day; a failed job page cached the job without description | list cached only when every search page answered; job pages loaded in `normalize()` (kept jobs only, missing descriptions loaded again) | 19 kept of 20, all with description (1 keyword, 1 page); both failures checked with a simulated error |
| cache log | a result reused from today's cache looked like a fresh one in the log | `BaseSource._load_cache` prints `[<source>] served from cache: N records saved at HH:MM today…` once per source | checked on findwork's cache |
| licorne_society | `jobs.licornesociety.com` does not resolve | plugin deleted (user decision); `active/licorne_society.py` unchanged | — |
| linkedin | "0 jobs ever in the master" | none needed — the plugin works | 60 fetched, 60 kept (caches of 14 and 25 Sept); none in the master (see Missing 1) |

Also done: `BaseSource` reuses saved descriptions and loads detail pages only for kept jobs; time
limit 900 s; a job with an empty location is **kept** and "+ Remote (CH)" jobs are kept
(user decisions); TieTalent closed (no
candidate job board); Careerjet full descriptions are not reachable (API snippet kept). Page loops
checked live: every paginating source stops at the site's last page (dailyremote sends a page past
the end back to its last page, 287 for product jobs, so only the 20-page ceiling stops it there).

### Missing (in this order)

1. **SG's master is not up to date** — `consolidate_jobs.py --profile SG` has not merged the daily
   files of 17, 18, 23 and 27 Sept (5 infojobs_api, 19 glassdoor, 280 remote_es_list,
   32 fourday_week, 11 france_travail jobs are not in the master; `SG/archived/` does not exist).
   The 25 Sept daily file (60 LinkedIn jobs) is not in the repo. Running consolidate is the
   user's call (it moves the daily files into `archived/`).
2. **Descriptions** — 2,407 of 4,111 SG master jobs have none (greenhouse 465, dailyremote 425,
    jobgether 293, arbeitnow 247, findwork 200, usajobs 125). Find why per source (e.g. greenhouse
    `content=true`) and fix. Adzuna stores its API snippet (`description` field): fetch the full text
    from `redirect_url` (check it is not blocked and costs a request, not an API call).
3. **Final full run** (user's yes) with the default profile, `consolidate_jobs.py`, then check that
    LinkedIn, InfoJobs and Careerjet jobs reach `jobs_master.json`; `--source findwork --refresh`
    once to replace short descriptions. Compare with the baseline below. Commit, then push when
    the user says so.

## Reference data

- Baseline full run (profile `SGManager`, keyword "Manager"): 35 sources OK, 8 returned 0 records,
  9 hit the then 300 s limit, jobs_ch killed after 1 h 52 min.
- Page ceiling: `network.max_pages_per_source` default 20.

## Output format

Same record schema as `normalize()` — no new fields.

## What NOT to build

- No keyword changes (E21), no new JobSpy boards (E22).

## Test

- `pytest tests/`.
- Small test per fix, then `python scripts/run_jobs.py --profile <name> --source <name>`.

## Standing rules

- Update `src/discovery/CLAUDE.md` (per-source rows), root `CLAUDE.md` ("Known gaps"),
  `docs/dead-sources.md` when a source is revived, and this file's Status. Current facts only.
- Run `python scripts/check_docs.py` and `pytest tests/` before reporting done.
- Commit only after the user confirms, staging files by name. Do not push without the user.

## Reference

```
python scripts/run_jobs.py --profile SG                    # full run (user's yes first)
python scripts/run_jobs.py --profile SG --source linkedin  # one source
```
