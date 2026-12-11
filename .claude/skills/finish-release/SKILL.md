---
name: finish-release
description: Close one release of the backlog (docs/backlog/index.md) when all its lines are Done, by its number (e.g. 1.0): check it as a whole, tag it, prove it on the prod database.
disable-model-invocation: true
---

Close release $ARGUMENTS: the `## Release $ARGUMENTS: <goal>` section of `docs/backlog/index.md`.
Every message to the user is written for someone who doesn't know the code: everyday words, short
bullets, one idea each, no IDs, file names or code words.

## Read only this

1. The release's section of `docs/backlog/index.md`, and `docs/backlog/<ID>.md` of each of its lines.
2. Sections 1 to 5 of `docs/requirements.md`.
3. `.claude/rules/testing.md`.
4. The profiles `SG_test` and `launch_test` in `config/profiles.yaml`.

## Steps

1. **Gate.** Every line of the release is `Done`. Else stop and name, in plain words, each line that
   is not and what it is waiting on.
2. **Clean start.** On `main`, up to date with `origin/main`, nothing uncommitted outside
   `data/raw_jobs/` and other files git does not track; no branch or `.claude/worktrees/` folder left
   for a line of the release. Else stop and show what is left.
3. **Plan.** Show, in plain words: the release goal (the section title), the live run of step 5, the
   prod run of step 9, and which sources of each call a paid service (Apify, Adzuna). Wait for the
   user's yes.
4. **All unit tests.** `pytest tests/` once; `npm test` once when a line of the release changed a
   file of `site/`. A failure stops here: show it, it gets its own backlog line (`CLAUDE.md` rule 10),
   the release stays open.
5. **Live run of the release.** On `SG_test`, as `testing.md` 5 to 7 say, for the run only: `sources`
   lists every source enabled in `config/sources.yaml`, `test_rotation` removed,
   `limits.sources_at_once` set to their number; `SCOUT_TURSO_DATABASE=test`, `--refresh`.
   `testing.md` 9 (three-minute check-in) applies. `SG_test` and `settings.yaml` are put back after.
6. **Check the results.**
   - Each source has more than 0 jobs, or a check as `testing.md` 10 says.
   - 2 or 3 jobs per source compared with the site (`testing.md` 9).
   - Raw vs saved (`testing.md` 11).
   - Every failure shown in the run status, none silent (R10).
   - The release goal is met by the jobs saved.
   - The Turso prod database got no test write (`testing.md` 7).
7. **Go/no-go report.** What passed and what failed, each with its evidence (`testing.md` 15). Each
   failure gets its own backlog line; with any failure the release stays open and the skill stops.
   Wait for the user's go.
8. **Tag and close.** On go:
   - Move the release's lines into `## Done`, remove its section, run
     `python scripts/make_backlog_html.py`.
   - Propose the commit message (starting with the ID of the release's first line, facts only, no `Co-Authored-By` or `Generated with`
     line). On the user's OK: commit the files by name, `git push` (its hook runs `pytest tests/`).
   - `git tag -a v$ARGUMENTS -m "<release goal>: <IDs of its lines>"`, `git push origin v$ARGUMENTS`.
     A pushed tag is never moved.
9. **Prod run.** `python scripts/daily.py --profile launch_test` with `SCOUT_TURSO_DATABASE=prod`.
   Then the checks of step 6 (except the prod one), plus: each step of the run ended OK, and the
   number of `launch_test` jobs in prod equals the jobs of today's `data/raw_jobs/launch_test/` file.
   A failure: shown, its own backlog line; the tag stays; the user chooses what follows.
10. **Remove the prod run.** Rows of `launch_test` exist only from this run: its job keys depend on
    the profile name (`scope_hash`, `scripts/run_jobs.py`). Through `turso_db.connect(target="prod")`:
    - Show the count of `launch_test` rows in `jobs`, `source_runs`, `run_results`,
      `keyword_searches`, `spend_log`, and of `pipeline_history` rows whose `job_id` is a
      `launch_test` job.
    - On the user's OK, delete them (`pipeline_history` first), then show every count is 0.
    - Delete the folders `data/raw_jobs/launch_test/` and the files of `cache/passive/` named `*_launch_test_*`.
    - `api_quota_usage` stays: its calls happened.
11. **Report** in plain words, facts only: the release is tagged, what was proven on the test and the
    prod database, the backlog lines added. End with: next: `/clear`.
