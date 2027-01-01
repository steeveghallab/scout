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
| **Test live** | The check on real data, with its expected result. A fetch from a site (keyword or case, the test data it needs: keywords, places, languages, settings) only when neither the Turso database nor the unit test can show the case; else a read-only check of the Turso database, when the unit test is not enough; else `—` |
| **Unit test** | The pytest test that proves it, only when needed (`—` when none) |
| **Depends on** | Lines that must be `Done` first |
| **Status** | Open / To be tested (merged into `main`, its live test not yet run) / Done / Needs answer (the line holds a **Question** for the user; the answer is written in the line before the work starts) / To define (a V line not yet split into `V<n>.<m>` items) |

Fix one line: `/fix-item <ID>` (e.g. `/fix-item P042`); a V line: `/build-item <ID>`; a ticket whose Proposed fix
starts with "Check only.": `/grill <ID>`. A new item: its file
`docs/backlog/<ID>.md` (the table header, then its line with every field filled) and its index line (#, ID,
title = Plugin: the start of Today, Status, Depends on) in its release, at the place its order gives it.

Order: the releases top to bottom, then the position of the line in its release. A plugin's release holds
every open line of that plugin. No line holds an order number: the # cell is empty, or holds a feature
label (`F1`) or a subtask label (`S46.B2`); the page counts the lines and shows #1, #2…

Subtask labels of S4 and S46 (R7 dates since last run):
- **A** exact date: send it. **B** any number of days: send the days. **C** fixed choices: the smallest that reaches the date.
- **D** no filter, list sortable newest first: stop paging at the first older job. **E** whole list / one page / one call per company: only mark complete.

## Release 1.5.2: Work mode checked by the AI

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | S84 | shared (`work_mode.py`): A work mode that is unknown, or that the ad contradicts, is never checked by anything else | Done | S83 |
|  | P666 | dailyremote: Pay per hour or per month is saved as a yearly salary | Done |  |
|  | P667 | dailyremote: Pay with no currency sign is saved in the job's location | Done |  |
|  | V56 | Jobs page: The Salary column is empty for a pay per hour, day, week or month | Done |  |
|  | P668 | workable: The site refuses 14 of colombiana's 24 searches in each daily run | Done |  |
|  | D143 | D143.1–D143.7: Scout is hard to understand, and work on it loses time and tokens | Open | D143.1, D143.2, D143.3, D143.4, D143.5, D143.6, D143.7 |
|  | D143.1 | `.claude/skills/grill/SKILL.md`: No skill helps the user decide before the tickets are written | Done |  |
|  | D144 | `scripts/make_backlog_html.py`, `tests/test_docs_consistency.py`, `docs/backlog/index.md`: The Copy button gives `/fix-item` for a ticket that only checks something | Done |  |
|  | D143.2 | `CLAUDE.md`, `.claude/`: Tokens: each session and each ticket load more text than needed | Done | D143.1 |
|  | D145 | `.claude/settings.json`: Connected tools and skills Scout does not use load in every session | Needs answer |  |
|  | D146 | `.claude/skills/fix-item/SKILL.md`, `.claude/skills/build-item/SKILL.md`: A ticket about one job website reads the settings of all 53 | Done |  |
|  | D143.3 | `scripts/pre_push_check.py`, `.claude/rules/testing.md`, `.claude/skills/fix-item/SKILL.md`: Tests and checks: some run without a clear use | Open | D143.1 |
|  | D143.4 | `CLAUDE.md`, `README.md`, `docs/`: Explanations: the project does not explain itself | Open | D143.1 |
|  | D143.5 | `docs/backlog/`: Backlog: too many open tickets, and they are hard to read | Done | D143.1 |
|  | D147 | `docs/backlog/`, `scripts/stage_backlog.py`, `scripts/make_backlog_html.py`, `CLAUDE.md`, `.claude/skills/`, `tests/`: Two tickets closed or added at the same time can conflict in the shared list | Open |  |
|  | D148 | `docs/backlog/`: The tickets that remove wrong jobs from the page are not together at the top | Done |  |
|  | D149 | `scripts/make_backlog_html.py`, `tests/test_docs_consistency.py`: The page shows one card per ticket, about 10 for each switched-off website | Open | D147 |
|  | D150 | `docs/backlog/index.md`, `scripts/make_backlog_html.py`, `.claude/skills/`, `tests/test_docs_consistency.py`: A ticket shows code names before its meaning, and does not say what it leaves out | Open | D149 |
|  | D143.6 | `docs/`, `.claude/skills/build-item/SKILL.md`: Big features: they are cut into tickets with no general page | Open | D143.1 |
|  | D143.7 | `src/`, `scripts/`, `tests/`: Code: big files, and no check on which part may use which | Open | D143.1 |

## Release 1.5.3: Jobs checked against the search

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | S85 | S85.1–S85.3, shared: A job that has nothing to do with the profile's search is in the list like any other | Open | S84, S85.3 |
| S85.1 | S85.1 | shared (`place_check.py`): Nothing tells which jobs may be outside the search | Done | S84 |
| S85.2 | S85.2 | shared (`place_ai.py`), `scripts/check_places.py`: Nothing says whether a doubtful job matches the search | Done | S85.1 |
| S85.3 | S85.3 | `site/lib/jobs.ts`: The jobs page shows a job outside the search like any other | Open | S85.2 |

## Release 1.5.4: Places checked for more towns, jobs and profiles

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | S86 | shared (`places.py`): 1,055 of Spain's 8,132 municipalities are missing from the place data | Open | S83 |
|  | S87 | shared (`place_check.py`, `place_ai.py`): A remote job whose conditions are unclear is never checked by anything else | Open | S83, S83.10 |
|  | S88 | shared (`place_check.py`), `config/profiles.yaml`: The doubtful places are checked for `colombiana` only | Open | S83, S83.10 |
|  | S59 | shared (`work_mode.py`): An ad that says the job is at a client's site five days a week is saved as remote | Open |  |
|  | S81 | shared (`places.py`): An on-site job abroad is kept when its country is written in a form Scout does not know | Open |  |
|  | S82 | shared (`places.py`): A hybrid job offered in two far cities is kept when they are joined by "or", "and" or "/" | Open |  |

## Release 1.6: Remote boards A

### jobicy

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P128 | jobicy (4 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | P665 | jobicy: Its searches use the older address of the site's API | Open |  |
| S48.25 | P400 | jobicy: Its searches have no time limit | Open | S18 |
| S46.E9 | P292 | jobicy: Never marks its fetch complete | Open | S5 |
| S55.23 | P578 | jobicy: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
| S47.21 | P361 | jobicy: Not checked whether the location of a remote job means where the person must live | Open | S3 |

### remotive

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S47.24 | P364 | remotive: Not checked whether the location of a remote job means where the person must live | Done | S47 |
|  | P215 | remotive (5 fixes): Caps the results of the profile's searches | Done |  |
|  | P217 | remotive (5 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | P213 | remotive: Reads the same list twice, for two categories written in the code | Open |  |
| S48.43 | P418 | remotive: Its searches have no time limit | Open | S18, P213 |
| S55.42 | P597 | remotive: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54, P213 |

### remoteok

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P212 | remoteok (3 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | F8.6 | remoteok: no countries, market, languages or limits | Open | F7.1 |
|  | P210 | remoteok: Does not use the profile's keywords | Open | F8.6 |
| S48.42 | P417 | remoteok: Its searches have no time limit | Open | S18, P210 |
| S55.41 | P596 | remoteok: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
| S46.E10 | P305 | remoteok: Never marks its fetch complete | Open | S5 |
| S47.15 | P355 | remoteok: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |

### nodesk

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P176 | nodesk (4 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | F8.7 | nodesk: no countries, market, languages or limits | Open | F7.1 |
|  | P174 | nodesk: Does not use the profile's keywords, and reads the first jobs only | Open | F8.7 |
| S48.34 | P409 | nodesk: Its searches have no time limit | Open | S18, P174 |
| S55.33 | P588 | nodesk: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
| S46.E14 | P298 | nodesk: Never marks its fetch complete | Open | S5 |
| S47.13 | P353 | nodesk: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
|  | P324 | nodesk (4 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |

## Release 1.7: Remote boards B

### working_nomads

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P277 | working_nomads (3 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | F8.9 | working_nomads: no countries, market, languages or limits | Open | F7.1 |
| S55.53 | P608 | working_nomads: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
| S47.19 | P359 | working_nomads: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
|  | P442 | working_nomads: The salary is read rounded from the search result | Open |  |

### himalayas

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P090 | himalayas (6 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | P086 | himalayas: Does not use the profile's keywords, and reads the first page only | Open |  |
| S48.18 | P393 | himalayas: Its searches have no time limit | Open | S18, P086 |
| S55.16 | P571 | himalayas: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
| S46.D5 | P288 | himalayas: Does not use the profile's last-run date | Open | S5 |
| S47.9 | P349 | himalayas: Not checked whether the location of a remote job means where the person must live | Open | S3 |
|  | P323 | himalayas (6 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |

### jobspresso

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P136 | jobspresso (4 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | P134 | jobspresso: Does not use the profile's keywords, and reads the first page only | Open |  |
| S48.27 | P402 | jobspresso: Its searches have no time limit | Open | S18, P134 |
| S55.25 | P580 | jobspresso: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
| S46.E16 | P293 | jobspresso: Never marks its fetch complete | Open | S5 |
| S47.20 | P360 | jobspresso: Not checked whether the location of a remote job means where the person must live | Open | S3 |
|  | P138 | jobspresso (4 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |

### lennys_jobs

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P156 | lennys_jobs (4 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | F8.8 | lennys_jobs: no countries, market, languages or limits | Open | F7.1 |
|  | P154 | lennys_jobs: Does not use the profile's keywords, and reads the first page only | Open | F8.8 |
| S48.31 | P406 | lennys_jobs: Its searches have no time limit | Open | S18, P154 |
| S55.29 | P584 | lennys_jobs: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
| S46.D11 | P295 | lennys_jobs: Does not use the profile's last-run date | Open | S5 |
| S47.28 | P368 | lennys_jobs: Not checked whether the location of a remote job means where the person must live | Open | S3 |
|  | P158 | lennys_jobs (4 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
|  | V42.2 | Work modes: Lenny's Jobs's remote sign alone is shown as Remote, not checked on the site | Open | V37.4 |

## Release 1.8: Remote boards C

### fourday_week

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P518 | fourday_week: The site's job is not kept in the raw data | Open |  |
|  | P048 | fourday_week (5 fixes): Does not use the profile's keywords | Open |  |
|  | P049 | fourday_week (5 fixes): Does not read every page of the profile's searches | Open |  |
|  | P051 | fourday_week (5 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P050 | fourday_week (5 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P052 | fourday_week: Does not respect the site's rate limit | Open | S8 |
| S46.D3 | P285 | fourday_week: Does not use the profile's last-run date | Open | S5 |
| S47.8 | P348 | fourday_week: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.12 | P387 | fourday_week: Its searches have no time limit | Open | S18, P052 |
|  | P322 | fourday_week (5 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.10 | P565 | fourday_week: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### jobgether

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P318 | jobgether (1 fixes): Does not read every page of the profile's searches | Open |  |
| S47.7 | P347 | jobgether: Not checked whether the location of a remote job means where the person must live | Open | S3 |
| S46.E17 | P291 | jobgether: Never marks its fetch complete | Open | S5 |
|  | P123 | jobgether (2 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P124 | jobgether: Does not respect the site's rate limit | Open | S8 |
| S48.24 | P399 | jobgether: Its searches have no time limit | Open | S18, P124 |
| S55.22 | P577 | jobgether: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### remotefr

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | F8.10 | remotefr: no countries, market, languages or limits | Open | F7.1 |
|  | D107.5 | `tests/test_raw_data_complete.py`, `src/discovery/sources/passive/remotefr.py`: `test_raw_data_not_trimmed` reads code only for remotefr | Open | D107 |
|  | P206 | remotefr (3 fixes): Does not use the profile's keywords | Open |  |
|  | P207 | remotefr (3 fixes): Does not read every page of the profile's searches | Open |  |
|  | P208 | remotefr (3 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P209 | remotefr: Does not respect the site's rate limit | Open | S8, F8.10 |
| S46.E15 | P304 | remotefr: Never marks its fetch complete | Open | S5 |
| S47.12 | P352 | remotefr: Not checked whether the location of a remote job means where the person must live | Open | S3 |
| S48.41 | P416 | remotefr: Its searches have no time limit | Open | S18, P209 |
| S55.40 | P595 | remotefr: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### collective_work

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | D107.9 | `tests/test_raw_data_complete.py`, `src/discovery/sources/passive/collective_work.py`: `test_raw_data_not_trimmed` reads code only for collective_work | Open | D107 |
|  | P027 | collective_work (4 fixes): Does not use the profile's keywords | Open |  |
|  | P028 | collective_work (4 fixes): Does not read every page of the profile's searches | Open |  |
|  | P029 | collective_work (4 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P030 | collective_work: Does not respect the site's rate limit | Open | S8 |
| S46.E18 | P282 | collective_work: Never marks its fetch complete | Open | S5 |
| S48.8 | P383 | collective_work: Its searches have no time limit | Open | S18, P030 |
|  | P031 | collective_work (4 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.6 | P561 | collective_work: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
|  | S49.2 | collective_work: A wait is written in the code | Open | S9 |

## Release 1.9: International boards A

### findwork

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P041 | findwork (5 fixes): Does not use the profile's keywords | Open |  |
|  | P042 | findwork (5 fixes): Does not read every page of the profile's searches | Open |  |
|  | P045 | findwork (5 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P044 | findwork (5 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P046 | findwork: Does not respect the site's rate limit | Open | S8 |
| S46.C3 | P043 | findwork: Does not use the profile's last-run date | Open | S5 |
| S47.18 | P358 | findwork: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.11 | P386 | findwork: Its searches have no time limit | Open | S18, P046 |
|  | P047 | findwork (5 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
|  | V42.5 | Work modes: Findwork's remote sign alone is shown as Remote, not checked on the site | Open | V37.4 |
| S55.9 | P564 | findwork: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### themuse

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | F8.11 | themuse: no countries, market, languages or limits | Open | F7.1 |
|  | P248 | themuse (5 fixes): Does not use the profile's keywords | Open |  |
|  | P249 | themuse (5 fixes): Does not read every page of the profile's searches | Open |  |
|  | P251 | themuse (5 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P250 | themuse (5 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P252 | themuse: Does not respect the site's rate limit | Open | S8, F8.11 |
| S46.D4 | P309 | themuse: Does not use the profile's last-run date | Open | S5 |
| S47.29 | P369 | themuse: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.49 | P424 | themuse: Its searches have no time limit | Open | S18, P252 |
|  | P253 | themuse (5 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
|  | V42.4 | Work modes: The Muse's remote sign alone is shown as Remote, not checked on the site | Open | V37.4 |
| S55.48 | P603 | themuse: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### landing_jobs

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P147 | landing_jobs (5 fixes): Does not use the profile's keywords | Open |  |
|  | P148 | landing_jobs (5 fixes): Does not read every page of the profile's searches | Open |  |
|  | P151 | landing_jobs (5 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P150 | landing_jobs (5 fixes): The site ignores what the plugin asks for the profile | Open |  |
|  | P152 | landing_jobs: Does not respect the site's rate limit | Open | S8 |
| S46.C4 | P149 | landing_jobs: Does not use the profile's last-run date | Open | S5 |
| S47.34 | P374 | landing_jobs: Not checked whether the location of a remote job means where the person must live | Open | S3 |
| S48.30 | P405 | landing_jobs: Its searches have no time limit | Open | S18, P152 |
|  | P153 | landing_jobs (5 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.28 | P583 | landing_jobs: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### ageelink

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | D107.1 | `tests/test_raw_data_complete.py`, `src/discovery/sources/passive/ageelink.py`: `test_raw_data_not_trimmed` reads code only for ageelink | Open | D107 |
|  | P627 | ageelink: Does not use the profile's keywords | Open |  |
|  | P008 | ageelink (3 fixes): Does not read every page of the profile's searches | Open |  |
|  | P009 | ageelink (3 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P010 | ageelink: Does not respect the site's rate limit | Open | S8 |
| S46.D13 | P278 | ageelink: Does not use the profile's last-run date | Open | S5 |
| S48.3 | P378 | ageelink: Its searches have no time limit | Open | S18, P010 |
|  | P011 | ageelink (3 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.2 | P557 | ageelink: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

## Release 1.10: International boards B

### arbeitnow

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P017 | arbeitnow (5 fixes): Does not use the profile's keywords | Open |  |
|  | P018 | arbeitnow (5 fixes): Does not read every page of the profile's searches | Open |  |
|  | P020 | arbeitnow (5 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P019 | arbeitnow (5 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P336 | arbeitnow: Does not respect the site's rate limit | Open | S8 |
| S46.D1 | P279 | arbeitnow: Does not use the profile's last-run date | Open | S5 |
| S47.16 | P356 | arbeitnow: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.5 | P380 | arbeitnow: Its searches have no time limit | Open | S18, P336 |
|  | P320 | arbeitnow (5 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.3 | P558 | arbeitnow: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### glassdoor

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| F1 | F1 | glassdoor, google_jobs + other JobSpy boards: No Google Jobs source; `glassdoor.py` is a plain scraper (LinkedIn out of scope: P333) | Open | S3 |
|  | P067 | glassdoor (7 fixes): Does not use the profile's places | Open |  |
|  | P068 | glassdoor (7 fixes): Does not read every page of the profile's searches | Open |  |
|  | P072 | glassdoor (7 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P071 | glassdoor (7 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P070 | glassdoor (7 fixes): The site ignores what the plugin asks for the profile | Open |  |
|  | P073 | glassdoor: Does not respect the site's rate limit | Open | S8 |
| S46.B7 | P069 | glassdoor: Does not use the profile's last-run date | Open | S5 |
| S47.32 | P372 | glassdoor: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.15 | P390 | glassdoor: Its searches have no time limit | Open | S18, P073 |
|  | P432 | glassdoor: An hourly salary is saved with no unit | Open |  |
|  | P433 | glassdoor: The salary is read rounded from the list card | Open |  |
|  | P074 | glassdoor (7 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
|  | V42.6 | Work modes: Glassdoor's remote sign alone is shown as Remote, not checked on the site | Open | V37.4 |
| S55.13 | P568 | glassdoor: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### personio

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | F8.12 | personio: no countries, market, languages, sectors or limits | Open | F7.1 |
|  | P487 | personio: Its two companies have no Personio job page: 0 jobs on every run | Open |  |
|  | P633 | personio: Not checked whether the site has a keyword search | Open |  |
|  | P189 | personio (3 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P188 | personio (3 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P190 | personio: Does not respect the site's rate limit | Open | S8, F8.12 |
| S46.E4 | P301 | personio: Never marks its fetch complete | Open | S5 |
| S48.37 | P412 | personio: Its searches have no time limit | Open | S18, P190 |
|  | P191 | personio (3 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
|  | V42.1 | Work modes: Personio's remote sign alone is shown as Remote, not checked on the site | Open | V37.4 |
| S55.36 | P591 | personio: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
|  | D138 | `tests/test_raw_data_complete.py`, `tests/test_code_rules.py`: `test_raw_data_not_trimmed` reads code only for personio | Open | P487 |

### teamtailor

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | F8.13 | teamtailor: no countries, market, languages or limits | Open | F7.1 |
|  | P634 | teamtailor: Not checked whether the site has a keyword search | Open |  |
|  | P238 | teamtailor (3 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P237 | teamtailor (3 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P239 | teamtailor: Does not respect the site's rate limit | Open | S8, F8.13 |
| S46.E6 | P308 | teamtailor: Never marks its fetch complete | Open | S5 |
| S48.47 | P422 | teamtailor: Its searches have no time limit | Open | S18, P239 |
|  | P240 | teamtailor (3 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
|  | V42.3 | Work modes: Teamtailor's remote sign alone is shown as Remote, not checked on the site | Open | V37.4 |
| S55.46 | P601 | teamtailor: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### smartrecruiters

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S55.43 | P598 | smartrecruiters: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### ashby

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P629 | ashby: Not checked whether the site has a keyword search | Open |  |

### greenhouse

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P630 | greenhouse: Not checked whether the site has a keyword search | Open |  |

### lever

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P631 | lever: Not checked whether the site has a keyword search | Open |  |

### recruitee

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P632 | recruitee: Not checked whether the site has a keyword search | Open |  |

### kairosds

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P635 | kairosds: Not checked whether the site has a keyword search | Open |  |

### paradigma_digital

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P636 | paradigma_digital: Not checked whether the site has a keyword search | Open |  |

## Release 1.11: Country boards A

### reed

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | F8.14 | reed: no countries, market, languages, sectors or limits | Open | F7.1 |
|  | D107.8 | `tests/test_raw_data_complete.py`, `src/discovery/sources/passive/reed.py`: `test_raw_data_not_trimmed` reads code only for reed | Open | D107 |
|  | P194 | reed (5 fixes): Does not use the profile's keywords | Open |  |
|  | P195 | reed (5 fixes): Does not read every page of the profile's searches | Open |  |
|  | P198 | reed (5 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P197 | reed (5 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P199 | reed: Does not respect the site's rate limit | Open | S8, F8.14 |
| S46.C6 | P196 | reed: Does not use the profile's last-run date | Open | S5 |
| S47.22 | P362 | reed: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.39 | P414 | reed: Its searches have no time limit | Open | S18, P199 |
|  | P200 | reed (5 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.38 | P593 | reed: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### usajobs

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | F8.15 | usajobs: no countries, market, languages or limits | Open | F7.1 |
|  | P254 | usajobs (5 fixes): Does not use the profile's keywords | Open |  |
|  | P255 | usajobs (5 fixes): Does not read every page of the profile's searches | Open |  |
|  | P259 | usajobs (5 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P258 | usajobs (5 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P257 | usajobs (5 fixes): The site ignores what the plugin asks for the profile | Open |  |
|  | P260 | usajobs: Does not respect the site's rate limit | Open | S8, F8.15 |
| S46.B5 | P256 | usajobs: Does not use the profile's last-run date | Open | S5 |
| S47.11 | P351 | usajobs: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.50 | P425 | usajobs: Its searches have no time limit | Open | S18, P260 |
| S55.49 | P604 | usajobs: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### france_travail

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | D107.2 | `tests/test_raw_data_complete.py`, `src/discovery/sources/passive/france_travail.py`: `test_raw_data_not_trimmed` reads code only for france_travail | Open | D107 |
|  | P053 | france_travail (5 fixes): Does not use the profile's keywords | Open |  |
|  | P054 | france_travail (5 fixes): Does not read every page of the profile's searches, nor save each job's origin | Open |  |
|  | P057 | france_travail (5 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P056 | france_travail (5 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P058 | france_travail: Does not respect the site's rate limit | Open | S8 |
| S46.C10 | P055 | france_travail: Does not use the profile's last-run date | Open | S5 |
| S47.33 | P373 | france_travail: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.13 | P388 | france_travail: Its searches have no time limit | Open | S18, P058 |
|  | P059 | france_travail (5 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.11 | P566 | france_travail: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

## Release 1.12: Country boards B

### hellowork

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | D107.3 | `tests/test_raw_data_complete.py`, `src/discovery/sources/passive/hellowork.py`: `test_raw_data_not_trimmed` reads code only for hellowork | Open | D107 |
|  | P082 | hellowork (5 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P084 | hellowork: Does not respect the site's rate limit | Open | S8 |
| S46.C2 | P081 | hellowork: Does not use the profile's last-run date | Open | S5 |
| S47.30 | P370 | hellowork: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.17 | P392 | hellowork: Its searches have no time limit | Open | S18, P084 |
|  | P085 | hellowork (5 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.15 | P570 | hellowork: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
|  | P619 | hellowork: Its jobs have no publication date and no job page data | Open |  |

### indeed_fr

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P100 | indeed_fr (5 fixes): Does not use the profile's places | Open |  |
|  | P101 | indeed_fr (5 fixes): Caps the results of the profile's searches | Open |  |
|  | P103 | indeed_fr (5 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P104 | indeed_fr: Does not respect the site's rate limit | Open | S8 |
|  | P314 | indeed_fr: Not checked | Open |  |
|  | P315 | indeed_fr: Not checked | Open |  |
| S46.B4 | P102 | indeed_fr: Does not use the profile's last-run date | Open | S5 |
| S47.27 | P367 | indeed_fr: Not checked whether the location of a remote job means where the person must live | Open | S3 |
| S48.20 | P395 | indeed_fr: Its searches have no time limit | Open | S18, P104 |
|  | P105 | indeed_fr (5 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.18 | P573 | indeed_fr: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
| S59.15 | P655 | indeed_fr: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Open | P641 |

### pagepersonnel_fr

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | F8.16 | pagepersonnel_fr: no countries, market, languages or limits | Open | F7.1 |
|  | D107.4 | `tests/test_raw_data_complete.py`, `src/discovery/sources/passive/pagepersonnel_fr.py`: `test_raw_data_not_trimmed` reads code only for pagepersonnel_fr | Open | D107 |
|  | P178 | pagepersonnel_fr (6 fixes): Does not use the profile's keywords | Open |  |
|  | P179 | pagepersonnel_fr (6 fixes): Does not use the profile's places | Open |  |
|  | P180 | pagepersonnel_fr (6 fixes): Does not read every page of the profile's searches | Open |  |
|  | P182 | pagepersonnel_fr (6 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P181 | pagepersonnel_fr (6 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P183 | pagepersonnel_fr: Does not respect the site's rate limit | Open | S8, F8.16 |
| S46.D7 | P299 | pagepersonnel_fr: Does not use the profile's last-run date | Open | S5 |
| S47.35 | P506 | pagepersonnel_fr: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.35 | P410 | pagepersonnel_fr: Its searches have no time limit | Open | S18, P183 |
|  | P184 | pagepersonnel_fr (6 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.34 | P589 | pagepersonnel_fr: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
|  | S49.3 | pagepersonnel_fr: A wait is written in the code | Open | S9 |

## Release 1.13: Country boards C

### talent_com_fr

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | F8.17 | talent_com_fr: no countries, market, languages or limits | Open | F7.1 |
|  | D107.6 | `tests/test_raw_data_complete.py`, `src/discovery/sources/passive/talent_com_fr.py`: `test_raw_data_not_trimmed` reads code only for talent_com_fr | Open | D107 |
|  | P319 | talent_com_fr (6 fixes): Does not use the profile's keywords | Open | D82 |
|  | P230 | talent_com_fr (6 fixes): Does not use the profile's places | Open |  |
|  | P231 | talent_com_fr (6 fixes): Does not read every page of the profile's searches | Open |  |
|  | P234 | talent_com_fr (6 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P233 | talent_com_fr (6 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P235 | talent_com_fr: Does not respect the site's rate limit | Open | S8, F8.17 |
| S46.C8 | P232 | talent_com_fr: Does not use the profile's last-run date | Open | S5 |
| S48.46 | P421 | talent_com_fr: Its searches have no time limit | Open | S18, P235 |
|  | P236 | talent_com_fr (6 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.45 | P600 | talent_com_fr: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
| S59.16 | P656 | talent_com_fr: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Open | P641 |

### jobs_ch

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P131 | jobs_ch (3 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P130 | jobs_ch (3 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P132 | jobs_ch: Does not respect the site's rate limit | Open | S8 |
| S46.C12 | P129 | jobs_ch: Does not use the profile's last-run date | Open | S5 |
| S47.26 | P366 | jobs_ch: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.26 | P401 | jobs_ch: Its searches have no time limit | Open | S18, P132 |
|  | P133 | jobs_ch (3 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.24 | P579 | jobs_ch: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
| S59.17 | P657 | jobs_ch: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Open | P641 |

### jobup_ch

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | D107.7 | `tests/test_raw_data_complete.py`, `src/discovery/sources/passive/jobup_ch.py`: `test_raw_data_not_trimmed` reads code only for jobup_ch | Open | D107 |
|  | P141 | jobup_ch (3 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P140 | jobup_ch (3 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P142 | jobup_ch: Does not respect the site's rate limit | Open | S8 |
| S46.C13 | P139 | jobup_ch: Does not use the profile's last-run date | Open | S5 |
| S47.25 | P365 | jobup_ch: Not checked whether the location of a remote job means where the person must live | Open | S3 |
| S48.28 | P403 | jobup_ch: Its searches have no time limit | Open | S18, P142 |
|  | P143 | jobup_ch (3 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.26 | P581 | jobup_ch: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
| S59.18 | P658 | jobup_ch: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Open | P641 |

## Release 1.14: Country boards D

### swissdevjobs_ch

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | F8.18 | swissdevjobs_ch: no countries, market, languages or limits | Open | F7.1 |
|  | P637 | swissdevjobs_ch: Not checked whether the site has a keyword search | Open |  |
|  | D107.11 | `tests/test_raw_data_complete.py`, `src/discovery/sources/passive/swissdevjobs_ch.py`: `test_raw_data_not_trimmed` reads code only for swissdevjobs_ch | Open | D107 |
|  | P227 | swissdevjobs_ch (2 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P228 | swissdevjobs_ch: Does not respect the site's rate limit | Open | S8, F8.18 |
| S46.E11 | P307 | swissdevjobs_ch: Never marks its fetch complete | Open | S5 |
| S47.38 | P509 | swissdevjobs_ch: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.45 | P420 | swissdevjobs_ch: Its searches have no time limit | Open | S18, P228 |
|  | P229 | swissdevjobs_ch (2 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.44 | P599 | swissdevjobs_ch: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
|  | S49.4 | swissdevjobs_ch: A wait is written in the code | Open | S9 |
|  | S14.2 | swissdevjobs_ch, germantechjobs_de: A limit is written in the code | Open |  |

### job_room_swiss

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P109 | job_room_swiss (6 fixes): Does not use the profile's keywords | Open |  |
|  | P111 | job_room_swiss (6 fixes): Does not read every page of the profile's searches | Open |  |
|  | P114 | job_room_swiss (6 fixes): Hides errors: the profile gets fewer jobs without being told | Open |  |
|  | P113 | job_room_swiss (6 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P110 | job_room_swiss (6 fixes): Filters the contract type itself | Open |  |
|  | P115 | job_room_swiss: Does not respect the site's rate limit | Open | S8 |
| S46.B2 | P112 | job_room_swiss: Does not use the profile's last-run date | Open | S5 |
| S47.36 | P507 | job_room_swiss: Not checked whether the location of a remote job means where the person must live | Open | S3, S41 |
| S48.22 | P397 | job_room_swiss: Its searches have no time limit | Open | S18, P115 |
|  | P116 | job_room_swiss (6 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
|  | V42.7 | Work modes: Job-Room's remote sign alone is shown as Remote, not checked on the site | Open | V37.4 |
| S55.20 | P575 | job_room_swiss: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |

### germantechjobs_de

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | D107.10 | `tests/test_raw_data_complete.py`, `src/discovery/sources/passive/germantechjobs_de.py`: `test_raw_data_not_trimmed` reads code only for germantechjobs_de | Open | D107 |
|  | P060 | germantechjobs_de (5 fixes): Does not use the profile's keywords | Open |  |
|  | P061 | germantechjobs_de (5 fixes): Does not read every page of the profile's searches | Open |  |
|  | P063 | germantechjobs_de (5 fixes): Does not decide by the profile's work mode and country | Open | S1/S3 |
|  | P062 | germantechjobs_de (5 fixes): The site ignores what the plugin asks for the profile | Open |  |
|  | P064 | germantechjobs_de: Does not respect the site's rate limit | Open | S8 |
| S46.D9 | P286 | germantechjobs_de: Does not use the profile's last-run date | Open | S5 |
| S47.31 | P371 | germantechjobs_de: Not checked whether the location of a remote job means where the person must live | Open | S3 |
| S48.14 | P389 | germantechjobs_de: Its searches have no time limit | Open | S18, P064 |
|  | P439 | germantechjobs_de: The last jobs of each page have no card; title, company, place and salary are lost | Open |  |
|  | P440 | germantechjobs_de, swissdevjobs_ch: The card's place is a street address, so on-site jobs are kept wherever they are | Open |  |
|  | P065 | germantechjobs_de (5 fixes): Uses its own copy instead of the shared code | Open | S1, S2, S3, S4.0, S5 |
| S55.12 | P567 | germantechjobs_de: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54 |
|  | S49.5 | germantechjobs_de: A wait is written in the code | Open | S9 |

## Release 2.0: Careerjet on GitHub Actions

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | P609 | careerjet: The Careerjet API answers only the addresses approved in the Careerjet partner account, and a GitHub Actions run has a new address each time | Open |  |
|  | S63 | shared (no plugin), `config/settings.yaml`, `adzuna.py`, `careerjet.py`: The words for "remote" are kept per source | Open | P609 |
|  | P539 | careerjet: The remote words are the same for every profile, whatever its languages | Open | P609 |
| S55.5 | P560 | careerjet: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Open | S54, P609 |
| S59.19 | P659 | careerjet: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Open | P641, P609 |
|  | D139 | `tests/test_raw_data_complete.py`, `tests/test_code_rules.py`: `test_raw_data_not_trimmed` reads code only for careerjet | Open | P609 |

## Release Last: Blocked, to define, docs and tooling

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | V42 | V42.1–V42.7: A loose remote sign of the MVP Version 2.0 sources (Personio, Lenny's Jobs, Teamtailor, The Muse, Findwork, Glassdoor, Job-Room) is not checked on the site | Open | V37.4 |
|  | V9 | Sign-up form: a new person is added only by the admin in `config/` | To define | V5 |
|  | V38 | Site: Excel export only on the laptop, from a local file | To define | V5 |
|  | S46 | MVP Version 2.0 plugins: The MVP Version 2.0 plugins do not ask for jobs since the last run | Open |  |
|  | S47 | MVP Version 2.0 plugins: Not checked, for the MVP Version 2.0 plugins, whether the location of a remote job means where the person must live | Open | S3 |
|  | S48 | MVP Version 2.0 plugins: The searches of the MVP Version 2.0 plugins have no time limit | Open | S18 |
|  | S55 | every plugin: No plugin says why its answer held no job | Open | S54 |
|  | S14.3 | frenchtech120, `active/_base.py` (company lists): Limits are written in the code | Open |  |
|  | S14.4 | `scripts/export_jobs_xlsx.py`: A limit is written in the code | Open |  |

V42 is `Done` when V42.1–V42.7 are `Done`; S46, S47, S48 and S55 when their plugin subtasks are `Done`.

## Done

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
|  | D140 | `scripts/pre_push_check.py`, `.claude/rules/testing.md`, `.claude/skills/`: Closing a ticket takes long: most pushes run every test, one after another | Done | D140.1, D140.2, D140.3 |
|  | D140.1 | `scripts/pre_push_check.py`, `tests/test_pre_push_check.py`, `requirements-dev.txt`, `.claude/skills/finish-release/SKILL.md`: The tests run one after another on a laptop with 14 logical processors | Done |  |
|  | D140.2 | `scripts/pre_push_check.py`, `tests/test_pre_push_check.py`: A changed script or sample file runs tests that never read it | Done |  |
|  | D140.3 | `.claude/rules/testing.md`, `.claude/skills/build-item/SKILL.md`: The website's tests run for a ticket that changes nothing they read | Done |  |
|  | D141 | `scripts/pre_push_check.py`, `tests/test_pre_push_check.py`: A test file that imports another test file does not run when that one changes | Done |  |
|  | D142 | `docs/backlog/`, `docs/backlog/index.md`: Open items ask for a live test they do not need | Done |  |
|  | S83 | S83.1–S83.10, shared: A place Scout cannot read, or that the ad contradicts, is never checked by anything else | Done | S83.6, S83.7 |
| S83.1 | S83.1 | shared (`places.py`): Nothing tells which on-site and hybrid ads have a doubtful place | Done |  |
| S83.8 | S83.8 | `src/db.py`, `scripts/send_jobs_to_turso.py`: No doubtful job is saved | Done | S83.1 |
| S83.2 | S83.2 | shared (`place_check.py`): No code decides from a town found in the ad | Done |  |
| S83.3 | S83.3 | shared (`place_ai.py`): Scout uses no AI: nothing can read in an ad which town the work is in | Done | S83.1 |
| S83.4 | S83.4 | `scripts/try_place_ai.py`: Nobody knows how often the AI is right: try two free models on 200 checked ads | Done | S83.2, S83.3 |
| S83.9 | S83.9 | shared (`place_check.py`, `place_ai.py`): A good job is judged too far: a shortened town name is measured to a far namesake, and the AI takes an agency's branch for the workplace | Done | S83.4 |
| S83.10 | S83.10 | shared (`place_ai.py`): One AI service only: when its free amount is used up or it is down, no doubtful job is checked until 00:00 UTC | Done | S83.9 |
| S83.5 | S83.5 | `src/db.py`, `scripts/check_places.py`: A saved job has no place to say that it is too far | Done | S83.1, S83.4, S83.8, S83.9, S83.10 |
| S83.6 | S83.6 | `scripts/daily.py`, `SECRETS_YAML`: The daily run on GitHub checks no place | Done | S83.5 |
| S83.7 | S83.7 | `site/lib/jobs.ts`: The jobs page shows a job marked Too far like any other | Done | S83.5 |
|  | V55 | `site/app/jobs/jobs-table.tsx`: The Stage and Work mode filters cannot hide a value | Done |  |
|  | P216 | remotive (5 fixes): The site ignores what the plugin asks for the profile | Replaced by P213 |  |
|  | P218 | remotive: Does not respect the site's rate limit | Replaced by P213 | S8 |
|  | P211 | remoteok (3 fixes): Does not read every page of the profile's searches | Replaced by P210 |  |
|  | P175 | nodesk (4 fixes): Does not read every page of the profile's searches | Replaced by P174 |  |
|  | P177 | nodesk: Does not respect the site's rate limit | Replaced by P174 | S8 |
|  | P135 | jobspresso (4 fixes): Does not read every page of the profile's searches | Replaced by P134 |  |
|  | P137 | jobspresso: Does not respect the site's rate limit | Replaced by P134 | S8 |
|  | P155 | lennys_jobs (4 fixes): Does not read every page of the profile's searches | Replaced by P154 |  |
|  | P157 | lennys_jobs: Does not respect the site's rate limit | Replaced by P154 | S8 |
|  | S49.1 | lennys_jobs: A wait is written in the code | Replaced by P154 | S9 |
|  | P088 | himalayas (6 fixes): Caps the results of the profile's searches | Replaced by P086 |  |
|  | P087 | himalayas (6 fixes): Does not read every page of the profile's searches | Replaced by P086 |  |
|  | P089 | himalayas (6 fixes): The site ignores what the plugin asks for the profile | Replaced by P086 |  |
|  | P091 | himalayas: Does not respect the site's rate limit | Replaced by P086 | S8 |
|  | P214 | remotive (5 fixes): Does not read every page of the profile's searches | Not needed: the other jobs need a paid membership |  |
|  | P436 | remotive: Not checked live that a category with more than 100 jobs returns all of them | Not needed: P213 removes the categories |  |
|  | P664 | workable: A hybrid job is saved as remote when bold marks separate its words | Done |  |
|  | S79 | shared (`work_mode.py`): A share of days from home written after "teletrabajo" is not read as hybrid | Done |  |
|  | S80 | shared (`work_mode.py`): A remote job whose ad also names a hybrid option is shown as Hybrid | Done |  |
|  | D136 | `requirements.txt`, `scripts/run_jobs.py`: Searches fail on the laptop when another project rewrites the certificate file Scout reads | Done |  |
|  | V54 | `site/app/jobs/jobs.css`: The source links of the jobs page are not readable on the dark background | Done |  |
|  | S78 | shared (Turso prod, `scripts/relabel_saved_jobs.py`): The jobs saved in Turso prod keep their old work mode and broken accents | Done | S75 |
|  | S22 | shared (no plugin), `places.py`: Some towns written with ß are not found, so an on-site job there is kept wherever it is | Done |  |
|  | S9 | shared + plugins: Some waits are written in the code, so `config/settings.yaml` never changes them: `browser.py` (page 15 s `fetch_rendered` default, 8 s network idle in `fetch_rendered`, 5 s consent `_CONSENT_WAIT_MS`); `infojobs_api.py` 15 s (`_apify_usage`) and 90 s Apify run `_ACTOR_TIMEOUT` | Done | S10 |
|  | S14 | shared (`language.py`): The limit that decides an ad's language is written in the code | Done |  |
|  | S12 | shared + plugins: 9 config reads have a fallback written in the code, so a key missing from the config files goes unnoticed and the code's own value is used | Done | S12.0 |
|  | S13 | plugins: The page size a plugin asks a site for, and a site maximum it counts on, are written in the code | Done |  |
| F3 | F3 | base.py + plugins with detail pages: `_fetch_description` reuses saved descriptions and `run()` loads detail pages only for kept jobs; no per-source count of pages fetched vs reused | Done |  |
|  | D137 | `scripts/stage_backlog.py`: A line staged as the first of its release goes above the table's header | Done |  |
|  | D27 | `scripts/make_backlog_html.py`: The button says "Copied" only when the command is copied, "Select + Ctrl+C" where the browser blocks the clipboard, and "Copy" again after 2 s | Done |  |
|  | D40 | `tests/test_code_rules.py`, `requirements-dev.txt`: Not checked | Done |  |
|  | D74 | `.claude/skills/add-source/SKILL.md`: D18's steps do not name `docs/dead-sources.md`, so a dead source can be built again | Done | D18 |
|  | D99 | `tests/test_raw_data_complete.py`, `tests/test_code_rules.py`, `tests/test_recruitee.py`, the plugins of the list: the web-page sources with no key or quota and no country keep the fields they parsed, not their card or job page's data | Done | D81 |
|  | D100 | `tests/test_raw_data_complete.py`, `tests/test_code_rules.py`: `test_raw_data_not_trimmed` reads code only for adzuna and infojobs_api | Done | D81 |
|  | D101 | `tests/test_raw_data_complete.py`, `tests/test_code_rules.py`: `test_raw_data_not_trimmed` reads code only for linkedin | Done |  |
|  | D107 | `tests/test_raw_data_complete.py`, `tests/test_code_rules.py`, `src/discovery/sources/passive/findwork.py`, `src/discovery/sources/passive/glassdoor.py`, `src/discovery/sources/passive/jobgether.py`, `src/discovery/sources/passive/jobspresso.py`, `src/discovery/sources/passive/lennys_jobs.py`, `src/discovery/sources/passive/nodesk.py`: `test_raw_data_not_trimmed` reads their code only; a web-page source keeps the fields it parsed, not its card or its job page's data | Done | D99 |
|  | D75 | `.claude/skills/fix-item/SKILL.md`: Step 1 stops only when a **Depends on** line is not `Done` | Not needed: `/fix-item` reads the rule an item cites (D73) and the user approves each plan | D73 |
|  | S17 | shared (`work_mode.py`): An ad that gives days from home a week and a time-limited "from anywhere" is marked remote | Done | S16 |
|  | S34 | shared (`work_mode.py`): "Hybrid" is read from words that are not about how the job is done | Done |  |
|  | V37 | Work modes: two sets of rules, `work_mode.py` (the fetch) and the site's copy in `src/db.py` (the jobs page) | Done | V34.4 |
|  | V40 | Work modes: a full-remote phrase followed by ": No" is read as Remote | Done |  |
|  | V41 | Work modes: "remote" in the title wins over hybrid work in the description | Done |  |
| S47.37 | P508 | smartrecruiters: Not checked whether the location of a remote job means where the person must live | Done | S47, S41 |
|  | S74 | indeed_es, infojobs_api, jobfluent, kairosds, manfred, paradigma_digital, recruitee, tecnoempleo: Not checked whether the location of a remote job means where the person must live | Done | S3, S41 |
|  | P545 | dynamite_jobs: A job's location shows the site's code `eastern-europe` | Done |  |
|  | P628 | dynamite_jobs: Does not use the profile's keywords | Done |  |
| S59.1 | P641 | wellfound: An ad that says the job is at a client's site five days a week is saved as remote | Done |  |
| S59.2 | P642 | adzuna, ashby, greenhouse, indeed_es, infojobs_api, jobfluent, kairosds, lever, linkedin, recruitee, smartrecruiters, tecnoempleo, workable: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Done | P641 |
|  | P660 | indeed_es: An ad's on-site and remote wording is read wrongly | Done | P642 |
|  | P661 | indeed_es: Jobs whose text Indeed sends with broken accents are saved broken | Done |  |
|  | P662 | shared: An ad that lists Catalan with a level is not read as asking for Catalan | Done |  |
|  | P663 | shared: A Spanish ad whose requirements are written in Catalan is read as Catalan and dropped | Done | P662 |
|  | S75 | shared: A saved job keeps its old remote label when the work mode rules change | Done | P660, P661 |
|  | S76 | shared: A remote job that requires living in a place far from the profile's cities is kept | Done |  |
|  | S77 | shared (`work_mode.py`): An ad's bold marks hide its work mode | Done |  |
|  | V53 | Vercel: Function Storage at 75% of the free 10 GB | Done |  |
|  | V53.2 | Vercel: Function Storage at 75% of the free 10 GB, not reduced | Done | V53.1 |
|  | V53.3 | Vercel: Scout gives no notice when the storage gets close to 10 GB | Done |  |
|  | V53.4 | Vercel: Every pushed commit is built, whatever the storage used | Done |  |
|  | D123 | `.claude/skills/finish-release/SKILL.md`, `.claude/hooks/block_full_pytest.py`: `/finish-release` step 5 runs `pytest tests/`, which the hook refuses | Done |  |
|  | D135 | item skills: Every finished ticket is pushed at once, and every push makes a Vercel deployment | Not needed: the storage is 2.37 GB of 10 GB (V53) and Vercel skips a build at 8 GB (V53.4); each ticket's push backs it up online and runs its tests | V53.2 |
|  | V53.1 | Vercel: The storage of the site's deployments is not measured | Done |  |
| S59.3 | P643 | ashby: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
| S59.4 | P644 | greenhouse: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
| S59.5 | P645 | indeed_es: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
| S59.6 | P646 | infojobs_api: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
| S59.7 | P647 | jobfluent: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
| S59.8 | P648 | kairosds: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
| S59.9 | P649 | lever: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
| S59.10 | P650 | linkedin: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
| S59.11 | P651 | recruitee: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
| S59.12 | P652 | smartrecruiters: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
| S59.13 | P653 | tecnoempleo: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
| S59.14 | P654 | workable: Not checked that a job whose ad says it is done at a set place all week is not saved as remote | Replaced by P642 | P641 |
|  | D131 | `CLAUDE.md`, item skills: Two tickets worked at the same time conflict in the backlog, even when their code is unrelated | Done |  |
|  | D132 | `CLAUDE.md`, item skills: A ticket's backlog commit on `main` takes in another ticket's uncommitted change | Done |  |
|  | D133 | `requirements.md`: The requirements forbid the keep rule indeed_es applies to its search with no place | Done |  |
|  | D134 | `.gitignore`, `CLAUDE.md`, item skills: Two tickets closed on `main` at the same time block each other, even with different IDs | Done |  |
|  | P639 | indeed_es: An on-site job whose location is only a region code is kept, however far it is | Done |  |
|  | S72 | shared (`apify.py`): Only InfoJobs can go through Apify | Done | S62 |
|  | P624 | linkedin: LinkedIn has no route that returns jobs | Done | S62, S72 |
|  | P638 | dailyremote: A job whose company is hidden is saved with its job type as company | Done |  |
|  | S69 | shared (`places.py`): A region in the title keeps a remote job whose place is only in other countries | Done |  |
|  | S70 | shared (`offers.py`): An offer whose company name differs by a legal form between two sources is saved twice | Done |  |
|  | S71 | shared (`language.py`): A job whose title asks for a language the profile does not speak is kept | Done |  |
|  | V37.18 | Work modes: InfoJobs's on-site setting is not used, an on-site job is shown as "Not clear" | Done | V37.17 |
|  | S73 | shared (`consolidate_jobs.py`): A job found again keeps the fields of its first sighting | Done | V37.18 |
|  | P623 | dailyremote: A job is saved with no date, and the search never stops at the date asked | Done |  |
|  | P640 | linkedin: A job older than the date asked is saved | Done |  |
|  | D130 | `docs/backlog/index.md`, items not Done, skills that write items: The user does not understand what a ticket's Expected behavior means | Done |  |
|  | S60 | shared (no plugin), `scripts/run_jobs.py`, `config/sources.yaml`, `docs/requirements.md`: One open item keeps a source off for every profile | Done |  |
|  | S67 | `config/sources.yaml`: Sources off for colombiana because of items about other profiles | Done | S60 |
|  | S61 | shared (no plugin), `config/sources.yaml`: Only 4 sources declare their sectors | Done |  |
|  | P626 | kairosds, `config/sources.yaml`: kairosds is `[tech]` from a company's own words | Done | S61 |
|  | S62 | shared (no plugin), `src/discovery/sources/passive/infojobs_api.py`, `src/db.py`, `config/settings.yaml`: The Apify budget is InfoJobs's, not the account's | Done |  |
|  | S56 | shared (no plugin), `base.py`: With `max_jobs_per_source`, a job its job page then drops is counted as kept | Done |  |
|  | S57 | shared (no plugin), `base.py`: A job whose job page dates it before the date asked is saved | Done |  |
|  | D128 | `config/profiles.yaml`: `colombiana_test` searches 12 keywords | Done |  |
|  | D129 | repository secret `SECRETS_YAML`: On GitHub Actions, InfoJobs and Adzuna never run: the secret holds no Apify key and no Adzuna key | Done |  |
|  | S65 | shared (no plugin), `scripts/run_jobs.py`, `base.py`, the plugins that stop for something missing, `site/app/runs/`: A source skipped for a missing key is reported as "the site sent 0 records" | Done |  |
|  | P625 | adzuna: `prod_release` on GitHub Actions gets no Adzuna call | Done | D129 |
|  | V51 | Jobs page: The jobs page does not show which source found each job | Done |  |
|  | S66 | shared (no plugin), `base.py`, `src/discovery/offers.py`, `src/discovery/places.py`, `src/db.py`, `scripts/consolidate_jobs.py`, `scripts/send_jobs_to_turso.py`: An offer found by two sources is saved twice | Done | V51 |
|  | S68 | shared (no plugin), `scripts/send_jobs_to_turso.py`, `src/db.py`, `src/discovery/offers.py`, `site/lib/jobs.ts`, `site/app/jobs/jobs-table.tsx`, `src/discovery/places.py`, `requirements.txt`: The jobs saved twice before S66 stay twice in Turso | Done | S66 |
|  | V52 | Search form: a place is checked only by the next run | Done |  |
|  | P435 | linkedin: LinkedIn answers 429 to the first request; 0 jobs | Replaced by P624 |  |
|  | P334 | linkedin: Reads only the last day of jobs, not since the last run | Replaced by P624 | P333, P169 |
|  | P430 | linkedin: The remote searches in Saudi Arabia, the United Arab Emirates and Qatar are not run | Replaced by P624 |  |
|  | D122 | `.claude/skills/fix-item/SKILL.md`, `.claude/skills/build-item/SKILL.md`, `.claude/skills/add-source/SKILL.md`: A push is refused with no reason named | Done | — |
|  | P620 | ashby: A job's pay is not saved | Done |  |
|  | P621 | wellfound: A job is saved with no description | Done |  |
|  | P622 | wellfound: A remote job open only to the United States is kept for a profile in Spain | Done |  |
|  | D125 | `.claude/skills/finish-release/SKILL.md`: `/finish-release` step 6 leaves Adzuna asking only for today's jobs | Done |  |
|  | D126 | `scripts/pre_push_check.py`: The push check refuses moving `release` to a main release | Done |  |
|  | D127 | `scripts/pre_push_check.py`: Main's push after a ticket's merge runs the branch push's tests again | Done |  |
|  | S58 | shared (no plugin), `base.py`: A word in bold or in a link starts a new line in the saved description | Done |  |
|  | P553 | infojobs_api: Most Apify searches fail | Done |  |
|  | D115 | `docs/backlog/` (Release 1.1): The Release 1.1 tests do not run on colombiana's search | Done |  |
|  | D116 | `docs/backlog/V43.md`: `test_docs_consistency.py` fails on V43, its Depends on cell is "—" in its file and empty in index.md | Done |  |
|  | S6 | shared (no plugin): SUSPECT means "0 jobs kept", not "0 jobs received"; the "may be broken" counter described in the docs does not exist | Done | S4 |
|  | D118 | `scripts/pre_push_check.py`: Every push runs every test whatever files it changes | Done |  |
|  | D119 | `scripts/pre_push_check.py`: A push that changes a file that is not Python runs every test | Done | D118 |
|  | D120 | `.claude/rules/testing.md`, `.claude/skills/`: The docs say every push runs `pytest tests/` | Done | D118, D119 |
|  | D121 | `scripts/check_hooks.py`: A laptop without the pre-push hook pushes with no check | Done |  |
|  | D104 | `scripts/pre_push_check.py`: Every push runs every test (`pytest tests/`, about 650 tests, about 2 minutes), whatever files it changes | Done |  |
|  | D110 | `.claude/skills/fix-item/SKILL.md`, `CLAUDE.md`: An item whose change is backlog text only goes through every code step | Done |  |
|  | S15 | shared + plugins: `MIN_EXPECTED_RESULTS` is set in `base.py` (1) and in 53 plugins (0 to 20), and nothing reads it | Done |  |
|  | S54 | shared (no plugin): A site's answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S6 |
| S55.4 | P559 | ashby: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.7 | P562 | dailyremote: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.8 | P563 | dynamite_jobs: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.14 | P569 | greenhouse: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.17 | P572 | indeed_es: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.21 | P576 | jobfluent: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
|  | P611 | jobfluent: Reads the whole city lists, not the site's own keyword search | Done |  |
| S55.27 | P582 | kairosds: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.30 | P585 | lever: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.32 | P587 | manfred: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
|  | P612 | manfred: A job's date is Manfred's list's `updatedAt` (its only date), the day the offer last changed | Done | — |
|  | P613 | manfred: A job's url is `/es/job-offers/<id>/<slug>`; the site answers it with a 301 | Done | — |
| S55.35 | P590 | paradigma_digital: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.37 | P592 | recruitee: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.39 | P594 | remote_es_list: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.47 | P602 | tecnoempleo: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.50 | P605 | wellfound: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.51 | P606 | weworkremotely: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
| S55.52 | P607 | workable: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
|  | P614 | workable: Its three company boards written in the code (skyscanner, factorial, gft) hold no job | Done |  |
|  | P615 | wellfound: A job older than `fetch_since()`'s date, dropped in its `_matches_profile`, is counted as "outside the profile's places or remote rules" | Done |  |
|  | P544 | greenhouse; ashby: Doctolib's jobs are lost every run | Done |  |
|  | P554 | infojobs_api: The jobs returned do not match the keyword | Done |  |
|  | P555 | infojobs_api: A lost connection to api.apify.com ends the search | Done |  |
|  | P617 | hellowork: Its own retry after a lost connection instead of the shared one | Done |  |
|  | P616 | shared (no plugin): A lost connection to Turso loses a source's result | Done |  |
|  | P618 | shared (no plugin): A lost connection to Turso loses the run state | Done | P616 |
|  | P610 | infojobs_api: A republished job is saved with its first publication date | Done |  |
| S55.19 | P574 | infojobs_api: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
|  | P552 | infojobs_api: Disabled, so a profile with `use_apify: true` never gets InfoJobs jobs | Done | P553, P554, P555, P574 |
| S55.1 | P556 | adzuna: An answer with no job (a check or refusal page, a page with no job list, an empty data list, the site's own "no results") ends `EMPTY` with no reason | Done | S54 |
|  | D117 | `config/sources.yaml`: adzuna is off, so no profile runs it | Done | P556 |
|  | V43 | `site/`: The admin cannot add a person on the site, so a profile with no login is seen by no one | Done |  |
|  | V46 | `site/`: A job's description is small and narrow on a computer | Done |  |
|  | V47 | `site/`: A description written in Markdown shows its marks as text | Done | V46 |
|  | V48 | `site/`: A person who opens another profile's address gets a server error page | Done |  |
|  | V49 | `site/`: The admin's profile menu lists only the profiles of people with a login | Done |  |
|  | V45 | V45.1–V45.5: A person cannot change their own search | Done | V44 |
|  | V45.1 | `site/`, `scripts/run_jobs.py`: The search is read only from `config/profiles.yaml` | Done | V44 |
|  | V45.2 | `site/`: The search is shown read only | Done | V45.1 |
|  | V45.3 | `scripts/run_jobs.py`, `site/`: An unknown city stops the run | Done | V45.2 |
|  | V45.4 | `scripts/run_jobs.py`, `site/`: A search can have no city | Done | V45.3 |
|  | V45.5 | Turso prod: The prod database has no `profile_search.not_found` column | Done | V45.3 |
|  | D124 | `.claude/skills/finish-release/SKILL.md`: `/finish-release` has no check of the prod site | Done |  |
|  | V50 | V50.1–V50.3: Prod runs the code of `main`, not of the last release | Done |  |
|  | V50.1 | `site/lib/github.ts`: The daily runs into prod start on `main` | Done |  |
|  | V50.2 | Branch `release`: No branch holds what prod runs | Done | V50.1 |
|  | V50.3 | `/finish-release`: Tags only `main` | Done | V50.2 |
|  | D114 | `config/profiles.yaml`: colombiana's keywords say "order matters: indeed_es uses the 1st" | Done |  |
|  | V44 | `site/`: The jobs page does not show what the profile searches | Done |  |
|  | S53 | shared (no plugin): A source listing one sector only runs for every profile | Done |  |
| S53.1 | P546 | jobfluent: Lists startup tech jobs only, and runs for a profile that searches other jobs | Done | S53 |
| S53.2 | P547 | kairosds: Lists one tech consultancy's jobs, and runs for a profile that searches other jobs | Done | S53 |
| S53.3 | P548 | manfred: Lists tech jobs only, and runs for a profile that searches other jobs | Done | S53 |
| S53.4 | P549 | tecnoempleo: Lists IT and telecom jobs only, and runs for a profile that searches other jobs | Done | S53 |
|  | P550 | manfred: A proof of its market is no longer on its page | Done |  |
|  | P551 | tecnoempleo: A proof of its countries is no longer on its page | Done |  |
|  | D113 | `.claude/rules/testing.md`, `config/profiles.yaml`: Every live test runs on `SG_test`, whatever the profile the change is for | Done |  |
|  | P542 | dynamite_jobs: Finds no job: the search key is never read | Done |  |
|  | P535 | infojobs_api: Its official-API route can never run: InfoJobs gives no new developer access | Done |  |
|  | P543 | lever; greenhouse: Aircall's jobs are lost every run | Done |  |
|  | D112 | `.claude/skills/finish-release/SKILL.md`, `config/profiles.yaml`: Nothing says what is done when every line of a release is `Done` | Done | P108 |
|  | P108 | infojobs_api: Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | D80 | `docs/backlog*.md`, `scripts/split_backlog.py`, `.claude/skills/fix-item/SKILL.md`, `tests/test_docs_consistency.py`, `CLAUDE.md`, `.claude/rules/testing.md`: Each item is written twice: in its `docs/backlog*.md`, the file edited, and in `docs/backlog/`, the copy `split_backlog.py` rebuilds | Done | D16 |
|  | D4 | `.claude/skills/fix-item/SKILL.md`, `docs/backlog-docs.md`, `docs/backlog-tooling.md`: Nothing tells the user when to clear; sessions last 8+ hours | Done |  |
|  | D37 | `tests/test_code_rules.py`: Not checked | Done |  |
|  | D23 | `tests/test_code_rules.py`: R10 only in prose | Done |  |
|  | D38 | `tests/test_code_rules.py`: R6 only in prose | Done |  |
|  | D39 | `tests/test_code_rules.py`: The rule only in prose | Done | D46 |
|  | D36 | `tests/test_code_rules.py`: Not checked | Done |  |
|  | D35 | `tests/test_code_rules.py`: Only in prose; `src/discovery/base.py` has defaults such as `config.get("cache_dir", "cache/passive")` | Done |  |
|  | D17 | `docs/requirements.md`: None named; every plugin has open lines | Done | P192, P193, P302 |
|  | D18 | `.claude/skills/add-source/SKILL.md`: No skill; Claude improvises | Done | D17 |
|  | D19 | `.claude/skills/add-source/SKILL.md`: Not tried | Done | D18 |
|  | D41 | `tests/test_code_rules.py`: `CLAUDE.md` points to each script's docstring; not checked | Done |  |
|  | D43 | `docs/backlog/`, `tests/test_docs_consistency.py`, `tests/test_code_rules.py`: Header of backlog `backlog-docs`: "Every unit test is in `tests/test_docs.py`" | Done | D45 |
|  | D71 | `CLAUDE.md`: Rule 8 "Facts only: no dates, history or explanations" starts with "Documentation is written…", so it reads as covering doc files only; commit messages and reports list the steps taken ("added as Done", "HTML regenerated") | Done |  |
|  | D78 | `.claude/rules/testing.md`: Item 1 "Unit test first, when the line names one" holds "`pytest tests/` passes (no network)", so read literally it applies only when the line names a unit test; it allows no failing test, even one that names its open fix item (D82) | Done |  |
|  | D81 | `tests/test_raw_data_complete.py`, `tests/test_code_rules.py`, `docs/requirements.md`, `src/discovery/base.py`, `src/discovery/dates.py`, `src/discovery/sources/passive/jobfluent.py`, `src/discovery/sources/passive/kairosds.py`, `src/discovery/sources/passive/paradigma_digital.py`, `src/discovery/sources/passive/remote_es_list.py`, `src/discovery/sources/passive/tecnoempleo.py`: `test_raw_data_not_trimmed` reads code only; misses trims in helpers and on scraped pages | Done | D37 |
|  | D98 | `tests/test_raw_data_complete.py`, `tests/test_code_rules.py`: `test_raw_data_not_trimmed` reads code only for the API, feed and JobSpy sources with no key or quota | Done | D81 |
|  | D82 | `tests/test_code_rules.py`: `test_r1_no_keyword_slice` checks only cuts; a job title written in the code passes (14 plugins today) | Done | D78 |
|  | D83 | `docs/backlog/`, `tests/test_docs_consistency.py`, `scripts/make_backlog_html.py`: The order number (#) is written twice: in the ticket's index line and in its file `docs/backlog/<ID>.md`, and `test_each_item_written_once` requires both to match | Done |  |
|  | D84 | `CLAUDE.md`, `.claude/skills/fix-item/SKILL.md`: Nothing says a ticket's work goes on a branch named after its ID or that its commit messages start with it; worktree sessions create branches with random names | Done |  |
|  | D85 | `.claude/skills/fix-item/SKILL.md`: Step 3 writes a unit test only when the line names one; a code fix whose line has `—` is written without a test and the push check refuses it | Done | D30 |
|  | D87 | `docs/backlog/index.md`: The lines of the Spain plugins are spread over the bugs backlog | Done |  |
|  | D97 | `docs/backlog/index.md`: P505's index line holds its status in the depends-on cell; `test_each_item_written_once` fails and the push check refuses every push | Done |  |
|  | D106 | `docs/backlog/V27.md`, `docs/backlog/V22.md`, `docs/backlog/V8.1.md`: Their **Depends on** or **Status** differs from its index line; `test_each_item_written_once` fails and the push check refuses every push | Done |  |
|  | D22 | `tests/test_code_rules.py`: R1 only in prose | Done |  |
|  | D21 | `.claude/skills/run-error/SKILL.md`: Not tried | Done | D20 |
|  | D16 | `scripts/make_backlog_html.py`, `scripts/split_backlog.py`: It reads `docs/backlog*.md` | Done | D14, D77 |
|  | D79 | `.claude/skills/run-error/SKILL.md`: Step 7 gives a proposed fix in words; no backlog line | Done | D20 |
|  | D72 | `.claude/skills/fix-item/SKILL.md`, `docs/backlog-tooling.md`: `fix-item` step 6 "`pytest tests/` passes after any code change" repeats `testing.md` item 1 "`pytest tests/` passes (no network)" | Done |  |
|  | D20 | `.claude/skills/run-error/SKILL.md`: No skill; Claude reads everything | Done |  |
|  | D15 | `.claude/skills/fix-item/SKILL.md`: It greps the 307 KB file | Done | D14, D77 |
|  | D77 | `scripts/split_backlog.py`: It splits only `backlog.md`; `backlog-docs.md` and `backlog-tooling.md` stay single files | Done | D14 |
|  | D14 | `docs/backlog/`: One 307 KB file | Done | D7–D13 |
|  | D69 | `CLAUDE.md`: Rule 7 "After `git pull`, run `scripts/db_restore.py` first" repeats the `scripts/db_restore.py` docstring ("Run it after `git pull` brings a newer dump"); `scripts/daily.py` step 0 also restores it | Done |  |
|  | D68 | `docs/requirements.md`: §4 "250 calls/day, 1,000/week, 2,500/month" repeats the `adzuna` comment of `config/settings.yaml` ("25/minute, 250/day, 1,000/week, 2,500/month") | Done |  |
|  | D67 | `docs/backlog.md`, `docs/backlog-docs.md`, `docs/backlog-tooling.md`: `python scripts/make_backlog_html.py` is in the script's docstring, `fix-item` step 7, the `backlog.md` header ("After a change to this file: …") and the `backlog-docs.md` and `backlog-tooling.md` headers ("View: …") | Done |  |
|  | D66 | `.claude/skills/fix-item/SKILL.md`, `docs/backlog.md`: `testing.md` 1 (unit test fails before the change, passes after) is repeated in `fix-item` step 3 "write it; it fails" and the `backlog.md` **Unit test** field "written first and failing until the fix" | Done |  |
|  | D65 | `docs/backlog.md`: The **Status** field "`Done` only when the unit test (if any) passes and the live test matches" repeats `fix-item` step 6, where D51 keeps the definition | Done |  |
|  | D56 | `CLAUDE.md`: Rule 7 "never `--force`" reads as if no one may use it, while `scripts/daily.py` and `scripts/db_dump.py` offer `db_dump.py --force` to the user as one of the two choices | Done |  |
|  | D47 | `CLAUDE.md`, `docs/requirements.md`: The `CLAUDE.md` intro (`data/raw_jobs/<profile>/`, `data/scout.db`, `data/raw_companies/<profile>/`) and `requirements.md` §1 (daily file → master file → database → HTML viewer) both describe where the data goes | Done |  |
|  | D48 | `CLAUDE.md`, `scripts/daily.py`, `README.md`: The "Daily command" line repeats the `scripts/daily.py` docstring (`python scripts/daily.py --profile SG [--no-commit] [--dry-run]`); "Where things are" already points to each script's docstring | Done |  |
|  | D49 | `CLAUDE.md`, `.claude/skills/fix-item/SKILL.md`: Rule 1 "Propose the plan… and wait for a yes" is repeated in `fix-item` step 2 "then wait for the user's yes" | Done |  |
|  | D64 | `.claude/skills/fix-item/SKILL.md`: For a `backlog.md` line, `fix-item` step 4 reads only the `requirements.md` section its Requirement cell names, or `architecture.md` | Done | D62 |
|  | D62 | `CLAUDE.md`, `docs/requirements.md`, `docs/architecture.md`, `.claude/rules/testing.md`, `docs/backlog-docs.md`: Rules 9, 10, 11 and 16 are in `CLAUDE.md` | Done |  |
|  | D58 | `CLAUDE.md`, `docs/requirements.md`: Rule 15 "One profile never touches another's data: its own folders, cache and database rows" is only in `CLAUDE.md`; R12 (Independent, safe to run in parallel) "no writes outside its own cache" does not say whose cache (plugin or profile) | Done | D44 |
|  | D57 | `CLAUDE.md`, `docs/architecture.md`: Rule 13 "`date_posted` = the latest publication date seen | Done | D44 |
|  | D76 | `docs/requirements.md`, `config/profiles.yaml`: R2 "Remote, hybrid and on-site jobs are always searched"; §2 "Never a filter: … a preferred work mode (no profile setting to refuse remote, hybrid or on-site)"; §3 "Remote → Kept"; the `profiles.yaml` comment "a job is kept only if remote or matching one of these" | Done |  |
|  | D54 | `CLAUDE.md`, `docs/requirements.md`: Rule 14 "Cache only an OK response with ≥ 1 record" overlaps R10 (No silent failure) "A partial fetch is not cached as complete" | Done | D44 |
|  | D63 | `README.md`, `config/settings.yaml`, `config/secrets.example.yaml`: 72 lines; the daily commands, single commands, two-laptop sync, API keys and troubleshooting repeat the scripts' docstrings, `secrets.example.yaml`, `.pre-commit-config.yaml`, `requirements.txt` and `src/config.py` | Done |  |
|  | D53 | `CLAUDE.md`: Rule 12 "Never drop a job because of its title | Done | D44 |
|  | D61 | `docs/requirements.md`: §2 "Never a filter" lists time zone; §3 has a row "Time-zone requirement ("US hours") — Ignored, kept" | Done |  |
|  | D60 | `docs/requirements.md`: Section 1 summarises the sections below it: §1.1–1.3 repeat R1, R2, R4, R5; §1.4 repeats R7 ("one month back" also in §2); §1.5 repeats §3 and §2 "Never a filter" (also R4); §1.6 repeats R11; §1.7 repeats R5 and R10 | Done |  |
|  | D59 | `docs/requirements.md`: §1.7 "Plugins are independent, so they can run in parallel" repeats R12 "Independent, safe to run in parallel" | Done |  |
|  | D51 | `CLAUDE.md`, `.claude/rules/testing.md`, `.claude/skills/fix-item/SKILL.md`: Rule 9 says "Done = its unit test passes and its live test matches"; `testing.md` 1 and 5 and `fix-item` step 5 say it again | Done |  |
|  | D44 | `docs/backlog-docs.md`: Not chosen | Done |  |
|  | D50 | `CLAUDE.md`: Rule 6 (two docs disagree → the user decides, then fix the doc) and rule 9 (each piece of information written once) are two rules about the same thing | Done |  |
|  | D45 | `docs/backlog-docs.md`: Not chosen | Done |  |
|  | D46 | `docs/architecture.md`, `docs/requirements.md`, `docs/backlog.md`: No architecture file | Done |  |
|  | D8 | `docs/backlog.md`: S3, S6 contain "you choose" | Done |  |
|  | D12 | `docs/backlog.md`: G01–G… table repeats the S lines; G04 names `config/CLAUDE.md` (gone) | Done |  |
|  | D7 | `docs/backlog.md`: S rows say "Shared rule (common code…)"; L1 and L2 say "Limited source…" | Done |  |
|  | D9 | `docs/backlog.md`: "Today" cells hold `:54-56`, stale after any edit | Done |  |
|  | D11 | `docs/backlog.md`: S4 subtasks sit inside Phase 1 but say "start after phase 1" | Done |  |
|  | D13 | `docs/backlog.md`: "Still UNKNOWN" is a 3-column list | Done |  |
|  | D3 | `.claude/skills/fix-item/SKILL.md`: It looks only in `docs/backlog.md`; `/fix-item D1` finds nothing | Done |  |
|  | D5 | `CLAUDE.md`, `docs/requirements.md`: CLAUDE.md: "the user filters jobs themselves"; requirements §3: jobs are dropped by place, work mode, language | Done |  |
|  | D6 | `.claude/rules/testing.md`, `docs/backlog.md`: `testing.md`: `SG_test`; phase 4 rows: `SG` | Done |  |
|  | D10 | `docs/backlog.md`: S7 names `timeouts.api_seconds`; code and `config.example.yaml` use `network.timeout_api` | Done |  |
|  | D29 | `tests/test_generate_viewer.py`, `tests/test_run_parallel.py`: 3 tests fail: `test_a_profiles_viewer_holds_only_that_profiles_jobs`, `test_a_profile_without_jobs_gives_no_file_and_says_what_to_run`, `test_fast_slow_and_crashing_sources` | Done |  |
|  | D28 | `.pre-commit-config.yaml`, `scripts/pre_push_check.py`: The pre-commit hooks check only secrets (`block-secrets`) and the database dump (`db-dump`); tests, pull and pushed files are not checked; the repo has no GitHub checks | Done | D29 |
|  | D30 | `scripts/pre_push_check.py`, `.claude/rules/testing.md`: Nothing checks it | Done | D28 |
|  | D90 | `requirements.txt`: `pip install -r requirements.txt` fails: `requests==2.32.5` while `convex==0.8.1` needs `requests>=2.33.0` | Done |  |
|  | D105 | `requirements.txt`, `README.md`: No `playwright`; a laptop set up from them fails 2 tests and refuses the push | Done |  |
|  | D94 | `scripts/pre_push_check.py`: A push from a worktree turns the repo bare and stages a sample file | Done |  |
|  | D95 | `scripts/pre_push_check.py`: Each push runs the tests, also on files that already passed | Done |  |
|  | D96 | `.claude/rules/testing.md`, `.claude/skills/fix-item/SKILL.md`, `.claude/skills/build-item/SKILL.md`: `pytest tests/` runs twice in a row on the same files, and a failure of the second run comes after the merge into `main` | Done |  |
|  | D88 | `scripts/make_backlog_html.py`: A subtask line is shown only under its parent line | Done |  |
|  | D103 | `scripts/make_backlog_html.py`: A `V<n>.<m>` subtask is shown as its own card, not under `V<n>` | Done |  |
|  | D108 | `scripts/make_backlog_html.py`, `tests/test_docs_consistency.py`: A backlog page has no filter for the MVP or MVP Version 2.0 lines | Done |  |
|  | D86 | `tests/conftest.py`: In a ticket's worktree, `pytest` tests the main folder's code | Done |  |
|  | D91 | `tests/test_docs_consistency.py`: The docs tests read the files of other tickets' worktrees | Done |  |
|  | D92 | `tests/test_code_rules.py`: `test_r1_no_written_job_title` fails on every run until the items of `JOB_TITLE_FIXES` are Done | Done |  |
|  | D102 | `scripts/check_source_facts.py`: A feed proof prints a warning | Done |  |
|  | D109 | `tests/test_infojobs_api.py`: 5 unit tests call api.infojobs.net | Done |  |
|  | D70 | `.claude/skills/fix-item/SKILL.md`: Step 7 reports commands and evidence with no explanation | Done |  |
|  | D73 | `.claude/skills/fix-item/SKILL.md`, `docs/backlog.md`, `tests/test_docs_consistency.py`: "Read only this" never opens `requirements.md` or `architecture.md` | Done |  |
|  | D93 | `.claude/skills/fix-item/SKILL.md`: The first live run in a ticket's worktree downloads the place data again (about 4 minutes) | Done |  |
|  | D89 | `docs/backlog/index.md`: D86's Status is in its Depends on cell | Done |  |
|  | S24 | shared (no plugin), `base.py`: A setting that is not a number is accepted, and the source crashes with an unclear error | Done |  |
|  | S25 | shared (no plugin), `base.py`: Two requests to the same site can be sent less than the wait apart | Done |  |
|  | S27 | shared (no plugin), `base.py`: A salary in lakh, or followed by an equity share, is saved wrong | Done |  |
|  | S2 | shared (no plugin): The profile's languages are never used: SG keeps 231 German ads, colombiana 433 English ads | Done |  |
|  | S12.0 | shared (no plugin), `base.py`: 6 config reads have a fallback written in the code; the unit tests build plugins with an empty config | Done |  |
|  | S23 | shared (no plugin), `base.py`: `max_jobs_per_source` counts a job later dropped for its language, so a source stops at 5 jobs and keeps 0 | Done | S2 |
|  | S37 | shared (no plugin), `language.py`: A Dutch ad is not detected, so it is kept for a profile that does not read Dutch | Done |  |
|  | S38 | shared (no plugin), `language.py`: German "das" counts as Portuguese only | Done |  |
|  | S29 | shared (no plugin), `places.py`: A job listed under "España" or "Cataluña" is read as a town of that name in Latin America, so an on-site job in Spain is dropped | Done |  |
|  | S30 | shared (no plugin), `run_jobs.py`: A source whose searches all failed ends PARTIAL with 0 jobs, not ERR | Done |  |
|  | S31 | shared (no plugin), `places.py`: A place written "City - District, City" is not found, so an on-site job there is kept wherever it is | Done |  |
|  | S39 | shared (no plugin), `places.py`: A place that is a region or a province is not found, so an on-site or hybrid job there is kept wherever it is | Done |  |
|  | S40 | shared (no plugin), `places.py`: A place written "Sta." for "Santa" is not found, so an on-site or hybrid job there is kept wherever it is | Done |  |
|  | S41 | shared (no plugin), `places.py`, `base.py`; `remote_es_list`: A remote job whose place is a town in another country is kept, though remote.es's place says where the person must live | Done |  |
|  | S42 | shared (no plugin), `places.py`: A whole country or region written "All France" or "Anywhere in Québec" is not read, so an on-site or hybrid job there is kept wherever it is | Done |  |
|  | S36 | shared (no plugin), `work_mode.py`: A hybrid job whose place is not found is kept though its location names only another country | Done |  |
|  | S32 | shared (no plugin), `work_mode.py`: "fullremote" written as one word is not read as full remote | Done |  |
| S2.1 | P449 | manfred: Not checked whether its jobs' language is detected | Done | S2 |
|  | F7.13 | manfred: no countries, market, languages or limits | Done | F7.1 |
|  | P171 | manfred: Hides errors: the profile gets fewer jobs without being told | Done |  |
| S4.E7 | P297 | manfred: Never marks its fetch complete | Done | S5 |
| S18.33 | P408 | manfred: Its searches have no time limit | Done | S18 |
|  | P173 | manfred: Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P172 | manfred: Does not respect the site's rate limit | Done | S8 |
| S2.2 | P450 | kairosds: Not checked whether its jobs' language is detected | Done | S2 |
|  | P528 | kairosds: A hybrid job whose ad names its place is kept by its card's place | Done |  |
|  | P529 | kairosds: Its date comes from the list's "hace N días", later than the job page's own date | Done |  |
| S4.E12 | P294 | kairosds: Never marks its fetch complete | Done | S5 |
|  | P144 | kairosds: Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.29 | P404 | kairosds: Its searches have no time limit | Done | S18 |
|  | P145 | kairosds: Does not respect the site's rate limit | Done | S8 |
| S2.3 | P451 | paradigma_digital: Not checked whether its jobs' language is detected | Done | S2 |
|  | F7.14 | paradigma_digital: no countries, market, languages or limits | Done | F7.1 |
|  | P185 | paradigma_digital: Hides errors: the profile gets fewer jobs without being told | Done |  |
| S4.E13 | P300 | paradigma_digital: Never marks its fetch complete | Done | S5 |
| S18.36 | P411 | paradigma_digital: Its searches have no time limit | Done | S18 |
|  | P187 | paradigma_digital: Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5, S28 |
|  | P186 | paradigma_digital: Does not respect the site's rate limit | Done | S8 |
| S2.4 | P452 | careerjet: Not checked whether its jobs' language is detected | Done | S2 |
|  | P024 | careerjet: Does not use the profile's places | Done | S3 |
|  | P025 | careerjet: Hides errors: the profile gets fewer jobs without being told | Done | S30 |
|  | P484 | careerjet: AE, BE, LU, QA and SA have no Careerjet edition listed, so the fetch is never complete | Done |  |
|  | P485 | careerjet: The `User-Agent` header is written in `careerjet.py` | Done |  |
|  | P486 | shared (no plugin), `base.py`: The name Scout gives itself to job websites is written in the code in 26 places | Done |  |
| S4.D2 | P281 | careerjet: Does not use the profile's last-run date | Done | S5 |
| S18.7 | P382 | careerjet: Its searches have no time limit | Done | S18 |
|  | P026 | careerjet: Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P337 | careerjet: Does not respect the site's rate limit | Done | S8 |
| S12.1 | P472 | careerjet: 3 config reads have a fallback written in the code | Done | S12.0 |
| S13.1 | P477 | careerjet: The page size and a site maximum are written in the code | Done |  |
|  | P493 | careerjet: An ad twice on one page is kept twice | Done |  |
|  | P494 | careerjet: An answer without `hits` past offset 999 ends the search with an unclear error | Done |  |
| S2.5 | P453 | jobfluent: Not checked whether its jobs' language is detected | Done | S2 |
|  | P117 | jobfluent: Does not use the profile's places | Done |  |
|  | P331 | jobfluent: Sends "Barcelona, Spain" to the site instead of the city | Done | F5 |
|  | P481 | jobfluent: The saved date is one day later than the site's | Done |  |
|  | P483 | jobfluent: A Spanish city with no Jobfluent list is skipped with a printed line only; the run ends OK | Done | P119 |
|  | P482 | shared (no plugin), `base.py`: A search that fails after reading some pages drops the jobs of those pages | Done | P119 |
|  | P119 | jobfluent: Hides errors: the profile gets fewer jobs without being told | Done |  |
| S4.D8 | P290 | jobfluent: Does not use the profile's last-run date | Done | S5 |
|  | P118 | jobfluent: Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | P492 | jobfluent: Jobs older than the last run are read on every run | Done |  |
| S18.23 | P398 | jobfluent: Its searches have no time limit | Done | S18 |
|  | P121 | jobfluent: Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P495 | jobfluent: The card's pay text is not kept in the raw data | Done |  |
|  | P120 | jobfluent: Does not respect the site's rate limit | Done | S8 |
| S12.2 | P473 | jobfluent: A config read has a fallback written in the code | Done | S12.0 |
| S2.6 | P454 | tecnoempleo: Not checked whether its jobs' language is detected | Done | S2 |
|  | F7.15 | tecnoempleo: no countries, market, languages or limits | Done | F7.1 |
|  | P241 | tecnoempleo: Does not use the profile's keywords | Done |  |
|  | P245 | tecnoempleo: Hides errors: the profile gets fewer jobs without being told | Done |  |
|  | P242 | tecnoempleo: Does not read every page of the profile's searches | Done |  |
| S4.C7 | P243 | tecnoempleo: Does not use the profile's last-run date | Done | S5 |
|  | P244 | tecnoempleo (1 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.48 | P423 | tecnoempleo: Its searches have no time limit | Done | S18 |
|  | P247 | tecnoempleo: Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P246 | tecnoempleo: Does not respect the site's rate limit | Done | S8 |
| S12.3 | P474 | tecnoempleo: A config read has a fallback written in the code | Done | S12.0 |
|  | P490 | tecnoempleo: A remote job's city is lost | Done |  |
|  | P491 | tecnoempleo: "and other places" is dropped, a job is judged by its first place only | Done |  |
|  | P497 | tecnoempleo: Keeps the card's date when the job page has a later one | Done |  |
|  | P500 | tecnoempleo: A job listed under the country alone is saved in "Spain", written in the code, with no date or salary | Done |  |
| S2.7 | P455 | indeed_es: Not checked whether its jobs' language is detected | Done | S2 |
| S12.6 | P498 | indeed_es: A config read has a fallback written in the code | Done | S12.0 |
|  | P496 | indeed_es: A job from another country's Indeed site is saved as Spanish when its language is not detected | Done | P446 |
|  | P501 | indeed_es: A job Indeed gives no place is placed in Spain, whichever Indeed site it was found on | Done |  |
|  | P092 | indeed_es: Does not use the profile's keywords | Done |  |
|  | P093 | indeed_es: Does not use the profile's places | Done |  |
|  | P312 | indeed_es: Does not say when it stops at the page limit | Done |  |
|  | P313 | indeed_es: Not checked | Done |  |
|  | P447 | indeed_es: Saves an older date than the job page shows | Done |  |
|  | P328 | indeed_es: Sends "Barcelona, Spain" to the site instead of the city | Done | F5 |
|  | P446 | indeed_es: Remote jobs on other Indeed country sites are not searched | Done |  |
|  | P448 | indeed_es: Its docstring says Indeed's remote filter cannot be used | Done |  |
|  | P094 | indeed_es: Caps the results of the profile's searches | Done |  |
| S4.B3 | P095 | indeed_es: Does not use the profile's last-run date | Done | S5 |
|  | P096 | indeed_es (1 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.19 | P394 | indeed_es: Its searches have no time limit | Done | S18 |
|  | P098 | indeed_es: Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P511 | indeed_es: Turns a pay that is not yearly into a yearly amount with its own copy | Done |  |
|  | P097 | indeed_es: Does not respect the site's rate limit | Done | S8 |
|  | P505 | indeed_es: The proof of its languages is not found | Done |  |
| S2.8 | P456 | remote_es_list: Not checked whether its jobs' language is detected | Done | S2 |
|  | F7.16 | remote_es_list: no countries, market, languages or limits | Done | F7.1 |
|  | P201 | remote_es_list: Does not use the profile's keywords | Done |  |
|  | P443 | remote_es_list: The site's search finds different jobs for "Manager" and "manager" | Done |  |
|  | P434 | remote_es_list: Every job is saved in Spain, with a date worked out from "x ago" | Done |  |
|  | P444 | remote_es_list: The salary is not saved | Done |  |
|  | P502 | reed, dynamite_jobs, jobup_ch: Each sorts a pay into the salary fields or a tag with its own copy | Done |  |
|  | P203 | remote_es_list: Hides errors: the profile gets fewer jobs without being told | Done |  |
|  | P202 | remote_es_list: Does not read every page of the profile's searches | Done |  |
| S4.D12 | P303 | remote_es_list: Does not use the profile's last-run date | Done | S5 |
|  | P445 | remote_es_list: A job whose page no longer exists is saved | Done |  |
|  | P512 | shared (no plugin), `places.py`; `remote_es_list`: A remote job whose place is a village in another country is kept | Done |  |
| S18.40 | P415 | remote_es_list: Its searches have no time limit | Done | S18 |
|  | P205 | remote_es_list: Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P204 | remote_es_list: Does not respect the site's rate limit | Done | S8 |
| S12.4 | P475 | remote_es_list: A config read has a fallback written in the code | Done | S12.0 |
|  | P530 | remote_es_list: A job's saved text is other jobs' listings, with its own ad cut to one sentence | Done |  |
| S2.9 | P457 | recruitee: Not checked whether its jobs' language is detected | Done | S2 |
|  | F7.17 | recruitee: no countries, market, languages or limits | Done | F7.1 |
|  | P193 | recruitee (2 fixes): Hides errors: the profile gets fewer jobs without being told | Done |  |
| S4.E5 | P302 | recruitee: Never marks its fetch complete | Done | S5 |
|  | P192 | recruitee (2 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | P513 | shared (no plugin), `places.py`; `recruitee`: A job offered in several places is read as one place | Done |  |
|  | P514 | shared (no plugin), `places.py`: A country written otherwise than the place data's names is not recognised | Done |  |
|  | P515 | shared (no plugin), `places.py`: The word "Remote" alone is read as a place | Done |  |
|  | P517 | shared (no plugin), `places.py`: A country whose name holds "and" is not recognised | Done |  |
|  | P520 | shared (no plugin), `places.py`: A country written as a common abbreviation ("UAE", "KSA") is not recognised | Done |  |
| S18.38 | P413 | recruitee: Its searches have no time limit | Done | S18 |
|  | P503 | recruitee: Its job list needs a company's token from 10 February 2027 | Done |  |
|  | P504 | recruitee: Saves the day the ad was created, not the day it was published | Done |  |
|  | P516 | recruitee: A monthly salary is saved as a yearly one | Done |  |
| S2.10 | P458 | ashby: Not checked whether its jobs' language is detected | Done | S2 |
| S3.10 | P350 | ashby: Not checked whether the location of a remote job means where the person must live | Done | S3, S41 |
|  | P022 | ashby (2 fixes): Hides errors: the profile gets fewer jobs without being told | Done |  |
| S4.E1 | P280 | ashby: Never marks its fetch complete | Done | S5 |
|  | P021 | ashby (2 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.6 | P381 | ashby: Its searches have no time limit | Done | S18 |
|  | P023 | ashby: Does not respect the site's rate limit | Done | S8 |
|  | P510 | ashby: A remote job listed only in towns of other countries is kept | Done | S41 |
|  | P531 | ashby: A job whose ad says hybrid is saved remote | Done |  |
| S2.11 | P459 | workable: Not checked whether its jobs' language is detected | Done | S2 |
|  | F7.18 | workable: no countries, market, languages or limits | Done | F7.1 |
|  | P332 | workable: Sends "Barcelona, Spain" to the site instead of the city | Done | F5 |
| S3.2 | P342 | workable: Not checked whether the location of a remote job means where the person must live | Done | S3, S41 |
|  | P272 | workable (2 fixes): Hides errors: the profile gets fewer jobs without being told | Done |  |
| S4.C11 | P270 | workable: Does not use the profile's last-run date | Done | S5 |
|  | P271 | workable (2 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.53 | P428 | workable: Its searches have no time limit | Done | S18 |
|  | P273 | workable: Does not respect the site's rate limit | Done | S8 |
| S2.12 | P460 | greenhouse: Not checked whether its jobs' language is detected | Done | S2 |
| S3.6 | P346 | greenhouse: Not checked whether the location of a remote job means where the person must live | Done | S3, S41 |
|  | P076 | greenhouse (3 fixes): Hides errors: the profile gets fewer jobs without being told | Done |  |
| S4.E2 | P287 | greenhouse: Never marks its fetch complete | Done | S5 |
|  | P075 | greenhouse (3 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.16 | P391 | greenhouse: Its searches have no time limit | Done | S18 |
|  | P078 | greenhouse (3 fixes): Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P077 | greenhouse: Does not respect the site's rate limit | Done | S8 |
|  | P521 | greenhouse: Remote.com's board (token `remotecom`) answers 404 live; its jobs are gone from every run | Done |  |
| S2.13 | P461 | lever: Not checked whether its jobs' language is detected | Done | S2 |
|  | F7.19 | lever: no countries, market, languages or limits | Done | F7.1 |
| S3.14 | P354 | lever: Not checked whether the location of a remote job means where the person must live | Done | S3, S41 |
|  | P160 | lever (3 fixes): Hides errors: the profile gets fewer jobs without being told | Done |  |
|  | P522 | lever: Ledger's board (token `ledger`) answers 404 live; its jobs are gone from every run | Done |  |
|  | P523 | shared (no plugin), `places.py`; lever (agicap): A flag emoji glued to a place name blocks its country code from being read | Done |  |
| S4.E3 | P296 | lever: Never marks its fetch complete | Done | S5 |
|  | P159 | lever (3 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | P524 | lever: A job offered in several places joined by comma, not ";", is kept though none is near the profile | Done |  |
|  | P525 | lever: A job's own country code, appended once to several joined places, lands on the last one only and can make the whole location unresolvable | Done |  |
| S18.32 | P407 | lever: Its searches have no time limit | Done | S18 |
|  | P162 | lever (3 fixes): Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P161 | lever: Does not respect the site's rate limit | Done | S8 |
| S2.14 | P462 | smartrecruiters: Not checked whether its jobs' language is detected | Done | S2 |
|  | F7.20 | smartrecruiters: no countries, market, languages or limits | Done | F7.1 |
|  | P519 | smartrecruiters: The job's own data is not kept in the raw data | Done |  |
|  | P219 | smartrecruiters (6 fixes): Does not use the profile's keywords | Done |  |
|  | P224 | smartrecruiters (6 fixes): Hides errors: the profile gets fewer jobs without being told | Done |  |
|  | P221 | smartrecruiters (6 fixes): Caps the results of the profile's searches | Done |  |
|  | P220 | smartrecruiters (6 fixes): Does not read every page of the profile's searches | Done |  |
| S4.E19 | P441 | smartrecruiters: Never marks its fetch complete | Done | S5, P220, P224 |
|  | P223 | smartrecruiters (6 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.44 | P419 | smartrecruiters: Its searches have no time limit | Done | S18 |
|  | P226 | smartrecruiters (6 fixes): Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P225 | smartrecruiters: Does not respect the site's rate limit | Done | S8 |
| S2.15 | P463 | dailyremote: Not checked whether its jobs' language is detected | Done | S2 |
|  | P032 | dailyremote (5 fixes): Does not use the profile's keywords | Done |  |
| S3.3 | P343 | dailyremote: Not checked whether the location of a remote job means where the person must live | Done | S3 |
|  | P035 | dailyremote (5 fixes): Hides errors: the profile gets fewer jobs without being told | Done |  |
|  | P033 | dailyremote (5 fixes): Does not read every page of the profile's searches | Done |  |
| S4.D6 | P283 | dailyremote: Does not use the profile's last-run date | Done | S5 |
|  | P034 | dailyremote (5 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.9 | P384 | dailyremote: Its searches have no time limit | Done | S18 |
|  | P037 | dailyremote (5 fixes): Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P036 | dailyremote: Does not respect the site's rate limit | Done | S8 |
|  | P480 | dailyremote: Does not read the job card's summary | Done |  |
| S12.5 | P476 | dailyremote: A config read has a fallback written in the code | Done | S12.0 |
| S2.16 | P464 | wellfound: Not checked whether its jobs' language is detected | Done | S2 |
|  | F7.21 | wellfound: no countries, market, languages or limits | Done | F7.1 |
|  | P262 | wellfound (5 fixes): Does not use the profile's places | Done |  |
|  | P261 | wellfound (5 fixes): Does not use the profile's keywords | Done |  |
| S3.5 | P345 | wellfound: Not checked whether the location of a remote job means where the person must live | Done | S3, S41 |
|  | P264 | wellfound (5 fixes): Hides errors: the profile gets fewer jobs without being told | Done |  |
| S4.D14 | P310 | wellfound: Does not use the profile's last-run date | Done | S5 |
|  | P263 | wellfound (5 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.51 | P426 | wellfound: Its searches have no time limit | Done | S18 |
|  | P325 | wellfound (5 fixes): Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P265 | wellfound: Does not respect the site's rate limit | Done | S8 |
| S9.2 | P470 | wellfound: A wait is written in the code | Done |  |
| S2.17 | P465 | weworkremotely: Not checked whether its jobs' language is detected | Done | S2 |
|  | F7.22 | weworkremotely: no countries, market, languages or limits | Done | F7.1 |
|  | P266 | weworkremotely (4 fixes): Does not use the profile's keywords | Done |  |
| S3.23 | P363 | weworkremotely: Not checked whether the location of a remote job means where the person must live | Done | S3, S41 |
|  | P267 | weworkremotely (4 fixes): Does not read every page of the profile's searches | Done |  |
| S4.C5 | P268 | weworkremotely: Does not use the profile's last-run date | Done | S5 |
|  | P269 | weworkremotely (4 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.52 | P427 | weworkremotely: Its searches have no time limit | Done | S18 |
|  | P326 | weworkremotely (4 fixes): Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
| S2.18 | P466 | dynamite_jobs: Not checked whether its jobs' language is detected | Done | S2 |
| S3.4 | P344 | dynamite_jobs: Not checked whether the location of a remote job means where the person must live | Done | S3 |
|  | P039 | dynamite_jobs (3 fixes): Hides errors: the profile gets fewer jobs without being told | Done |  |
| S4.D10 | P284 | dynamite_jobs: Does not use the profile's last-run date | Done | S5 |
|  | P038 | dynamite_jobs (3 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.10 | P385 | dynamite_jobs: Its searches have no time limit | Done | S18 |
|  | P321 | dynamite_jobs (3 fixes): Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | P040 | dynamite_jobs: Does not respect the site's rate limit | Done | S8 |
| S9.3 | P471 | dynamite_jobs: A wait is written in the code | Done |  |
| S13.2 | P478 | dynamite_jobs: A site maximum is written in the code | Done |  |
| S14.1 | P479 | dynamite_jobs: A limit is written in the code | Done |  |
|  | P526 | dynamite_jobs: Its search request answers 403 Forbidden every run | Done |  |
| S2.19 | P467 | jobgether: Not checked whether its jobs' language is detected | Done | S2 |
|  | P122 | jobgether (2 fixes): Does not use the profile's keywords | Done |  |
|  | P527 | jobgether: A title with a dash or accent is corrupted in the saved card | Done |  |
| S2.20 | P468 | remotive: Not checked whether its jobs' language is detected | Done | S2 |
|  | F7.23 | remotive: no countries, market, languages or limits | Done | F7.1 |
|  | S10 | shared (no plugin), `config/`: One personal file, `config/config.yaml`, holds profiles, keys and technical settings; 4 of its 5 technical settings (`timeouts.*`, `cache.*`) are read by nothing; each laptop has its own copy | Done |  |
|  | S7 | shared (no plugin): The timeouts in config.yaml (`timeouts.api_seconds`) are read by nothing; the code reads another key name | Done | S10 |
|  | S5 | shared (no plugin): Plugins stop at the page limit without saying so | Done |  |
|  | S3 | shared (no plugin): Remote jobs limited to other countries are kept: ~2,000 for SG ("US only", "Canada"…) | Done | F5 |
|  | S18 | shared (no plugin), `run_jobs.py`: A source's process is killed after 900 s, whatever searches it has left | Done |  |
|  | S4 | shared (no plugin): Only one plugin asks for jobs since the last run; there is no one-month default for a first run | Done |  |
|  | P536 | shared (no plugin): The run's date line is printed twice when a plugin asks for both the day and the window | Done |  |
|  | P537 | infojobs_api: The Apify key is printed in a failed keyword's error | Done |  |
|  | P538 | shared (no plugin): A search whose time runs out during the wait between two requests is reported as failed, not stopped | Done |  |
| S4.0 | S4.0 | shared (no plugin): No shared helper: `since_date` is a bare attribute, no first-run default, no way to turn the date into days or the site's fixed choices | Done |  |
| S4.A1 | P222 | smartrecruiters: Does not use the profile's last-run date | Done | S5 |
| S4.A2 | P276 | working_nomads: Does not use the profile's last-run date | Done | S5 |
| S4.E8 | P306 | remotive: Never marks its fetch complete | Done | S5; do last (quota or cost) |
| F5 | F5 | base.py (keep filter), profile: Places near a city are a list typed by hand (`nearby_locations`); a town not on the list is dropped | Done |  |
|  | P329 | careerjet: Sends "Barcelona, Spain" to the site instead of the city | Done | F5 |
|  | S1 | shared (no plugin): Hybrid jobs are kept anywhere for a profile without `nearby_locations` (e.g. Swiss hybrid jobs for SG) | Done | F5 |
|  | S43 | shared (no plugin): A remote job saying "must live in Germany" is kept | Done | S3 |
|  | S45 | shared (no plugin): A remote job limited to other countries is kept when its title names a region holding the profile's country ("(EMEA)") | Done |  |
|  | S50 | shared (no plugin): A remote job saying "You must live in the United States" in its description is kept | Done | S43 |
|  | S51 | shared (no plugin): No profile says which other countries the person may work for (SG: a US work permit) | Done | S50 |
| S3.1 | P341 | linkedin: Not checked whether the location of a remote job means where the person must live | Done | S3 |
|  | S11 | shared (no plugin): The keep filter keeps every remote job without looking at the profile (`BaseSource._matches_profile`: a remote job is kept first) | Done | D76 |
|  | S16 | shared (`work_mode.py`): Hybrid jobs are marked remote, and some hybrid jobs are marked on-site | Done |  |
|  | S35 | shared (`work_mode.py`): "Remoto" or "Remota" in a title is not read as remote | Done |  |
|  | S33 | shared (`base.py`): What the job page says never drops a job | Done |  |
|  | P125 | jobicy (4 fixes): Does not use the profile's keywords | Done |  |
|  | P126 | jobicy (4 fixes): Caps the results of the profile's searches | Done |  |
|  | P127 | jobicy (4 fixes): The site ignores what the plugin asks for the profile | Done |  |
|  | P274 | working_nomads (3 fixes): Does not use the profile's keywords | Done |  |
|  | P275 | working_nomads (3 fixes): Does not read every page of the profile's searches | Done |  |
|  | P079 | hellowork (5 fixes): Does not use the profile's keywords | Done |  |
|  | P080 | hellowork (5 fixes): Does not read every page of the profile's searches | Done |  |
|  | P083 | hellowork (5 fixes): Hides errors: the profile gets fewer jobs without being told | Done |  |
|  | P099 | indeed_fr (5 fixes): Does not use the profile's keywords | Done |  |
|  | P168 | linkedin (6 fixes): Does not decide by the profile's work mode and country | Done | S1/S3 |
|  | P170 | linkedin (6 fixes): Uses its own copy instead of the shared code | Done |  |
|  | P066 | glassdoor (7 fixes): Does not use the profile's keywords | Done |  |
|  | P317 | jobgether: Not checked | Done |  |
|  | P333 | linkedin: Searches only "product manager" remote jobs, one page, whatever the profile | Done |  |
| S5.1 | P327 | linkedin: Does not say when it stops at the page limit | Done | S5, P333 |
|  | F7.1 | `config/sources.yaml`, `base.py`, `scripts/`: No list of sources; waits per site in `rate_limits`; nothing checks a fact against its site | Done |  |
|  | F7.2 | `linkedin`, `indeed_es`, `indeed_fr`, `jobs_ch`, `jobup_ch`: no countries, market, languages or limits | Done | F7.1 |
|  | F7.3 | `adzuna`, `ageelink`, `apec_fr`, `arbeitnow`, `ashby`: no countries, market, languages or limits | Done | F7.1 |
|  | F7.4 | `careerjet`, `collective_work`, `dailyremote`, `dynamite_jobs`, `findwork`: no countries, market, languages or limits | Done | F7.1 |
|  | F7.5 | `fourday_week`, `france_travail`, `germantechjobs_de`, `glassdoor`, `greenhouse`: no countries, market, languages or limits | Done | F7.1 |
|  | F7.6 | `hellowork`, `himalayas`, `infojobs_api`, `job_room_swiss`, `jobfluent`: no countries, market, languages or limits | Done | F7.1 |
|  | F7.7 | `jobgether`, `jobicy`, `jobspresso`, `kairosds`, `landing_jobs`: no countries, market, languages or limits | Done | F7.1 |
|  | S19 | shared (no plugin), `base.py`, `run_jobs.py`: A source's jobs are saved only once it has finished; a killed or crashed source loses them all | Done | S18 |
|  | S21 | shared (no plugin), `base.py`, `places.py`: An on-site or hybrid job whose location is a country, a region or an area name is kept wherever it is | Done |  |
| S18.1 | P375 | linkedin: Its searches have no time limit | Done | S18 |
| S18.54 | P429 | working_nomads: Its searches have no time limit | Done | S18 |
| S18.55 | S20 | shared (no plugin), `run_jobs.py`: A source's process is still killed after 900 s | Done |  |
| S19.1 | P376 | linkedin: A killed or crashed fetch loses every LinkedIn job | Done | S19 |
|  | P339 | linkedin: Remote jobs listed in other countries are never searched | Done | P335, S18.1 |
|  | P340 | linkedin: One keyword takes about 7 to 9 minutes | Done |  |
|  | P437 | collective_work: The card's place, work mode and day rate are lost | Done |  |
|  | P438 | germantechjobs_de, swissdevjobs_ch: The job cards are no longer found; title, company, place and salary are lost | Done |  |
|  | S26 | shared (no plugin), `base.py`: With `max_jobs_per_source`, every job of an ended search gets its job page loaded, not only the jobs kept | Done |  |
|  | S28 | shared (no plugin), `base.py`, `dates.py`: A plugin that needs more than the description from a job page has to load it itself | Done |  |
|  | S8 | shared (no plugin): There is no list of site rate limits; each plugin sets its own wait or none | Done |  |
|  | P169 | linkedin: Does not respect the site's rate limit | Done | S8 |
|  | P335 | linkedin: No remote search: remote jobs listed under another city or country are never found | Done | P333, P169, S16 |
|  | P311 | adzuna: Not checked | Done |  |
| S12.7 | P499 | adzuna: A config read has a fallback written in the code | Done | S12.0; do last (quota or cost) |
|  | P001 | adzuna: Does not use the profile's places | Done |  |
| S3.17 | P357 | adzuna: Not checked whether the location of a remote job means where the person must live | Done | S3, S41 |
|  | P005 | adzuna: Hides errors: the profile gets fewer jobs without being told | Done |  |
|  | P002 | adzuna: Does not read every page of the profile's searches | Done |  |
| S4.B1 | P003 | adzuna: Does not use the profile's last-run date | Done | S5; do last (quota or cost) |
|  | P004 | adzuna: Does not decide by the profile's work mode and country | Done | S1/S3 |
| S18.2 | P377 | adzuna: Its searches have no time limit | Done | S18 |
|  | P006 | adzuna: Does not respect the site's rate limit | Done | S8 |
|  | L1 | adzuna: Adzuna: only 5 keywords, each searched in each city of the profile and with each remote word in each country of its reach that has an Adzuna edition, 2 pages each, per run; the monthly quota allows ~80 calls a day, shared by every profile | Done |  |
|  | P330 | infojobs_api: Sends "Barcelona, Spain" to the site instead of the city | Done | F5 |
|  | P107 | infojobs_api: Hides errors: the profile gets fewer jobs without being told | Done |  |
| S4.C1 | P289 | infojobs_api: Reads the last-run date its own way | Done | S5; do last (quota or cost) |
| S18.21 | P396 | infojobs_api: Its searches have no time limit | Done | S18 |
|  | P106 | infojobs_api: Does not use the profile's places | Done |  |
|  | L2 | infojobs_api: Apify (InfoJobs): only 3 keywords; spend per job not measured reliably | Done |  |
|  | P541 | run_jobs.py: A source that ends with 0 jobs and every search not fetched (ERR) stores no spend | Done |  |
|  | P316 | infojobs_api: Not checked | Done |  |
|  | P540 | infojobs_api: A search Apify could not complete counts as a search with no job | Done |  |
|  | P532 | adzuna: The remote words are the same for every profile, whatever its languages | Done |  |
|  | P338 | infojobs_api: Does not respect the site's rate limit | Done | S8 |
|  | P533 | adzuna: Its calls are counted per database: test runs' calls are missing from the production count | Done |  |
|  | V1 | Setup: no account, backlog, requirements or skill for the web version; daily searches per profile not counted | Done |  |
|  | V1.1 | Requirements §6 and backlog: none for the web version | Done |  |
|  | V1.3 | `build-item` skill: no skill reads a `V` line | Done | V1.1 |
|  | V1.4 | `make_backlog_html.py`: shows `/fix-item` on the `V` cards | Done | V1.3 |
|  | V1.5 | Search count: searches per profile and day, and their length, not known | Done |  |
|  | V1.6 | Convex account: none | Done |  |
|  | V1.7 | Vercel account: none | Done |  |
|  | V1.8 | `config/secrets*.yaml`: no place for the Convex keys | Done | V1.6 |
|  | V2 | Data model: tables only in `src/db.py` (SQLite); no person or login | Done | V1 |
|  | V2.1 | Convex in the repo: no `package.json` or `convex/` folder | Done | V1.8 |
|  | V2.2 | `testing.md`: no rule for TypeScript (Convex) | Done | V2.1 |
|  | V2.3 | Job tables: only in `src/db.py` | Done | V2.2 |
|  | V2.4 | Profiles: no table | Done | V2.3 |
|  | V2.6 | Convex AI files: `guidelines.md` out of date | Done | V2.1 |
|  | V2.7 | Convex AI files: `guidelines.md` "modified locally" (CRLF line endings) | Done | V2.6 |
|  | V2.5 | Login and people: none | Done | V2.4 |
|  | V3 | History migration: history only in `data/scout.db` | Done | V2 |
|  | V3.1 | Export: `data/scout.db` in no form Convex imports | Done | V2 |
|  | V3.2 | Count in Convex: no job count per profile | Done | V2 |
|  | V3.3 | Import: JSONL files not loaded, counts not compared | Done | V3.1, V3.2 |
|  | V3.4 | Live run on dev: real history never loaded | Done | V3.3 |
|  | V4 | `scripts/daily.py`: writes to `data/scout.db`, dumps and commits it; laptops synced through git | Done | V3 |
|  | V4.1 | Python → Convex: no script can call a Convex function | Done | V3 |
|  | V4.2 | Jobs in Convex: no function adds or refreshes jobs | Done | V3 |
|  | V4.3 | Run state in Convex: no read or write of `source_runs`, `api_quota_usage`, `spend_log` | Done | V3 |
|  | V4.4 | Send jobs: today's jobs go only to `data/scout.db` | Done | V4.1, V4.2 |
|  | V4.5 | `run_jobs.py`: last complete date, Adzuna calls and spend only in `data/scout.db` | Done | V4.1, V4.3 |
|  | V4.6 | `daily.py` and `pre_push_check.py`: sync check, dump and data commit still run | Done | V4.4, V4.5 |
|  | V4.8 | `SG_test`: nothing stops a source at 5 jobs | Done |  |
|  | V4.9 | `himalayas`, `remotive`, `weworkremotely`: fetch every page whatever `max_jobs_per_source` | Done | V4.8 |
|  | V4.7 | Live run on dev: a daily run never wrote to Convex | Done | V4.6, V4.8, V4.9 |
|  | V10 | 44 in-scope sources fetch every page on `SG_test`; nothing records which sources were tested | Done | V4.8 |
|  | V10.1 | `ashby`, `greenhouse`, `lever`, `personio`: fetch every page whatever `max_jobs_per_source` | Done | V4.8 |
|  | V10.2 | `recruitee`, `smartrecruiters`, `teamtailor`, `workable`: fetch every page whatever `max_jobs_per_source` | Done | V4.8 |
|  | V10.3 | `wellfound`: fetches every page whatever `max_jobs_per_source` | Done | V4.8 |
|  | V10.4 | `ageelink`, `arbeitnow`, `dailyremote`, `dynamite_jobs`: fetch every page whatever `max_jobs_per_source` | Done | V4.8 |
|  | V10.5 | `findwork`, `france_travail`, `glassdoor`, `hellowork`, `job_room_swiss`: fetch every page whatever `max_jobs_per_source` | Done | V4.8 |
|  | V10.6 | `jobfluent`, `jobgether`, `jobicy`, `jobspresso`, `jobs_ch`, `jobup_ch`: fetch every page whatever `max_jobs_per_source` | Done | V4.8 |
|  | V10.7 | `kairosds`, `landing_jobs`, `manfred`, `nodesk`, `pagepersonnel_fr`: fetch every page whatever `max_jobs_per_source` | Done | V4.8 |
|  | V10.8 | `paradigma_digital`, `reed`, `remote_es_list`, `remotefr`, `remoteok`: fetch every page whatever `max_jobs_per_source` | Done | V4.8 |
|  | V10.9 | `talent_com_fr`, `tecnoempleo`, `themuse`, `usajobs`, `working_nomads`: fetch every page whatever `max_jobs_per_source` | Done | V4.8 |
|  | V10.10 | Test rotation: each test names its source; nothing records which sources returned a job | Done | V4.9 |
|  | V10.11 | `collective_work`, `germantechjobs_de`, `lennys_jobs`, `swissdevjobs_ch`: one list page; no live check on `SG_test` | Done | V4.8 |
|  | V11 | Requirements §6: Convex as the only database, history moved, fetch on Vercel; Turso, GitHub Actions, empty start and `colombiana` first not written | Done |  |
|  | V12 | Turso database: no account, no tables | Done | V11 |
|  | V13 | Search: today's jobs and run state go to Convex (`send_jobs_to_convex.py`, `src/convex_db.py`), not to Turso; nothing names the Turso database a run uses | Done | V12 |
|  | V17 | Test rotation: passes saved in Convex; Turso has no table for them | Done | V13 |
|  | V18 | `data/scout.db`: still written each day and read by scripts and the viewer | Done | V13, V17 |
|  | V19 | Convex: job and run-state functions no script calls | Done | V17 |
|  | V20 | `send_jobs_to_turso.py`: one job at a time, 0.6 s per job | Done | V13 |
|  | V24 | `testing.md`: no rule for the TypeScript of the site (`site/`) | Done | V2.2 |
|  | V25 | Second laptop: code, packages and keys from before the move to Turso | Done | V18 |
|  | V15 | Login and people: only in Convex Auth; none for a site reading Turso | Done | V12, V24 |
|  | V18.1 | `run_jobs.py`: run state still written to `data/scout.db`, read from it when Turso fails | Done | V13, V17 |
|  | V18.2 | `query_jobs.py`, `set_job_stage.py`, `generate_viewer.py`, `quota_status.py`: read `data/scout.db` | Done | V18.1 |
|  | V18.3 | `daily.py`: still loads jobs into `data/scout.db` (`build_jobs_db.py`) | Done | V18.2 |
|  | V18.4 | Dump, restore, sync: still run on every commit and push | Done | V18.3 |
|  | V18.5 | `src/db.py`: still opens `data/scout.db`; `migrate_to_convex.py` reads it | Done | V18.4 |
|  | V18.6 | `/fix-item`, `/run-error`, requirements §1.1: still name `data/scout.db`; `CLAUDE.md` names the database dump | Done | V18.5 |
|  | V5 | Site, read: jobs seen only in the HTML viewer built on the laptop | Done | V13, V15 |
|  | V26 | Second laptop: code, packages and keys from before the site's sign-in | Done | V5.1 |
|  | V27 | Site on the laptop: its keys in `site/.env.local`, a copy of `config/secrets.yaml` | Done | V26 |
|  | V28 | Site build: `next build` stops when the site's keys are missing | Done | V5.2 |
|  | V29 | Vercel: a second project `scout` fails on every push | Done | V5.2 |
|  | V30 | Turso: no index on the jobs' `profile`; each read of one profile's jobs scans every job | Done | V5.3 |
|  | V31 | Site: each visit sends every job's description | Done | V5.4 |
|  | V32 | Site build: a laptop build traces `config/secrets.yaml` | Done | V5.4 |
|  | V33 | Vercel: the jobs page and its server calls checked only on the laptop | Done | V31 |
|  | V34 | Vercel, phone: the jobs page loads in about 10 seconds; the older-jobs checkbox takes about 4 seconds | Done | V33 |
|  | V35 | Site, phone: the jobs page's texts are 11–13 px | Done | V33 |
|  | V34.1 | Vercel, phone: the time of each part of the jobs page's load is not measured | Done | V33 |
|  | V34.2 | Vercel: the site's server runs in Washington (`iad1`), its Turso database in Frankfurt | Done | V34.1 |
|  | V34.3 | Site: each load of the jobs page reads the session 3 times | Done | V34.1 |
|  | V34.4 | Site: each load of the jobs page reads every job's description (2.4 MB) | Done | V34.1 |
|  | V5.1 | Site: no page and no sign-in; its packages in the root `package.json` | Done | V15 |
|  | V5.2 | Vercel: the site runs nowhere | Done | V5.1 |
|  | V5.3 | Site: no server function reads a profile's jobs | Done | V5.1 |
|  | V5.4 | Site: no jobs page; jobs seen only in `viewer/template.html` | Done | V5.3 |
|  | V5.5 | Site: no profile switch for the admin | Done | V5.4, V5.6 |
|  | V5.6 | Turso prod: no admin login; nothing adds the first admin | Done | V5.2 |
|  | V6 | Site, actions: stage set with `set_job_stage.py`, run result only in the terminal | Done | V5 |
|  | V6.1 | Site: a job's stage set only with `set_job_stage.py` on the laptop | Done | V5 |
|  | V6.2 | Site: a run's result per source only in the terminal | Done | V5 |
|  | V21 | Sources: no on/off switch per source; a profile runs every source or its own list | Done |  |
|  | V16 | Sources with open backlog items: enabled | Done | V21 |
|  | V22 | Sources: an enabled source runs for a profile whatever its languages and countries | Done | V21 |
|  | V14 | Fetch on GitHub Actions: the fetch runs only on the laptop; no daily or manual run without it | Done | V13, V16 |
|  | V8.1 | Convex still in the repo | Done |  |
|  | V36 | Daily run on GitHub Actions: scheduled at 06:00 UTC, started between 15:19 and 18:51 UTC | Done | V14 |
|  | V39 | Site: a run on demand starts only from GitHub, by its admin | Done | V36.2 |
|  | V8 | Cleanup: old scripts and files still there | Done | V6, V14 |
|  | V36.1 | GitHub `schedule`: at 06:00 UTC, and fetches whatever ran earlier that day | Done | V14 |
|  | V36.2 | Daily run: only GitHub's `schedule` starts it, hours late or dropped | Done | V36.3 |
|  | V36.3 | Daily run: an automatic start skips the fetch when that day's run succeeded or is running | Done | V36.1 |
|  | V36.4 | Daily run: GitHub's `schedule` starts 6–20 hours late most days | Done | V36.2 |
|  | V37.1 | Work modes: the jobs page has its own rules, other than the fetch's, and can show several per job | Done | V34.4 |
|  | V37.2 | Work modes: vague remote words are read as hybrid, not as "Not clear" | Done | V37.1 |
|  | V37.3 | Work modes: a loose remote flag alone, on the enabled sources, is shown as Remote, not as "Not clear" | Done | V37.2 |
|  | V37.4 | Work modes: a loose remote flag alone, on the sources not enabled, is shown as Remote, not as "Not clear" | Done | V37.3 |
|  | V37.5 | Work modes: "on-site" about a customer visit or an event is read as an on-site job | Done | V37.3 |
|  | V37.6 | Work modes: Lever's work type hybrid is not used, a hybrid job with "Remote" in its location is remote | Done | V37.3 |
|  | V37.7 | Work modes: SmartRecruiters's hybrid flag is shown as Remote | Done | V37.4 |
|  | V37.8 | Work modes: Adzuna's word "remote" anywhere in the ad is shown as Remote | Done | V37.4 |
|  | V37.16 | Work modes: InfoJobs's loose remote values are shown as Remote | Done | V37.4 |
|  | V37.17 | Work modes: InfoJobs's hybrid setting is not used, a hybrid job is not shown as Hybrid | Done | V37.4 |
|  | D111 | `docs/backlog/index.md`, `scripts/make_backlog_html.py`, `tests/test_docs_consistency.py`, `tests/test_pre_push_check.py`, `.claude/skills/fix-item/SKILL.md`, `.claude/skills/build-item/SKILL.md`, `.claude/skills/add-source/SKILL.md`, `.claude/skills/run-error/SKILL.md`, `.claude/settings.json`: Four backlogs (`backlog`, `backlog-docs`, `backlog-tooling`, `backlog-vercel`), each with its own phases, `MVP Version 2.0` section and page | Done |  |
|  | D111.1 | `docs/backlog/index.md`: Four sections marked `<!-- <name> -->`, each with its own header, phases and `MVP Version 2.0` section | Done |  |
|  | D111.2 | `scripts/make_backlog_html.py`: `make_backlog_html.py <name>` builds one page per backlog | Done | D111.1 |
|  | D111.3 | `tests/test_docs_consistency.py`, `tests/test_pre_push_check.py`: The tests read each backlog by its `<!-- <name> -->` line | Done | D111.2 |
|  | D111.4 | `.claude/skills/fix-item/SKILL.md`, `.claude/skills/build-item/SKILL.md`, `.claude/skills/add-source/SKILL.md`, `.claude/skills/run-error/SKILL.md`, `.claude/settings.json`: The skills find an item's backlog by its `<!-- <name> -->` line and rebuild `make_backlog_html.py <name>` | Done | D111.1 |
|  | P534 | quota_status.py: Stops on a Windows console when it prints the warning sign | Done |  |
|  | P007 | adzuna: Uses its own copy instead of the shared code | Done | S1, S2, S3, S4.0, S5 |
|  | S52 | shared (no plugin): The prod database has no `keyword_searches` table, so a run on prod ends Adzuna in ERR | Done |  |
|  | D55 | `CLAUDE.md`, `docs/requirements.md`: Rule 16 "print it clearly and continue" repeats R10 "prints a clear line and ends `ERR` / `SUSPECT`" | Replaced by D62 |  |
|  | D52 | `CLAUDE.md`: Rule 10 "A new setting goes in `config/settings.yaml`; a new secret also in `config/secrets.example.yaml`" repeats the "Where things are" rows for `config/settings.yaml` and `config/secrets.yaml` | Replaced by D62 |  |
|  | D24 | `docs/requirements.md`: R11 (shared rate-limit list) and R13 read as existing | Replaced by D46 |  |
|  | D42 | `CLAUDE.md`, `.claude/rules/testing.md`: 42 written rules (16 `CLAUDE.md`, 9 `testing.md`, 15 `requirements.md`); the checked ones are also in prose | Not needed: D62 moves the checked rules out of `CLAUDE.md` | D30–D41, D22, D23 |
|  | D26 | `CLAUDE.md`: Not checked | Not needed: no test for a doc file |  |
|  | D25 | `CLAUDE.md`: 2.8 KB, no limit | Not needed: no test for a doc file |  |
|  | P146 | kairosds: Uses its own copy instead of the shared code | Not needed: done by P144 | S1, S2, S3, S4.0, S5 |
| S4.B6 | P166 | linkedin: Does not use the profile's last-run date | Replaced by P333 | S5 |
|  | P163 | linkedin (6 fixes): Does not use the profile's keywords | Replaced by P333 |  |
|  | P164 | linkedin (6 fixes): Does not use the profile's places | Replaced by P333 |  |
|  | P165 | linkedin (6 fixes): Does not read every page of the profile's searches | Replaced by P333 |  |
|  | P167 | linkedin (6 fixes): The site ignores what the plugin asks for the profile | Replaced by P333 |  |
| F2 | F2 | consolidate_jobs, db, viewer: No first/last-seen dates; `last_seen_at` in the database is the build time | Replaced by V13, V5 |  |
| F4 | F4 | daily.py, GitHub Actions: Manual runs only | Not needed: the daily run is on GitHub Actions (V14) |  |
| F7 | F7 | `config/sources.yaml`, `scripts/`: No list of sources, their market or their limits | Not needed: closed by the user |  |
|  | S49 | `collective_work`, `lennys_jobs`, `germantechjobs_de`, `pagepersonnel_fr`, `swissdevjobs_ch`: Some waits are written in the code, so `config/settings.yaml` never changes them: 25 s in the `fetch` of `collective_work.py`, `lennys_jobs.py`, `germantechjobs_de.py`, `pagepersonnel_fr.py` (+ 2 s pause) and `swissdevjobs_ch.py`. Listed in `KNOWN_HARDCODED` (`tests/test_code_rules.py`) | Replaced by S49.1, S49.2, S49.3, S49.4, S49.5 | S10 |
| F8 | F8 | `config/sources.yaml`: `lennys_jobs`, `nodesk`, `pagepersonnel_fr`, `personio`, `reed`, `remotefr`, `remoteok`, `swissdevjobs_ch`, `talent_com_fr`, `teamtailor`, `themuse`, `usajobs`, `working_nomads`: every fact `unknown` in `config/sources.yaml` | Replaced by F8.6, F8.7, F8.8, F8.9, F8.10, F8.11, F8.12, F8.13, F8.14, F8.15, F8.16, F8.17, F8.18 | F7.1 |
|  | F8.1 | `lennys_jobs`, `nodesk`, `pagepersonnel_fr`: no countries, market, languages or limits | Replaced by F8.7, F8.8, F8.16 | F7.1 |
|  | F8.2 | `personio`, `reed`: no countries, market, languages or limits | Replaced by F8.12, F8.14 | F7.1 |
|  | F8.3 | `remotefr`, `remoteok`, `swissdevjobs_ch`: no countries, market, languages or limits | Replaced by F8.6, F8.10, F8.18 | F7.1 |
|  | F8.4 | `talent_com_fr`, `teamtailor`, `themuse`, `usajobs`: no countries, market, languages or limits | Replaced by F8.11, F8.13, F8.15, F8.17 | F7.1 |
|  | F8.5 | `working_nomads`: no countries, market, languages or limits | Replaced by F8.9 | F7.1 |
| F6 | F6 | run_jobs.py, every plugin, `docs/requirements.md`: Every source runs for every profile (or the profile's `sources` list) | Not needed: closed by the user | F7 |
|  | P431 | apec_fr: APEC answers every search with a captcha | Replaced by P053, P054 |  |
|  | P012 | apec_fr (3 fixes): Does not read every page of the profile's searches | Not needed: apec_fr deleted (P431) |  |
|  | P015 | apec_fr (3 fixes): Hides errors: the profile gets fewer jobs without being told | Not needed: apec_fr deleted (P431) |  |
|  | P014 | apec_fr (3 fixes): Does not decide by the profile's work mode and country | Not needed: apec_fr deleted (P431) | S1/S3 |
|  | P016 | apec_fr: Does not respect the site's rate limit | Not needed: apec_fr deleted (P431) | S8 |
| S46.C9 | P013 | apec_fr: Does not use the profile's last-run date | Not needed: apec_fr deleted (P431) | S5 |
| S48.4 | P379 | apec_fr: Its searches have no time limit | Not needed: apec_fr deleted (P431) | S48 |
|  | V1.2 | `CLAUDE.md`: names neither §6 nor the backlog `backlog-vercel` | Not needed: the rows for `docs/requirements.md` and `docs/backlog/` already lead to §6 and `backlog-vercel`; `/build-item` reads them | V1.1 |
|  | V34.5 | Site: the older-jobs checkbox asks the server for the whole page again | Not needed: the older-jobs checkbox waits 0.6–1.9 s for the server (V34.4 preview); the user finds it fast enough | V34.1 |
|  | V7 | Fetch on Vercel: the fetch runs on the laptop | Replaced by V14 | V1, V4 |
|  | V23 | GitHub Actions minutes: no warning when the free 2,000 minutes a month get close | Not needed: the repository is public; standard GitHub-hosted runners are free in public repositories | V14 |
