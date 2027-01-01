# Backlog

One line per item (plugin bug or feature, shared code, docs, tooling, web version), every line with the same
fields:

| Field | Content |
|---|---|
| **Plugin** | P, S, F, L lines: the plugin or shared code. D and V lines: the files changed or created |
| **Requirement** | P, S, F, L lines: the `requirements.md` section (`R<n>` or `§<n>`) or `architecture.md` it comes from, then how it must work. V lines: its `§6.<n>` of `requirements.md`. D lines: no section |
| **Today** | What it does now (bug) or what is missing (feature) |
| **Proposed fix** | The change; adapted to the site and shown to the user before any change |
| **Expected behavior** | Two parts in plain words, with no code names, both using the same real example: **Before**: what the user sees today. **After**: what the user sees once it works |
| **Finished when** | The acceptance criteria, in plain words: a numbered list of what must be true, each point checked before the ticket is `Done`. Points separated by `<br>`. An older ticket gets this field and **Not included** when its work starts |
| **Not included** | In plain words: what the reader could expect from the ticket and will not get. Points separated by `<br>` |
| **Test live** | The check on real data, with its expected result. A fetch from a site (keyword or case, the test data it needs: keywords, places, languages, settings) only when neither the Turso database nor the unit test can show the case; else a read-only check of the Turso database, when the unit test is not enough; else `—` |
| **Unit test** | The pytest test that proves it, only when needed (`—` when none) |
| **Depends on** | Lines that must be `Done` first |
| **Release** | Empty while the line is open. Its release's number (`1.6`), written when it is closed |
| **Status** | Open / To be tested (merged into `main`, its live test not yet run) / Done / Needs answer (the line holds a **Question** for the user; the answer is written in the line before the work starts) / To define (a V line not yet split into `V<n>.<m>` items) |

Fix one line: `/fix-item <ID>` (e.g. `/fix-item P042`); a V line: `/build-item <ID>`; a ticket whose Proposed fix
starts with "Check only.": `/grill <ID>`.

Each item is one file, `docs/backlog/<folder>/<ID>.md`: `# ` and its title (in plain words, what is
wrong; in an older ticket, Plugin: the start of Today, until its work starts), the table
header (the fields above, after `#` and `Issue`), then its line with every field filled. The page shows the title,
**Expected behavior**, **Finished when** and **Not included** first, the other fields under "Technical details".
An ID is in one folder only. The folder is the item's group:
- a job website's folder: the items about that website only;
- `outside-search`: jobs that have nothing to do with the search; `wrong-jobs`: a wrong place, work mode or language;
- `jobs-page`: the site, its logins, its hosting; `how-we-work`: backlog, docs, skills, tests, tools;
- `all-websites`: several websites, or the code they share.

A new item adds only its file. A new folder is also added below, in a release.

Order: the releases below, top to bottom, then their folders, then the items of a folder by ID; an item that waits
for another names it in **Depends on**. A folder is in one release; under `## Done` when all its items are closed: a
new item in it moves it to a release. No line holds an order number: the # cell is empty, or holds a feature
label (`F1`) or a subtask label (`S46.B2`); the page counts the lines and shows #1, #2…

V42 is `Done` when V42.1–V42.7 are `Done`; S46, S47, S48 and S55 when their plugin subtasks are `Done`.

Subtask labels of S4 and S46 (R7 dates since last run):
- **A** exact date: send it. **B** any number of days: send the days. **C** fixed choices: the smallest that reaches the date.
- **D** no filter, list sortable newest first: stop paging at the first older job. **E** whole list / one page / one call per company: only mark complete.

## Release 1.5.2: Work mode checked by the AI

- `how-we-work`

## Release 1.5.3: Jobs checked against the search

- `outside-search`

## Release 1.5.4: Places checked for more towns, jobs and profiles

- `wrong-jobs`

## Release 1.6: Remote boards A

- `jobicy`
- `remotive`
- `remoteok`
- `nodesk`

## Release 1.7: Remote boards B

- `working_nomads`
- `himalayas`
- `jobspresso`
- `lennys_jobs`

## Release 1.8: Remote boards C

- `fourday_week`
- `jobgether`
- `remotefr`
- `collective_work`

## Release 1.9: International boards A

- `findwork`
- `themuse`
- `landing_jobs`
- `ageelink`

## Release 1.10: International boards B

- `arbeitnow`
- `glassdoor`
- `personio`
- `teamtailor`
- `smartrecruiters`
- `ashby`
- `greenhouse`
- `lever`
- `recruitee`
- `kairosds`
- `paradigma_digital`

## Release 1.11: Country boards A

- `reed`
- `usajobs`
- `france_travail`

## Release 1.12: Country boards B

- `hellowork`
- `indeed_fr`
- `pagepersonnel_fr`

## Release 1.13: Country boards C

- `talent_com_fr`
- `jobs_ch`
- `jobup_ch`

## Release 1.14: Country boards D

- `swissdevjobs_ch`
- `job_room_swiss`
- `germantechjobs_de`

## Release 2.0: Careerjet on GitHub Actions

- `careerjet`

## Release Last: Blocked, to define, docs and tooling

- `all-websites`
- `jobs-page`

## Done

- `adzuna`
- `apec_fr`
- `dailyremote`
- `dynamite_jobs`
- `indeed_es`
- `infojobs_api`
- `jobfluent`
- `linkedin`
- `manfred`
- `remote_es_list`
- `tecnoempleo`
- `wellfound`
- `weworkremotely`
- `workable`
