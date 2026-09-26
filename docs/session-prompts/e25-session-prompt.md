# E25 — A second profile: another job, Spanish sources only

## Goal

Add a second search profile for a **different kind of job** than the default `SG` profile. The one
constraint: it searches **Spanish sources only** (job boards and employers in Spain). Remote jobs
stay welcome, like in `SG`: the profile keeps a job that is remote **or** in Barcelona, so the keep
filter does not change. The profile runs next to `SG` without changing `SG`'s results, with its own
keywords and its own jobs, kept apart in the daily files, the master file and the database.

The user has not given the job details yet. **Ask first** (see "Setup steps") — do not invent
keywords, salary or languages.

Not in scope: fixing failing sources (E20), new sources (E22), the "still posted" flag (E23), and a
language filter. The user decided (2026-09-25) that the scope is the Spanish sources; no filter on the
posting's language. Note for the record: the profile field `languages` is not read by any code
today, and `posting_language` is a title-only guess that falls back to `en`, so it must not be used to
drop jobs.

The job (user, 2026-09-25): an administrative job ("administrativa" or similar), not IT. Draft
keywords to confirm with the user: administrativa, auxiliar administrativo, administrativo,
asistente administrativo, secretaria, recepcionista.

## Status (2026-09-26)

Built and tested: the profile `sources` list (`run_jobs.py select_plugins`), a source cache, run record and
job key per profile (`scope_hash`; `consolidate_jobs.py` key = source + external_id + profile), and the
profile `colombiana` in the user's local `config.yaml` with its own Apify token and a DRAFT Spanish source
list (infojobs_api, careerjet, indeed_es, tecnoempleo, jobfluent, manfred, kairosds, paradigma_digital,
remote_es_list). Proven on jobfluent: both profiles keep their 25 jobs in today's file, and a temp database
holds two rows, one per profile. Still open: run each Spanish source with the profile's real keywords and
fix the source list (step 4 below), confirm her keywords, decide the active-track option, and run
`viewer`/`daily.py` for two profiles.

## Setup steps

- Read root `CLAUDE.md`, `config/CLAUDE.md` (profile fields), `src/discovery/CLAUDE.md`,
  `scripts/CLAUDE.md`, `docs/source-research/spain.md` and `docs/source-research/bcn-500-companies.md`.
- Work on `main`. Never stage `config/config.yaml` or the user's uncommitted `data/raw_jobs/` files.
- **Ask the user, one message, before any code:**
  1. What job? Title(s) and the keywords to search, in the order that matters (most sources only
     use the first 3–5).
  2. (Languages: not asked — no language filter, see Goal.)
  3. Salary floor and currency, employee or freelance.
  4. Which sources count as "Spanish"? Propose the list from step 3 and let the user confirm or
     change it. (Remote jobs and hybrid roles in Barcelona both stay in.)
  5. The name for the profile (e.g. `BCN`).

## Exact behaviour

1. **Profile in `config.yaml`** (never committed) and `config/config.example.yaml`: keywords,
   languages, `locations: [Barcelona]`, salary fields. Document any new field in `config/CLAUDE.md`.
2. **Spanish sources only.** Add a profile field that lists the sources the profile runs (e.g.
   `sources: [jobfluent, tecnoempleo, ...]`; when absent, every source runs, so `SG` is
   unchanged) and make `run_jobs.py` honour it. The keep filter stays as it is: remote **or**
   a location that matches the profile's `locations` (Barcelona; add Spain-wide entries if the
   user wants them). Get the user's OK on the field and on the source list before editing code.
3. **Keep the two profiles apart.** Read the code and fix each of these — they mix profiles today:
   - The source cache path is `cache/passive/<source>_<date>.json`, with no profile in it
     (`BaseSource._cache_path`), so a run with this profile on the same day as `SG` reads `SG`'s
     cached results (and the other way round).
   - `run_jobs.py` merges into one `data/raw_jobs/jobs_<date>.json`, and a source's earlier jobs are
     replaced when it returns jobs (`merge_with_today`): this profile would overwrite `SG`'s jobs
     from the same source.
   - `consolidate_jobs.py` dedupes on `source + external_id`: a job found by both profiles is
     stored once, under the earlier profile. Decide with the user how a job that matches both
     should be tagged.
   - `source_runs` and `spend_log` are already per profile; the last-run day of `infojobs_api` is
  read and written under the profile's name.
- `data/scout.db` has a `profile` column, and `query_jobs.py --profile` filters on it; check that
     `build_jobs_db.py` and the viewer keep it correctly.
   - `scripts/daily.py --profile X` runs one profile; decide how to run both in one day.
4. **Pick the Spanish sources.** Candidates to verify from the code and one `--source` run each
   (do not trust this list): jobfluent (a Barcelona board),
   tecnoempleo, infojobs_api (official API, needs the user's `infojobs.client_id`/`client_secret`; the Apify route is per profile: `apify_api_key`, `use_apify`),
   indeed_es, adzuna (`es`), linkedin, glassdoor, manfred, kairosds,
   paradigma_digital, remote_es_list, and the company ATS sources (greenhouse, lever, ashby,
   personio, recruitee, smartrecruiters, teamtailor, workable) whose tokens are Barcelona
   employers. Report, per source: is it Spanish (site or employers in Spain), does it take a keyword or
   location, and how many jobs did it return. A source that is not Spanish is left out of this
   profile's `sources` list, not deleted — say so to the user.
5. **Active track** (optional, ask): `docs/source-research/bcn-500-companies.md` lists Barcelona
   employers; the active track could watch them. Only propose it.
6. **Test** with a one-keyword copy of the profile first (like `SGManager`), then the real one.

## Rules

- Propose the plan and wait for the user's OK before editing code (root CLAUDE.md rule 5).
- `SG` must give the same results as before. Prove it: run one source with `SG` before and after and
  compare the job counts.
- Never test against the real `data/scout.db` (rule 16): copy it and set `SCOUT_DB_PATH`.
- Live runs hit real sites: one `--source` at a time, no `--refresh` loops. A source that runs longer
  than a few minutes is stopped and discussed, not waited for.
- No job is dropped because of its title. The only filters are the keep filter (remote or Barcelona)
  and the profile's source list.

## Reference data

- Keep filter (unchanged): `src/discovery/base.py` `_matches_profile`; config loading: `src/config.py`
  `get_profile`; cache path: `BaseSource._cache_path`; daily file merge: `scripts/run_jobs.py`
  `merge_with_today` / `write_today`.
- Spain source research: `docs/source-research/spain.md`. Existing Spain-focused plugins:
  jobfluent, tecnoempleo, manfred, kairosds, paradigma_digital, infojobs_api, indeed_es.

## Output format

Same record schema as `normalize()` today; the existing `profile` field carries the profile name.

## What NOT to build

- No new sources, no scoring or ranking of jobs, no changes to `SG`'s keywords or results.
- No automatic applications or outreach.

## Test

- `pytest tests/`, with new tests for the profile `sources` list (only those sources run; absent
  = all sources, `SG` unchanged) and for the per-profile cache path.
- `python scripts/run_jobs.py --profile <name> --source <name>` for each chosen source; check that
  `SG`'s jobs in the same day's file are untouched.

## Output tracker

| Source | Spanish? | Takes keyword / location | Jobs | Seconds | In the profile's list | Notes |
|---|---|---|---|---|---|---|

## Standing rules

- Update: root `CLAUDE.md` ("Profile system", "Known gaps"), `config/CLAUDE.md` (new fields),
  `src/discovery/CLAUDE.md`, `scripts/CLAUDE.md`, `config/config.example.yaml`, and add this session
  to `docs/session-prompts/README.md`'s index. Update memory files.
- Run `python scripts/check_docs.py` and `pytest tests/` before reporting done.
- Commit only after the user confirms, staging files by name; run `scripts/db_dump.py` first.

## Reference

```
python scripts/run_jobs.py --profile <name> --source jobfluent
python scripts/query_jobs.py --profile <name>
```
