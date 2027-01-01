---
name: finish-release
description: Close one release of the backlog (docs/backlog/index.md) when all its lines are Done, by its number (e.g. 1.0): check it as a whole, tag it, put it on branch release, prove it on the prod database.
disable-model-invocation: true
---

Close release $ARGUMENTS: the `## Release $ARGUMENTS: <goal>` section of `docs/backlog/index.md`.
Every message to the user is written for someone who doesn't know the code: everyday words, short
bullets, one idea each, no IDs, file names or code words.

Branch `release` holds what prod runs (the live site and every run into the prod database); its
newest tag is `git describe --tags --abbrev=0 origin/release` (e.g. `v1.0.6`). The release is:
- **A fix release** when $ARGUMENTS has three numbers and its first two are those of that tag
  (`1.0.7` after `v1.0.6`): made on `release`, from each of its lines' commits on `main`.
- **A main release** otherwise (`1.1`): tagged on `main`; `release` then becomes that tag.
- **Already tagged** when `v$ARGUMENTS` exists (a line of the release made it): no commit is copied,
  no tag is made, `release` is not changed. `v$ARGUMENTS` not on `origin/release`
  (`git merge-base --is-ancestor v$ARGUMENTS origin/release`): stop and show it.

## Read only this

1. The release's section of `docs/backlog/index.md`, and its lines: each item whose **Release** cell is
   $ARGUMENTS (`grep -lE "\| $ARGUMENTS \| [^|]+ \|$" docs/backlog/*/*.md`), and each item not closed of the
   section's folders.
2. Sections 1 to 5 of `docs/requirements.md`.
3. `.claude/rules/testing.md`.
4. The profiles `SG_test` and `prod_release` in `config/profiles.yaml`.

## Steps

1. **Gate.** Every line of the release is `Done`. Else stop and name, in plain words, each line that
   is not and what it is waiting on.
2. **Clean start.** On `main`, up to date with `origin/main`, nothing uncommitted outside
   `data/raw_jobs/` and other files git does not track; no branch or `.claude/worktrees/` folder left
   for a line of the release, no `.claude/worktrees/release` folder; local `release` equal to
   `origin/release`. Else stop and show what is left.
3. **Plan.** Show, in plain words: the release goal (the section title), its kind (fix, main or
   already tagged) and what it changes in prod, the commits of step 4 (fix release), the live run of
   step 6, the prod run of step 10, the prod site checks of step 10, and which sources of each call a
   paid service (Apify, Adzuna).
   Wait for the user's yes.
4. **Fix release: the code of `release`.** `git worktree add .claude/worktrees/release release`,
   `config/secrets.yaml` copied into it. Steps 4 to 7 and the tag of step 9 happen in it, with its
   `cd` in brackets; every run of Scout in it sets `SCOUT_PLACES_DB` to the main folder's
   `cache/places/places.sqlite` (absolute path).
   - The commits: for each line of the release, in its order, the commits of `main` whose message
     starts with its ID or names it (`git log main --reverse --grep "\b<ID>\b"`), each once, oldest
     first. A commit whose subject is already on `release` (`git log release --format=%s`) is skipped.
   - Each one: `git cherry-pick -n <sha>`, then `git restore --source=HEAD --staged --worktree -- docs .claude`
     (the backlog, docs and skills live on `main` only), then `git commit -C <sha>`. A commit left
     with no change is skipped (`git reset --hard HEAD`).
   - A conflict outside `docs/` and `.claude/`: stop, show it, `git reset --hard origin/release` in
     the worktree; the release stays open, the user chooses what follows.
   - Nothing is pushed before step 9.
5. **All unit tests.** First this laptop's packages as the repository lists them:
   `pip install -r requirements.txt -r requirements-dev.txt`, and `npm ci --prefix site` when a line
   of the release changed a file of `site/`. Then `SCOUT_RELEASE_TESTS=1 python -m pytest tests/ -q -n 12 --dist loadgroup`
   once; `npm test` once when a line of the release changed a file of `site/`. A failure stops here: show it, it gets its own backlog line (`CLAUDE.md` rule 10),
   the release stays open. A fix release: in `.claude/worktrees/release`.
6. **Live run of the release.** On `SG_test`, as `testing.md` 5 to 7 say, for the run only: `sources`
   lists every source enabled in `config/sources.yaml`, `test_rotation` removed,
   `keywords` is only "Project Manager", `max_jobs_per_source: 1`,
   `limits.sources_at_once` set to their number; `SCOUT_TURSO_DATABASE=test`, `--refresh`.
   In the test database, `source_runs.last_complete_date` of each listed `SG_test` source is set 7
   days back (a source last complete today asks only for today's jobs), and
   `keyword_searches.last_searched` of each `SG_test` keyword too (Adzuna asks each keyword from it).
   `testing.md` 9 (three-minute check-in) applies. `SG_test` and `settings.yaml` are put back after.
   A fix release: in `.claude/worktrees/release`.
7. **Check the results.**
   - Each source has more than 0 jobs, or a check as `testing.md` 10 says. A source with 0 jobs or a
     search not fetched is run again alone with the other such sources, same settings, never the
     sources that already have jobs; a source whose site has no "Project Manager" job in 7 days gets
     a keyword its site has jobs for.
   - 2 or 3 jobs per source compared with the site (`testing.md` 9).
   - Raw vs saved (`testing.md` 11).
   - Every failure shown in the run status, none silent (R10).
   - The release goal is met by the jobs saved.
   - The Turso prod database got no test write (`testing.md` 7).
8. **Go/no-go report.** What passed and what failed, each with its evidence (`testing.md` 15). Each
   failure gets its own backlog line; with any failure the release stays open and the skill stops.
   Wait for the user's go.
9. **Tag and close.** On go:
   - On `main`, in `docs/backlog/index.md`: remove the release's section, its folders moved to `## Done`
     (in alphabetical order); run
     `python scripts/make_backlog_html.py`.
   - Propose the commit message (starting with the ID of the release's first line, facts only, no `Co-Authored-By` or `Generated with`
     line). On the user's OK: commit the files by name, `git push` (its hook runs the tests its changed files can affect).
   - The tag: `git tag -a v$ARGUMENTS -m "<release goal>: <IDs of its lines>"`, then
     `git push origin v$ARGUMENTS`; a pushed tag is never moved. Pushing `release` updates the live
     site and the runs into prod.
     - Fix release: in `.claude/worktrees/release`, `git push origin release`, then the tag there. In
       the main folder: `git worktree remove .claude/worktrees/release`, `git worktree prune`.
     - Main release: the tag on `main`. Then
       `git push --force-with-lease=release:<sha of origin/release> origin v$ARGUMENTS^{commit}:refs/heads/release`
       (its hook refuses it when a commit of `release` has an ID that starts no subject of the tag's history:
       stop and show them), `git branch -f release v$ARGUMENTS^{commit}`.
     - Already tagged: no tag, `release` unchanged.
10. **Prod run.** On GitHub Actions, as a real daily run, on the production profile `prod_release`
   (keyword "Project Manager"), never another profile:
   `gh workflow run daily.yml --ref release -f profile=prod_release -f database=prod`, followed with `gh run watch`.
   Then the checks of step 7 (except the prod one) on the `prod_release` jobs in prod, plus: each step
   of the run ended OK, and the number of `prod_release` jobs in prod equals "Jobs in today file" of
   the run's log (`gh run view --log`).
   **Prod site.** Each line of the release whose commits change a file of `site/`
   (`git log main --grep "\b<ID>\b" --name-only`) has its Expected behavior checked on the prod site:
   - The user confirms in Vercel that the production deployment of `release`'s newest commit is Ready.
   - For each such line, the user is told what the prod site should show and where; the user opens
     it and says what it shows.
   - Each answer is written down, its line named; one that does not match the After of Expected behavior is a failure.
   A failure: shown, its own backlog line; the tag and `release` stay; the user chooses what follows.
11. **Prod run stays.** The `prod_release` rows stay in prod, as after any real daily run: the user
    sees them in prod. Then offer to delete them. On the user's yes, through
    `turso_db.connect(target="prod")`:
    - Show the count of `prod_release` rows in `jobs`, `source_runs`, `run_results`,
      `keyword_searches`, `spend_log`, and of `pipeline_history` rows whose `job_id` is a
      `prod_release` job.
    - Delete them (`pipeline_history` first), then show every count is 0.
    - `api_quota_usage` stays: its calls happened.
12. **Report** in plain words, facts only: the release is tagged and on `release`, what was proven on the test and the
    prod database, what the prod site showed for each line that changes `site/`, the backlog lines added. End with: next: `/clear`.
