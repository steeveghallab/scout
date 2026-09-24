# E22 — LinkedIn, Google Jobs, Glassdoor and every other JobSpy board

## Goal

Get jobs from every board `python-jobspy` supports (already a dependency, pinned 1.1.82, already
used by `indeed_es.py`/`indeed_fr.py`). Today `linkedin.py` (own guest scraper, tier
`experimental`) has contributed 0 jobs to `jobs_master.json`; there is no Google Jobs source;
`glassdoor.py` is a requests+BeautifulSoup scraper (tier `experimental`).

Not in scope: keyword coverage of other sources (E21), relevance scoring (E19), fixing other
failing sources (E20).

## Setup steps

- Read root `CLAUDE.md`, `src/discovery/CLAUDE.md`, `docs/session-prompts/e16-session-prompt.md`
  (earlier JobSpy work — notes say JobSpy returned HTTP 400 for Glassdoor then).
- Read the JobSpy README for the pinned version: https://pypi.org/project/python-jobspy/
- Work on `main`. Never stage the user's uncommitted `data/raw_jobs/` files.
- If E21 is done, reuse its `keywords_for_run()` rotation helper; if not, implement it as E21
  describes (all keywords or a date-based rotating slice).

## Exact behaviour

1. **Probe** with a script `scripts/archive/probe_e22.py` (committed, as earlier probes): for
   `linkedin`, `google`, `glassdoor`, 1–2 profile keywords, `results_wanted=10`, `hours_old=48`,
   location "Barcelona" and a remote search. Record: count, description present, errors, seconds.
2. **Present results** to the user in plain words, including that LinkedIn and Glassdoor restrict
   scraping in their terms of service. Every source built here runs in every full run.
3. **Build** every site the probe shows returning jobs; for a site that fails, show why and
   propose a fix before giving up on it:
   - LinkedIn: replace `linkedin.py` internals with JobSpy; **keep `SOURCE_NAME = "linkedin"`**
     (cache filenames and `--source` depend on it). Use `linkedin_fetch_description=True`.
   - Google Jobs: new plugin `google_jobs.py`. JobSpy filters Google **only** via
     `google_search_term`; follow the README's example format for that string.
   - Glassdoor: replace `glassdoor.py` internals only if the probe works; otherwise leave it.
4. **Every other JobSpy site too** — ZipRecruiter (US), Bayt (Gulf), Naukri (India), BDJobs
   (Bangladesh) — searched for **remote** jobs, because the user can work remotely from Barcelona.
   Probe them like the others. Many "remote" postings on these boards are remote *within that
   country only*; report to the user how many probe results say so explicitly (e.g. "US only",
   "must reside in"), so they can judge whether the source is worth its run time. Don't drop a
   source on your own for this reason.
5. Keep runs small — rotate keywords (e.g. 5 per run) and cap `results_wanted`.

## Rules

- Propose the plan and wait for the user's OK before editing code (root CLAUDE.md rule 5).
- JobSpy README, quoted: LinkedIn — "Only one from this list can be used in a search: hours_old,
  easy_apply"; "All of the job board sites are aggressive with blocking"; LinkedIn "usually rate
  limits around the 10th page with one ip". Design within these.
- A 429/block is a soft failure: warn and return what you have (root CLAUDE.md rule 12).
- `SOURCE_TIER` is a reliability label only; new JobSpy plugins get `experimental` until they
  return jobs on two separate runs, then `best_effort`. Either way they run in every full run.

## Reference data

- Profile: 17 keywords (see `config/config.yaml`), locations Barcelona + Remote, languages en/fr/es.
- `normalize()` must produce the standard schema including `description`, `apply_url` and
  contact fields (`null` when absent) — see `src/discovery/base.py` docstring.

## Output format

Same record schema as `normalize()` today — no new fields.

## What NOT to build

- No proxies, no login/cookies, no Playwright for these sites.

## Test

- Probe script output shared with the user.
- `python scripts/run_jobs.py --source linkedin` (and `google_jobs`, `glassdoor` if built), twice
  on different runs, to check it's not a one-off.
- `pytest tests/`. If a plugin is added, update the "55 passive source plugins on disk" count in
  root `CLAUDE.md` — `scripts/check_docs.py` fails the commit otherwise.

## Output tracker

| Site | Probe jobs | Description? | Country-only remote jobs | Errors | Built? |
|---|---|---|---|---|---|

## Standing rules

- Update: `src/discovery/CLAUDE.md`, root `CLAUDE.md` ("Data sources" count, "Known gaps"),
  `README.md`; add this session to `docs/session-prompts/README.md`'s index.
- Run `python scripts/check_docs.py` and `pytest tests/` before reporting done.
- Commit only after the user confirms, staging files by name. Do not push.

## Reference

```
python scripts/archive/probe_e22.py
python scripts/run_jobs.py --source linkedin
```
