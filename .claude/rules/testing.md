---
paths:
  - "src/**"
  - "scripts/**"
  - "tests/**"
  - "site/**"
---

# How to test

## Every change

1. **Backlog line first.** Every change starts from its backlog line (`docs/backlog/<folder>/<ID>.md`):
   Requirement, Expected behavior, Test live, Unit test. A change with no line gets one first.
2. **Unit test first.** Every change to a `.py` file of `src/` or `scripts/` comes with the line's pytest test,
   in the same commit; it fails before the change and passes after. This order is natural, not proven
   twice: the test is written and run once against the code as it is (it fails), the fix is written, the
   test is run once more (it passes). The fix is never reverted afterward just to re-show the test failing
   — that repeats work for no new information.
   Every change to a `.ts` or `.tsx` file of `site/` comes the same way with the line's Vitest test,
   next to the file (`<file>.test.ts` or `<file>.test.tsx`, `site/vitest.config.ts`):
   - Login and people: Better Auth's `testUtils` plugin, in a test-only auth instance, on a local
     SQLite file the test creates and deletes.
   - Screen parts: React Testing Library in `jsdom` (project `screen`), as the Next.js docs set it up.
   - An `async` Server Component has no unit test (Vitest does not run it).
3. **All unit tests pass.** While code is being changed, only the tests of the changed files run. When
   all code changes are done, before the commit, `npm test` (in the root: `site/`'s tests) runs once
   when the change touches `site/`, or a file outside it that the site's code or tests read:
   `src/storage/db.py`, `config/profiles.yaml`. The pytest tests its changed files can affect run once, in the
   hook of the branch's push (`scripts/pre_push_check.py`, its docstring): for a changed plugin, those that name
   it and those of the rules every plugin follows, not those that reach it only through the daily run. The whole
   suite runs by hand only in finish-release step 5. A changed ticket of `docs/backlog/` runs no test: the same
   hook checks it alone (`scripts/check_tickets.py`). Neither uses the network or an online database, and neither
   has a failure other than one that names its open backlog item.
4. **Short tests.** Every test, unit or live, is as short as its case allows: the smallest limits that
   show the case (seconds, pages, keywords, data) and no waiting before or between runs. A test that
   cannot run now is reported as it is; it is waited for only when the user asks.

## Live tests

5. **Test profile.**
   - Every live test runs on the test profile of the profile the change is for, with keywords that
     return results: `SG_test` for SG, `colombiana_test` for colombiana (Spanish, administrative / HR
     jobs in Barcelona). A change for every profile runs on the test profile whose search shows the case.
   - Every live test runs with `--refresh`, so the site is always asked again. Exception: a test of
     the cache itself runs without it.
   - A test that needs other keywords, places, languages or settings changes them in the test profile.
   - A test fetches at most 5 jobs per source (`max_jobs_per_source: 5` in the test profile). When 5 jobs
     are not enough to prove the fix, the test removes that line and fetches as many jobs as needed.
   - 0 jobs is a failure (checked as rule 10 says, its item stays open).
6. **Several sources: one run.** A change to several sources is tested live in one run of all of them at
   once: for the test only, the test profile lists them in `sources` (enabled or not) without `test_rotation`, and
   `limits.sources_at_once` is their number. Other live checks of the same change run at the same time.
7. **Database: test only.** Set `SCOUT_TURSO_DATABASE=test`; before reporting, check the Turso
   prod database got no test write.
8. **Once, after.** Run the live test once, with the fix in place, and check its result against
   the After of Expected behavior. The unit test already proves the bug and the fix (rule 2); the live test is not
   run again against the unfixed code to re-show the same thing — no toggling the fix off and back on.
   **Quick tests.** A live test is built to end within 3 minutes: a small ready-made sample with known right and
   wrong cases, in place of a whole search, when the sample shows the case. Its expected time is told to the user
   before it starts, and it stops itself at its limit. It runs now: proof is never left to a later day or a later
   daily run. One that cannot be that short is proposed with its time first, and waits for the user's yes.
9. **Three-minute check-in.** A live command (a test, or any setup it needs: a places-data build,
   a download) still running after 3 minutes, with no visible progress, is reported to the user —
   what it is doing, why it may be slow, no guessed ETA — before any further wait. The user decides
   whether to keep waiting, kill it, or use a different way. A command is never left to run in the
   background unwatched past that point.

## Checking results

9. **Compare with the site.** Open 2–3 saved jobs and compare title, location, remote, salary and
   date with what the live page shows.
10. **0 results is not proof of no data.** Check the raw payload; run the same request on a case
    that should return data.
11. **Raw vs saved.** Data in `raw_data` missing from the saved job is a bug.

## Debugging

12. **Our code first.** Suspect our own code first; "impossible" needs the official docs and a live
    test as proof. A library: compare the installed version with the latest
    (`pip index versions <pkg>`) and read its issues and changelog before blaming it.
13. **Site first.** Before a plugin fix, read the site's own pages, navigation, sitemap or API docs.
    Test only the URLs and parameters the site offers. Mark each claim checked (how) or not verified.
14. **Dead sources.** A dead source (`docs/dead-sources.md`) is probed live again before any work on it.

## Reporting

15. **Report evidence.** The command run, its result against the After of Expected behavior, the jobs compared
    (title + URL), and which parts were tested live and which only by unit test.
