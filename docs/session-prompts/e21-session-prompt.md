# E21 — Search every keyword on every source that can search

## Goal

Sources that accept a search term must search **all** profile keywords, not only the first 1–5.
Sources that glue all keywords into one long search phrase must search one keyword at a time.
Adzuna and InfoJobs, which have hard limits, rotate through the keyword list day by day so every
keyword is covered within their limits. After this session, keyword order in `config.yaml` no
longer decides what gets searched (except the rotation start point).

Not in scope: making failing sources work, incl. the Indeed parameter fix and the Careerjet/InfoJobs
investigation (E20); new sources (E22); relevance scoring (E19); incremental fetching (E24);
pacing Adzuna under 25/minute (user declined for now).

## Setup steps

- Read root `CLAUDE.md`, `src/discovery/CLAUDE.md`, `config/CLAUDE.md` (API limits table),
  `docs/update-checklist.md`.
- Work on `main`. Never stage the user's uncommitted `data/raw_jobs/jobs_2026-09-17.json` and
  `data/raw_jobs/jobs_2026-09-23.json`.

## Exact behaviour

1. **Shared helper** in `src/discovery/base.py`: `keywords_for_run(profile, per_run=None)` returns
   all keywords, or — when `per_run` is set — a rotating slice chosen deterministically from the
   date (e.g. `date.today().toordinal()`), so both laptops pick the same slice on the same day and
   no state file is needed.
2. **Per-source changes** — see the Reference table. Within one source, dedupe raw records by their
   id **before** `normalize()` so a job returned by two keywords loads its detail page once.
3. **Measure.** For each changed source: requests per run and run time before/after.

## Rules

- Propose the plan and wait for the user's OK before editing code (root CLAUDE.md rule 5).
- Adzuna must stay within 250/day, 1,000/week, 2,500/month (developer.adzuna.com/docs/terms_of_service):
  keep 5 keywords × 5 countries × 2 pages = 50 calls/run via rotation.
- InfoJobs costs Apify credit ($5/month free, blocked when used up, no rollover). Keep 3 keywords
  per run via rotation. Ask the user to check the real cost per run in the Apify console before
  changing that number — the code's "~$0.01/call" is an unverified estimate.
- Live test runs call real sites: ask before running Adzuna or InfoJobs; never loop `--refresh`.
- Respect `network.scraper_delay_seconds` between requests to the same domain.
- A source that breaks is recorded and discussed, not silently fixed (rule 13).

## Reference data

Verified 2026-09-24 from the code:

| Plugin | Line | Keywords used today | Target |
|---|---|---|---|
| adzuna.py | 46 | first 5 | rotate 5 per run |
| france_travail.py | 53 | first 5 | all |
| job_room_swiss.py | 52 | first 5 | all |
| findwork.py | 56 | first 3 | all |
| reed.py | 53 | first 3 | all |
| usajobs.py | 42 | first 3 | all |
| careerjet.py | 44 | first 3 glued into one query | one query per keyword, all |
| infojobs_api.py | 43–44 | first 3 two-word keywords | rotate 3 per run |
| indeed_es.py / indeed_fr.py | 26–27 | first 1 | all, with a small `results_wanted` |
| jobs_ch.py | 141 | all glued into one query | one query per keyword |
| jobup_ch.py | 79 | all glued into one query | one query per keyword |
| talent_com_fr.py | 52 | all glued into one query | one query per keyword |
| apec_fr.py | 31, 50 | its own list `_APEC_KEYWORDS[:2]` | ask the user: switch to profile keywords? (Playwright, ~25 s per call) |
| himalayas.py | 26–28 | all | no change |
| remote_es_list.py | 105 | all (client-side filter) | no change |

## Output format

Same record schema as `normalize()` today — no new fields.

## What NOT to build

- No relevance filtering or scoring (E19).
- No fixes to failing sources (E20).
- No Adzuna pacing (declined).

## Test

- `pytest tests/` plus a unit test for `keywords_for_run` (full list, rotation wraps, same slice
  for the same date).
- `python scripts/run_jobs.py --source <name>` for each changed source; fill the Output tracker.

## Output tracker

| Source | Keywords before → after | Requests before → after | Jobs before → after | Seconds | Status |
|---|---|---|---|---|---|

## Standing rules

- Update: `src/discovery/CLAUDE.md` (per-source notes), root `CLAUDE.md` ("Known gaps", profile
  "Keyword order matters" note), `config/CLAUDE.md` (keywords row), `docs/api-registrations.md` if
  limits/params change; add this session to `docs/session-prompts/README.md`'s index.
- Run `python scripts/check_docs.py` and `pytest tests/` before reporting done.
- Commit only after the user confirms, staging files by name. Do not push.

## Reference

```
python scripts/run_jobs.py --source reed
python scripts/quota_status.py          # Adzuna usage after a real run
```
