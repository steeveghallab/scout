---
paths:
  - "src/**"
  - "scripts/**"
  - "tests/**"
---

# How to test

Every change starts from its backlog line (`docs/backlog/<ID>.md`): Requirement, Expected behavior,
Test live, Unit test. A change with no line gets one first.

After any code change, `pytest tests/` (no network) has no failure other than one that names its
open backlog item.

Every test, unit or live, is as short as its case allows: the smallest limits that show the case
(seconds, pages, keywords, data) and no waiting before or between runs. A test that cannot run now
is reported as it is; it is waited for only when the user asks.

1. **Unit test first.** Every change to a `.py` file of `src/` or `scripts/` comes with the line's pytest test,
   in the same commit; it fails before the change and passes after.
2. **One source at a time.** Change one plugin, test it live, then the next.
3. **Smallest live test.** Profile `SG_test` for every live test, 3 keywords that return results,
   1–2 pages, cache in a temporary folder. A test that needs other data (keywords, places, languages,
   settings) sets it in `SG_test` as its line says. Never a full-profile run as a first test.
4. **Database: a copy only.** Set `SCOUT_DB_PATH` to a copy of `data/scout.db`; before reporting,
   check the real database got no test write.
5. **Before and after.** Run the same live test before and after the change.
6. **Compare with the site.** Open 2–3 saved jobs and compare title, location, remote, salary and
   date with what the live page shows.
7. **0 results is not proof of no data.** Check the raw payload; run the same request on a case
   that should return data.
8. **Raw vs saved.** Data in `raw_data` missing from the saved job is a bug.
9. **Report evidence.** The command run, before → after numbers, the jobs compared (title + URL),
   and which parts were tested live and which only by unit test.

Suspect our own code first; "impossible" needs the official docs and a live test as proof.
A dead source (`docs/dead-sources.md`) is probed live again before any work on it.
