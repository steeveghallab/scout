<!-- backlog-docs -->
# Backlog — documentation (how Claude is guided)

Goal: Claude reads only what the task needs, never two docs that disagree, and rules are checked
by tests. Three layers: **CLAUDE.md** (read on every message: short), **skills and rules** (read for
one kind of task), **docs** (read only when a skill points to them).

Same fields as backlog `backlog`; **Plugin** = the file changed; **Requirement** names no section. Every unit test is in
`tests/test_docs.py`.
Lines are in order of importance, most important first. Status `Needs answer` = the line holds a
**Question** for the user; the answer is written in the line before the work starts.

## Open

| # | ID | Title | Status | Depends on |
| 1 | D80 | `docs/backlog*.md`, `scripts/split_backlog.py`, `.claude/skills/fix-item/SKILL.md`, `tests/test_docs.py`, `CLAUDE.md`, `.claude/rules/testing.md`: Each item is written twice: in its `docs/backlog*.md`, the file edited, and in `docs/backlog/`, the copy `split_backlog.py` rebuilds | Done | D16 |
| 2 | D4 | `.claude/skills/fix-item/SKILL.md`, `docs/backlog-docs.md`, `docs/backlog-tooling.md`: Nothing tells the user when to clear; sessions last 8+ hours | Done |  |
| 3 | D37 | `tests/test_requirements.py`: Not checked | Done |  |
| 4 | D23 | `tests/test_requirements.py`: R10 only in prose | Done |  |
| 5 | D38 | `tests/test_requirements.py`: R6 only in prose | Done |  |
| 6 | D39 | `tests/test_requirements.py`: The rule only in prose | Done | D46 |
| 7 | D36 | `tests/test_requirements.py`: Not checked | Done |  |
| 8 | D35 | `tests/test_requirements.py`: Only in prose; `src/discovery/base.py` has defaults such as `config.get("cache_dir", "cache/passive")` | Done |  |
| 9 | D17 | `docs/requirements.md`: None named; every plugin has open lines | Open | P192, P193, P302 |
| 10 | D18 | `.claude/skills/add-source/SKILL.md`: No skill; Claude improvises | Open | D17 |
| 11 | D19 | `.claude/skills/add-source/SKILL.md`: Not tried | Open | D18 |
| 12 | D74 | `.claude/skills/add-source/SKILL.md`: D18's steps do not name `docs/dead-sources.md`, so a dead source can be built again | Open | D18 |
| 13 | D41 | `tests/test_requirements.py`: `CLAUDE.md` points to each script's docstring; not checked | Done |  |
| 14 | D43 | `docs/backlog-docs.md`, `docs/backlog-tooling.md`, `tests/test_docs.py`: Header: "Every unit test is in `tests/test_docs.py`"; D22, D23, D35–D39, D41 and D40 (`backlog-tooling.md`) name `tests/test_requirements.py`; the docstring of `tests/test_docs.py` says it tests only `docs/backlog-docs.md` | Open | D45 |
| 15 | D71 | `CLAUDE.md`: Rule 8 "Facts only: no dates, history or explanations" starts with "Documentation is written…", so it reads as covering doc files only; commit messages and reports list the steps taken ("added as Done", "HTML regenerated") | Needs answer |  |
| 16 | D78 | `.claude/rules/testing.md`: Item 1 "Unit test first, when the line names one" holds "`pytest tests/` passes (no network)", so read literally it applies only when the line names a unit test; it allows no failing test, even one that names its open fix item (D82) | Open |  |
| 17 | D81 | `tests/test_requirements.py`, `docs/requirements.md`: `test_raw_data_not_trimmed` reads code only; misses trims in helpers and on scraped pages | Needs answer | D37 |
| 18 | D82 | `tests/test_requirements.py`: `test_r1_no_keyword_slice` checks only cuts; a job title written in the code passes (14 plugins today) | Open | D78 |
| 19 | D83 | `docs/backlog/`, `tests/test_docs.py`, `scripts/make_backlog_html.py`: The order number (#) is written twice: in the ticket's index line and in its file `docs/backlog/<ID>.md`, and `test_each_item_written_once` requires both to match | Open |  |

## Done

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 19 | D22 | `tests/test_requirements.py`: R1 only in prose | Done |  |
| 20 | D21 | `.claude/skills/run-error/SKILL.md`: Not tried | Done | D20 |
| 21 | D16 | `scripts/make_backlog_html.py`, `scripts/split_backlog.py`: It reads `docs/backlog*.md` | Done | D14, D77 |
| 22 | D79 | `.claude/skills/run-error/SKILL.md`: Step 7 gives a proposed fix in words; no backlog line | Done | D20 |
| 22 | D72 | `.claude/skills/fix-item/SKILL.md`, `docs/backlog-tooling.md`: `fix-item` step 6 "`pytest tests/` passes after any code change" repeats `testing.md` item 1 "`pytest tests/` passes (no network)" | Done |  |
| 23 | D20 | `.claude/skills/run-error/SKILL.md`: No skill; Claude reads everything | Done |  |
| 24 | D15 | `.claude/skills/fix-item/SKILL.md`: It greps the 307 KB file | Done | D14, D77 |
| 25 | D77 | `scripts/split_backlog.py`: It splits only `backlog.md`; `backlog-docs.md` and `backlog-tooling.md` stay single files | Done | D14 |
| 26 | D14 | `docs/backlog/`: One 307 KB file | Done | D7–D13 |
| 27 | D69 | `CLAUDE.md`: Rule 7 "After `git pull`, run `scripts/db_restore.py` first" repeats the `scripts/db_restore.py` docstring ("Run it after `git pull` brings a newer dump"); `scripts/daily.py` step 0 also restores it | Done |  |
| 28 | D68 | `docs/requirements.md`: §4 "250 calls/day, 1,000/week, 2,500/month" repeats the `adzuna` comment of `config/settings.yaml` ("25/minute, 250/day, 1,000/week, 2,500/month") | Done |  |
| 29 | D67 | `docs/backlog.md`, `docs/backlog-docs.md`, `docs/backlog-tooling.md`: `python scripts/make_backlog_html.py` is in the script's docstring, `fix-item` step 7, the `backlog.md` header ("After a change to this file: …") and the `backlog-docs.md` and `backlog-tooling.md` headers ("View: …") | Done |  |
| 30 | D66 | `.claude/skills/fix-item/SKILL.md`, `docs/backlog.md`: `testing.md` 1 (unit test fails before the change, passes after) is repeated in `fix-item` step 3 "write it; it fails" and the `backlog.md` **Unit test** field "written first and failing until the fix" | Done |  |
| 31 | D65 | `docs/backlog.md`: The **Status** field "`Done` only when the unit test (if any) passes and the live test matches" repeats `fix-item` step 6, where D51 keeps the definition | Done |  |
| 32 | D56 | `CLAUDE.md`: Rule 7 "never `--force`" reads as if no one may use it, while `scripts/daily.py` and `scripts/db_dump.py` offer `db_dump.py --force` to the user as one of the two choices | Done |  |
| 33 | D47 | `CLAUDE.md`, `docs/requirements.md`: The `CLAUDE.md` intro (`data/raw_jobs/<profile>/`, `data/scout.db`, `data/raw_companies/<profile>/`) and `requirements.md` §1 (daily file → master file → database → HTML viewer) both describe where the data goes | Done |  |
| 34 | D48 | `CLAUDE.md`, `scripts/daily.py`, `README.md`: The "Daily command" line repeats the `scripts/daily.py` docstring (`python scripts/daily.py --profile SG [--no-commit] [--dry-run]`); "Where things are" already points to each script's docstring | Done |  |
| 35 | D49 | `CLAUDE.md`, `.claude/skills/fix-item/SKILL.md`: Rule 1 "Propose the plan… and wait for a yes" is repeated in `fix-item` step 2 "then wait for the user's yes" | Done |  |
| 36 | D64 | `.claude/skills/fix-item/SKILL.md`: For a `backlog.md` line, `fix-item` step 4 reads only the `requirements.md` section its Requirement cell names, or `architecture.md` | Done | D62 |
| 37 | D62 | `CLAUDE.md`, `docs/requirements.md`, `docs/architecture.md`, `.claude/rules/testing.md`, `docs/backlog-docs.md`: Rules 9, 10, 11 and 16 are in `CLAUDE.md` | Done |  |
| 38 | D58 | `CLAUDE.md`, `docs/requirements.md`: Rule 15 "One profile never touches another's data: its own folders, cache and database rows" is only in `CLAUDE.md`; R12 (Independent, safe to run in parallel) "no writes outside its own cache" does not say whose cache (plugin or profile) | Done | D44 |
| 39 | D57 | `CLAUDE.md`, `docs/architecture.md`: Rule 13 "`date_posted` = the latest publication date seen | Done | D44 |
| 40 | D76 | `docs/requirements.md`, `config/profiles.yaml`: R2 "Remote, hybrid and on-site jobs are always searched"; §2 "Never a filter: … a preferred work mode (no profile setting to refuse remote, hybrid or on-site)"; §3 "Remote → Kept"; the `profiles.yaml` comment "a job is kept only if remote or matching one of these" | Done |  |
| 41 | D54 | `CLAUDE.md`, `docs/requirements.md`: Rule 14 "Cache only an OK response with ≥ 1 record" overlaps R10 (No silent failure) "A partial fetch is not cached as complete" | Done | D44 |
| 42 | D63 | `README.md`, `config/settings.yaml`, `config/secrets.example.yaml`: 72 lines; the daily commands, single commands, two-laptop sync, API keys and troubleshooting repeat the scripts' docstrings, `secrets.example.yaml`, `.pre-commit-config.yaml`, `requirements.txt` and `src/config.py` | Done |  |
| 43 | D53 | `CLAUDE.md`: Rule 12 "Never drop a job because of its title | Done | D44 |
| 44 | D61 | `docs/requirements.md`: §2 "Never a filter" lists time zone; §3 has a row "Time-zone requirement ("US hours") — Ignored, kept" | Done |  |
| 45 | D60 | `docs/requirements.md`: Section 1 summarises the sections below it: §1.1–1.3 repeat R1, R2, R4, R5; §1.4 repeats R7 ("one month back" also in §2); §1.5 repeats §3 and §2 "Never a filter" (also R4); §1.6 repeats R11; §1.7 repeats R5 and R10 | Done |  |
| 46 | D59 | `docs/requirements.md`: §1.7 "Plugins are independent, so they can run in parallel" repeats R12 "Independent, safe to run in parallel" | Done |  |
| 47 | D51 | `CLAUDE.md`, `.claude/rules/testing.md`, `.claude/skills/fix-item/SKILL.md`: Rule 9 says "Done = its unit test passes and its live test matches"; `testing.md` 1 and 5 and `fix-item` step 5 say it again | Done |  |
| 48 | D44 | `docs/backlog-docs.md`: Not chosen | Done |  |
| 49 | D50 | `CLAUDE.md`: Rule 6 (two docs disagree → the user decides, then fix the doc) and rule 9 (each piece of information written once) are two rules about the same thing | Done |  |
| 50 | D45 | `docs/backlog-docs.md`: Not chosen | Done |  |
| 51 | D46 | `docs/architecture.md`, `docs/requirements.md`, `docs/backlog.md`: No architecture file | Done |  |
| 52 | D8 | `docs/backlog.md`: S3, S6 contain "you choose" | Done |  |
| 53 | D12 | `docs/backlog.md`: G01–G… table repeats the S lines; G04 names `config/CLAUDE.md` (gone) | Done |  |
| 54 | D7 | `docs/backlog.md`: S rows say "Shared rule (common code…)"; L1 and L2 say "Limited source…" | Done |  |
| 55 | D9 | `docs/backlog.md`: "Today" cells hold `:54-56`, stale after any edit | Done |  |
| 56 | D11 | `docs/backlog.md`: S4 subtasks sit inside Phase 1 but say "start after phase 1" | Done |  |
| 57 | D13 | `docs/backlog.md`: "Still UNKNOWN" is a 3-column list | Done |  |
| 58 | D3 | `.claude/skills/fix-item/SKILL.md`: It looks only in `docs/backlog.md`; `/fix-item D1` finds nothing | Done |  |
| 59 | D5 | `CLAUDE.md`, `docs/requirements.md`: CLAUDE.md: "the user filters jobs themselves"; requirements §3: jobs are dropped by place, work mode, language | Done |  |
| 60 | D6 | `.claude/rules/testing.md`, `docs/backlog.md`: `testing.md`: `SG_test`; phase 4 rows: `SG` | Done |  |
| 61 | D10 | `docs/backlog.md`: S7 names `timeouts.api_seconds`; code and `config.example.yaml` use `network.timeout_api` | Done |  |
| 62 | D55 | `CLAUDE.md`, `docs/requirements.md`: Rule 16 "print it clearly and continue" repeats R10 "prints a clear line and ends `ERR` / `SUSPECT`" | Replaced by D62 |  |
| 63 | D52 | `CLAUDE.md`: Rule 10 "A new setting goes in `config/settings.yaml`; a new secret also in `config/secrets.example.yaml`" repeats the "Where things are" rows for `config/settings.yaml` and `config/secrets.yaml` | Replaced by D62 |  |
| 64 | D24 | `docs/requirements.md`: R11 (shared rate-limit list) and R13 read as existing | Replaced by D46 |  |
| 65 | D42 | `CLAUDE.md`, `.claude/rules/testing.md`: 42 written rules (16 `CLAUDE.md`, 9 `testing.md`, 15 `requirements.md`); the checked ones are also in prose | Not needed: D62 moves the checked rules out of `CLAUDE.md` | D30–D41, D22, D23 |
| 66 | D26 | `CLAUDE.md`: Not checked | Not needed: no test for a doc file |  |
| 67 | D25 | `CLAUDE.md`: 2.8 KB, no limit | Not needed: no test for a doc file |  |
<!-- backlog-tooling -->
# Backlog — tooling (git checks, Claude hooks and permissions, code checks, backlog viewer)

Items that are neither a plugin bug or feature (backlog `backlog`) nor documentation
(backlog `backlog-docs`).

Same fields as backlog `backlog`; **Plugin** = the file changed; **Requirement** names no section.
Lines are in order of importance, most important first. Status `Needs answer` = the line holds a
**Question** for the user; the answer is written in the line before the work starts.

## Phase 1 — Done

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 1 | D29 | `tests/test_generate_viewer.py`, `tests/test_run_parallel.py`: 3 tests fail: `test_a_profiles_viewer_holds_only_that_profiles_jobs`, `test_a_profile_without_jobs_gives_no_file_and_says_what_to_run`, `test_fast_slow_and_crashing_sources` | Done |  |

## Phase 2 — Claude never reads personal files

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 2 | D2 | `.claude/settings.json`: `docs/personal/` can be read or searched | Open |  |

## Phase 3 — Nothing broken reaches main

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 3 | D28 | `.pre-commit-config.yaml`, `scripts/pre_push_check.py`: The pre-commit hooks check only secrets (`block-secrets`) and the database dump (`db-dump`); tests, pull and pushed files are not checked; the repo has no GitHub checks | Open | D29 |
| 4 | D30 | `scripts/pre_push_check.py`: Nothing checks it | Needs answer | D28 |

## Phase 4 — Claude checked while it works

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 5 | D31 | `.claude/settings.json`: Nothing runs the tests when Claude stops; Claude can report "done" with failing tests | Needs answer | D29 |
| 6 | D32 | `.claude/settings.json`: Nothing stops `git add -A`, `git add .` or `git commit -a` | Open | D31 |
| 7 | D33 | `.claude/settings.json`: Nothing stops `--force`, `--no-verify` or `--force-with-lease` | Open | D31 |
| 8 | D34 | `.claude/settings.json`: `config/secrets.yaml`, `docs/*.html` and `viewer/scout_viewer*.html` can be edited | Open | D31 |

## Phase 5 — Backlog viewer

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 9 | D27 | `scripts/make_backlog_html.py`: Copying fails where the browser blocks the clipboard (app preview, some `file://` pages), and the button says "Copied" anyway, never back to "Copy" | Open |  |

## Phase 6 — Code checks

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 10 | D40 | `tests/test_requirements.py`, `requirements-dev.txt`: Not checked | Needs answer |  |

## Phase 7 — /fix-item skill

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 11 | D70 | `.claude/skills/fix-item/SKILL.md`: Step 7 reports commands and evidence with no explanation | Done |  |
| 12 | D73 | `.claude/skills/fix-item/SKILL.md`, `docs/backlog.md`, `tests/test_docs.py`: "Read only this" never opens `requirements.md` or `architecture.md` | Done |  |
| 13 | D75 | `.claude/skills/fix-item/SKILL.md`: Step 1 stops only when a **Depends on** line is not `Done` | Open | D73 |
<!-- backlog -->
# Backlog — bugs and features

One line per bug or feature, every line with the same fields:

| Field | Content |
|---|---|
| **Requirement** | The `requirements.md` section (`R<n>` or `§<n>`) or `architecture.md` it comes from, then how it must work |
| **Today** | What it does now (bug) or what is missing (feature) |
| **Proposed fix** | The change; adapted to the site and shown to the user before any change |
| **Expected behavior** | What the user sees when it works |
| **Test live** | Keyword or case, the test data it needs (keywords, places, languages, settings), expected result |
| **Unit test** | The pytest test that proves it, only when needed (`—` when none) |
| **Depends on** | Lines that must be `Done` first |
| **Status** | Open / Done |

Fix one line: `/fix-item <Issue>` (e.g. `/fix-item P042`). A new bug or feature: its file
`docs/backlog/<ID>.md` (the table header, then its line with every field filled) and its index
line (#, ID, title = Plugin: the start of Today, Status, Depends on) in its section.

Order: phase 1 (shared code) first; phase 5 (rate limits, limited sources) last.

## Phase 1 — shared fixes, in this order

Shared code first; S4's subtasks, S9 and S12–S15 also change plugins. Each line can rely on the Done lines above it.

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 1 | S10 | shared (no plugin), `config/`: One personal file, `config/config.yaml`, holds profiles, keys and technical settings; 4 of its 5 technical settings (`timeouts.*`, `cache.*`) are read by nothing; each laptop has its own copy | Done |  |
| 2 | S7 | shared (no plugin): The timeouts in config.yaml (`timeouts.api_seconds`) are read by nothing; the code reads another key name | Done | S10 |
| 3 | S5 | shared (no plugin): Plugins stop at the page limit without saying so |  |  |
| 4 | S4 | shared (no plugin): Only one plugin asks for jobs since the last run; there is no one-month default for a first run |  |  |

### S4 subtasks — R7 dates since last run, one per plugin (54)

Each plugin reads the date from the S4 helper, uses it as its group allows, and marks its fetch complete only when it read every page. A date never throws away jobs already downloaded. They need S5: it tells a plugin when the page limit stopped it. adzuna, infojobs_api and remotive last (quota or cost). S4.0 (the shared code) comes first; S4 is `Done` only when S4.0 and the 54 plugin subtasks are `Done`.

- **A** exact date: send it. **B** any number of days: send the days. **C** fixed choices: the smallest that reaches the date.
- **D** no filter, list sortable newest first: stop paging at the first older job. **E** whole list / one page / one call per company: only mark complete.
- Evidence in brackets: live = checked on the site by the audit, docs = official docs, code = the plugin, to check = not verified (check live first).

<details>
<summary><b>0. Shared code, do first</b> (1)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.0 | S4.0 | shared (no plugin): No shared helper: `since_date` is a bare attribute, no first-run default, no way to turn the date into days or the site's fixed choices | Done |  |

</details>

<details>
<summary><b>A. Exact date</b> (2)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.A1 | P222 | smartrecruiters: Does not use the profile's last-run date |  | S5 |
| S4.A2 | P276 | working_nomads: Does not use the profile's last-run date |  | S5 |

</details>

<details>
<summary><b>B. Any number of days</b> (7)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.B1 | P003 | adzuna: Does not use the profile's last-run date |  | S5; do last (quota or cost) |
| S4.B2 | P112 | job_room_swiss: Does not use the profile's last-run date |  | S5 |
| S4.B3 | P095 | indeed_es: Does not use the profile's last-run date |  | S5 |
| S4.B4 | P102 | indeed_fr: Does not use the profile's last-run date |  | S5 |
| S4.B5 | P256 | usajobs: Does not use the profile's last-run date |  | S5 |
| S4.B6 | P166 | linkedin: Does not use the profile's last-run date |  | S5 |
| S4.B7 | P069 | glassdoor: Does not use the profile's last-run date |  | S5 |

</details>

<details>
<summary><b>C. Fixed choices only</b> (13)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.C1 | P289 | infojobs_api: Reads the last-run date its own way |  | S5; do last (quota or cost) |
| S4.C2 | P081 | hellowork: Does not use the profile's last-run date |  | S5 |
| S4.C3 | P043 | findwork: Does not use the profile's last-run date |  | S5 |
| S4.C4 | P149 | landing_jobs: Does not use the profile's last-run date |  | S5 |
| S4.C5 | P268 | weworkremotely: Does not use the profile's last-run date |  | S5 |
| S4.C6 | P196 | reed: Does not use the profile's last-run date |  | S5 |
| S4.C7 | P243 | tecnoempleo: Does not use the profile's last-run date |  | S5 |
| S4.C8 | P232 | talent_com_fr: Does not use the profile's last-run date |  | S5 |
| S4.C9 | P013 | apec_fr: Does not use the profile's last-run date |  | S5 |
| S4.C10 | P055 | france_travail: Does not use the profile's last-run date |  | S5 |
| S4.C11 | P270 | workable: Does not use the profile's last-run date |  | S5 |
| S4.C12 | P129 | jobs_ch: Does not use the profile's last-run date |  | S5 |
| S4.C13 | P139 | jobup_ch: Does not use the profile's last-run date |  | S5 |

</details>

<details>
<summary><b>D. No filter, list sortable newest first: stop paging at the date</b> (14)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.D1 | P279 | arbeitnow: Does not use the profile's last-run date |  | S5 |
| S4.D2 | P281 | careerjet: Does not use the profile's last-run date |  | S5 |
| S4.D3 | P285 | fourday_week: Does not use the profile's last-run date |  | S5 |
| S4.D4 | P309 | themuse: Does not use the profile's last-run date |  | S5 |
| S4.D5 | P288 | himalayas: Does not use the profile's last-run date |  | S5 |
| S4.D6 | P283 | dailyremote: Does not use the profile's last-run date |  | S5 |
| S4.D7 | P299 | pagepersonnel_fr: Does not use the profile's last-run date |  | S5 |
| S4.D8 | P290 | jobfluent: Does not use the profile's last-run date |  | S5 |
| S4.D9 | P286 | germantechjobs_de: Does not use the profile's last-run date |  | S5 |
| S4.D10 | P284 | dynamite_jobs: Does not use the profile's last-run date |  | S5 |
| S4.D11 | P295 | lennys_jobs: Does not use the profile's last-run date |  | S5 |
| S4.D12 | P303 | remote_es_list: Does not use the profile's last-run date |  | S5 |
| S4.D13 | P278 | ageelink: Does not use the profile's last-run date |  | S5 |
| S4.D14 | P310 | wellfound: Does not use the profile's last-run date |  | S5 |

</details>

<details>
<summary><b>E. Whole list, one page or one call per company: mark complete only</b> (18)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.E1 | P280 | ashby: Never marks its fetch complete |  | S5 |
| S4.E2 | P287 | greenhouse: Never marks its fetch complete |  | S5 |
| S4.E3 | P296 | lever: Never marks its fetch complete |  | S5 |
| S4.E4 | P301 | personio: Never marks its fetch complete |  | S5 |
| S4.E5 | P302 | recruitee: Never marks its fetch complete |  | S5 |
| S4.E6 | P308 | teamtailor: Never marks its fetch complete |  | S5 |
| S4.E7 | P297 | manfred: Never marks its fetch complete |  | S5 |
| S4.E8 | P306 | remotive: Never marks its fetch complete |  | S5; do last (quota or cost) |
| S4.E9 | P292 | jobicy: Never marks its fetch complete |  | S5 |
| S4.E10 | P305 | remoteok: Never marks its fetch complete |  | S5 |
| S4.E11 | P307 | swissdevjobs_ch: Never marks its fetch complete |  | S5 |
| S4.E12 | P294 | kairosds: Never marks its fetch complete |  | S5 |
| S4.E13 | P300 | paradigma_digital: Never marks its fetch complete |  | S5 |
| S4.E14 | P298 | nodesk: Never marks its fetch complete |  | S5 |
| S4.E15 | P304 | remotefr: Never marks its fetch complete |  | S5 |
| S4.E16 | P293 | jobspresso: Never marks its fetch complete |  | S5 |
| S4.E17 | P291 | jobgether: Never marks its fetch complete |  | S5 |
| S4.E18 | P282 | collective_work: Never marks its fetch complete |  | S5 |

</details>

### Then the other shared fixes

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| F5 | F5 | base.py (keep filter), profile: Places near a city are a list typed by hand (`nearby_locations`); a town not on the list is dropped |  |  |
| 5 | S1 | shared (no plugin): Hybrid jobs are kept anywhere for a profile without `nearby_locations` (e.g. Swiss hybrid jobs for SG) |  | F5 |
| 6 | S3 | shared (no plugin): Remote jobs limited to other countries are kept: ~2,000 for SG ("US only", "Canada"…) |  | F5 |
| 7 | S2 | shared (no plugin): The profile's languages are never used: SG keeps 231 German ads, colombiana 433 English ads |  |  |
| 8 | S6 | shared (no plugin): SUSPECT means "0 jobs kept", not "0 jobs received"; the "may be broken" counter described in the docs does not exist |  | S4 |
| 9 | S9 | shared + plugins: Some waits are written in the code, so `config/settings.yaml` never changes them: `browser.py` (page 15 s `fetch_rendered` default, 8 s network idle in `fetch_rendered`, 5 s consent `_CONSENT_WAIT_MS`); 15 s in `manfred.py` `fetch`; `infojobs_api.py` 15 s (`_apify_usage`) and 90 s Apify run `_ACTOR_TIMEOUT`; 25 s in the `fetch` of `collective_work.py`, `wellfound.py`, `lennys_jobs.py`, `germantechjobs_de.py`, `pagepersonnel_fr.py` (+ 2 s pause) and `swissdevjobs_ch.py`; 30 s in `dynamite_jobs.py` `_search_credentials` | Open | S10 |
| 10 | S11 | shared (no plugin): The keep filter keeps every remote job without looking at the profile (`BaseSource._matches_profile`: a remote job is kept first) | Done | D76 |
| 11 | S12 | shared + plugins: 26 config reads have a fallback written in the code, so a key missing from the config files goes unnoticed and the code's own value is used | Open |  |
| 12 | S13 | plugins: The page size a plugin asks a site for, and a site maximum it counts on, are written in the code | Open |  |
| 13 | S14 | shared + plugins + scripts: Other limits written in the code | Open |  |
| 14 | S15 | shared + plugins: `MIN_EXPECTED_RESULTS` is set in `base.py` (1) and in 54 plugins (0 to 20), and nothing reads it | Open |  |

## Phase 2 — colombiana: plugin-only fixes

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 14 | P241 | tecnoempleo: Does not use the profile's keywords | To be retested |  |
| 15 | P201 | remote_es_list: Does not use the profile's keywords | To be retested |  |
| 16 | P092 | indeed_es: Does not use the profile's keywords | To be retested |  |
| 17 | P093 | indeed_es: Does not use the profile's places | To be retested |  |
| 18 | P024 | careerjet: Does not use the profile's places |  | S3 |
| 19 | P117 | jobfluent: Does not use the profile's places | Done |  |
| 20 | P094 | indeed_es: Caps the results of the profile's searches |  |  |
| 21 | P242 | tecnoempleo: Does not read every page of the profile's searches |  |  |
| 22 | P202 | remote_es_list: Does not read every page of the profile's searches |  |  |
| 23 | P245 | tecnoempleo: Hides errors: the profile gets fewer jobs without being told |  |  |
| 24 | P203 | remote_es_list: Hides errors: the profile gets fewer jobs without being told |  |  |
| 25 | P025 | careerjet: Hides errors: the profile gets fewer jobs without being told |  |  |
| 26 | P119 | jobfluent: Hides errors: the profile gets fewer jobs without being told |  |  |
| 27 | P171 | manfred: Hides errors: the profile gets fewer jobs without being told |  |  |
| 28 | P185 | paradigma_digital: Hides errors: the profile gets fewer jobs without being told |  |  |

## Phase 3 — colombiana: fixes that use the shared code

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 29 | P118 | jobfluent: Does not decide by the profile's work mode and country |  | S1/S3 |
| 30 | P144 | kairosds: Does not decide by the profile's work mode and country |  | S1/S3 |
| 31 | P247 | tecnoempleo: Uses its own copy instead of the shared code |  | S1–S5 |
| 32 | P205 | remote_es_list: Uses its own copy instead of the shared code |  | S1–S5 |
| 33 | P098 | indeed_es: Uses its own copy instead of the shared code |  | S1–S5 |
| 34 | P026 | careerjet: Uses its own copy instead of the shared code |  | S1–S5 |
| 35 | P121 | jobfluent: Uses its own copy instead of the shared code |  | S1–S5 |
| 36 | P173 | manfred: Uses its own copy instead of the shared code |  | S1–S5 |
| 37 | P187 | paradigma_digital: Uses its own copy instead of the shared code |  | S1–S5 |
| 38 | P146 | kairosds: Uses its own copy instead of the shared code |  | S1–S5 |

## Phase 4 — other plugins, fewest fixes first

Plugins sorted by number of fixes (rate limit excluded), all fixes of one plugin together.

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 39 | P096 | indeed_es (1 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 40 | P244 | tecnoempleo (1 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 41 | P318 | jobgether (1 fixes): Does not read every page of the profile's searches |  |  |
| 42 | P022 | ashby (2 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 43 | P021 | ashby (2 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 44 | P039 | dynamite_jobs (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 45 | P038 | dynamite_jobs (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 46 | P321 | dynamite_jobs (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 47 | P122 | jobgether (2 fixes): Does not use the profile's keywords |  |  |
| 48 | P123 | jobgether (2 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 49 | P193 | recruitee (2 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 50 | P192 | recruitee (2 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 51 | P227 | swissdevjobs_ch (2 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 52 | P229 | swissdevjobs_ch (2 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 53 | P008 | ageelink (3 fixes): Does not read every page of the profile's searches |  |  |
| 54 | P009 | ageelink (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 55 | P011 | ageelink (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 56 | P076 | greenhouse (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 57 | P075 | greenhouse (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 58 | P078 | greenhouse (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 59 | P160 | lever (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 60 | P159 | lever (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 61 | P162 | lever (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 62 | P174 | nodesk (4 fixes): Does not use the profile's keywords |  |  |
| 63 | P175 | nodesk (4 fixes): Does not read every page of the profile's searches |  |  |
| 64 | P176 | nodesk (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 65 | P324 | nodesk (4 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 66 | P189 | personio (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 67 | P188 | personio (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 68 | P191 | personio (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 69 | P206 | remotefr (3 fixes): Does not use the profile's keywords |  |  |
| 70 | P207 | remotefr (3 fixes): Does not read every page of the profile's searches |  |  |
| 71 | P208 | remotefr (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 72 | P210 | remoteok (3 fixes): Does not use the profile's keywords |  |  |
| 73 | P211 | remoteok (3 fixes): Does not read every page of the profile's searches |  |  |
| 74 | P212 | remoteok (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 75 | P238 | teamtailor (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 76 | P237 | teamtailor (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 77 | P240 | teamtailor (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 78 | P272 | workable (2 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 79 | P271 | workable (2 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 80 | P012 | apec_fr (3 fixes): Does not read every page of the profile's searches |  |  |
| 81 | P015 | apec_fr (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 82 | P014 | apec_fr (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 83 | P017 | arbeitnow (5 fixes): Does not use the profile's keywords |  |  |
| 84 | P018 | arbeitnow (5 fixes): Does not read every page of the profile's searches |  |  |
| 85 | P020 | arbeitnow (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 86 | P019 | arbeitnow (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 87 | P320 | arbeitnow (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 88 | P027 | collective_work (4 fixes): Does not use the profile's keywords |  |  |
| 89 | P028 | collective_work (4 fixes): Does not read every page of the profile's searches |  |  |
| 90 | P029 | collective_work (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 91 | P031 | collective_work (4 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 92 | P048 | fourday_week (5 fixes): Does not use the profile's keywords |  |  |
| 93 | P049 | fourday_week (5 fixes): Does not read every page of the profile's searches |  |  |
| 94 | P051 | fourday_week (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 95 | P050 | fourday_week (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 96 | P322 | fourday_week (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 97 | P125 | jobicy (4 fixes): Does not use the profile's keywords |  |  |
| 98 | P126 | jobicy (4 fixes): Caps the results of the profile's searches |  |  |
| 99 | P128 | jobicy (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 100 | P127 | jobicy (4 fixes): The site ignores what the plugin asks for the profile |  |  |
| 101 | P131 | jobs_ch (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 102 | P130 | jobs_ch (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 103 | P133 | jobs_ch (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 104 | P134 | jobspresso (4 fixes): Does not use the profile's keywords |  |  |
| 105 | P135 | jobspresso (4 fixes): Does not read every page of the profile's searches |  |  |
| 106 | P136 | jobspresso (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 107 | P138 | jobspresso (4 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 108 | P141 | jobup_ch (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 109 | P140 | jobup_ch (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 110 | P143 | jobup_ch (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 111 | P154 | lennys_jobs (4 fixes): Does not use the profile's keywords |  |  |
| 112 | P155 | lennys_jobs (4 fixes): Does not read every page of the profile's searches |  |  |
| 113 | P156 | lennys_jobs (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 114 | P158 | lennys_jobs (4 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 115 | P261 | wellfound (5 fixes): Does not use the profile's keywords |  |  |
| 116 | P262 | wellfound (5 fixes): Does not use the profile's places |  |  |
| 117 | P264 | wellfound (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 118 | P263 | wellfound (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 119 | P325 | wellfound (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 120 | P266 | weworkremotely (4 fixes): Does not use the profile's keywords |  |  |
| 121 | P267 | weworkremotely (4 fixes): Does not read every page of the profile's searches |  |  |
| 122 | P269 | weworkremotely (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 123 | P326 | weworkremotely (4 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 124 | P274 | working_nomads (3 fixes): Does not use the profile's keywords |  |  |
| 125 | P275 | working_nomads (3 fixes): Does not read every page of the profile's searches |  |  |
| 126 | P277 | working_nomads (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 127 | P032 | dailyremote (5 fixes): Does not use the profile's keywords |  |  |
| 128 | P033 | dailyremote (5 fixes): Does not read every page of the profile's searches |  |  |
| 129 | P035 | dailyremote (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 130 | P034 | dailyremote (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 131 | P037 | dailyremote (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 132 | P060 | germantechjobs_de (5 fixes): Does not use the profile's keywords |  |  |
| 133 | P061 | germantechjobs_de (5 fixes): Does not read every page of the profile's searches |  |  |
| 134 | P063 | germantechjobs_de (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 135 | P065 | germantechjobs_de (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 136 | P062 | germantechjobs_de (5 fixes): The site ignores what the plugin asks for the profile |  |  |
| 137 | P086 | himalayas (6 fixes): Does not use the profile's keywords |  |  |
| 138 | P088 | himalayas (6 fixes): Caps the results of the profile's searches |  |  |
| 139 | P087 | himalayas (6 fixes): Does not read every page of the profile's searches |  |  |
| 140 | P090 | himalayas (6 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 141 | P323 | himalayas (6 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 142 | P089 | himalayas (6 fixes): The site ignores what the plugin asks for the profile |  |  |
| 143 | P213 | remotive (5 fixes): Does not use the profile's keywords |  |  |
| 144 | P215 | remotive (5 fixes): Caps the results of the profile's searches |  |  |
| 145 | P214 | remotive (5 fixes): Does not read every page of the profile's searches |  |  |
| 146 | P217 | remotive (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 147 | P216 | remotive (5 fixes): The site ignores what the plugin asks for the profile |  |  |
| 148 | P248 | themuse (5 fixes): Does not use the profile's keywords |  |  |
| 149 | P249 | themuse (5 fixes): Does not read every page of the profile's searches |  |  |
| 150 | P251 | themuse (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 151 | P250 | themuse (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 152 | P253 | themuse (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 153 | P041 | findwork (5 fixes): Does not use the profile's keywords |  |  |
| 154 | P042 | findwork (5 fixes): Does not read every page of the profile's searches |  |  |
| 155 | P045 | findwork (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 156 | P044 | findwork (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 157 | P047 | findwork (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 158 | P053 | france_travail (5 fixes): Does not use the profile's keywords |  |  |
| 159 | P054 | france_travail (5 fixes): Does not read every page of the profile's searches |  |  |
| 160 | P057 | france_travail (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 161 | P056 | france_travail (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 162 | P059 | france_travail (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 163 | P079 | hellowork (5 fixes): Does not use the profile's keywords |  |  |
| 164 | P080 | hellowork (5 fixes): Does not read every page of the profile's searches |  |  |
| 165 | P083 | hellowork (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 166 | P082 | hellowork (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 167 | P085 | hellowork (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 168 | P099 | indeed_fr (5 fixes): Does not use the profile's keywords |  |  |
| 169 | P100 | indeed_fr (5 fixes): Does not use the profile's places |  |  |
| 170 | P101 | indeed_fr (5 fixes): Caps the results of the profile's searches |  |  |
| 171 | P103 | indeed_fr (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 172 | P105 | indeed_fr (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 173 | P147 | landing_jobs (5 fixes): Does not use the profile's keywords |  |  |
| 174 | P148 | landing_jobs (5 fixes): Does not read every page of the profile's searches |  |  |
| 175 | P151 | landing_jobs (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 176 | P153 | landing_jobs (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 177 | P150 | landing_jobs (5 fixes): The site ignores what the plugin asks for the profile |  |  |
| 178 | P178 | pagepersonnel_fr (6 fixes): Does not use the profile's keywords |  |  |
| 179 | P179 | pagepersonnel_fr (6 fixes): Does not use the profile's places |  |  |
| 180 | P180 | pagepersonnel_fr (6 fixes): Does not read every page of the profile's searches |  |  |
| 181 | P182 | pagepersonnel_fr (6 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 182 | P181 | pagepersonnel_fr (6 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 183 | P184 | pagepersonnel_fr (6 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 184 | P194 | reed (5 fixes): Does not use the profile's keywords |  |  |
| 185 | P195 | reed (5 fixes): Does not read every page of the profile's searches |  |  |
| 186 | P198 | reed (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 187 | P197 | reed (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 188 | P200 | reed (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 189 | P254 | usajobs (5 fixes): Does not use the profile's keywords |  |  |
| 190 | P255 | usajobs (5 fixes): Does not read every page of the profile's searches |  |  |
| 191 | P259 | usajobs (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 192 | P258 | usajobs (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 193 | P257 | usajobs (5 fixes): The site ignores what the plugin asks for the profile |  |  |
| 194 | P319 | talent_com_fr (6 fixes): Does not use the profile's keywords |  | D82 |
| 195 | P230 | talent_com_fr (6 fixes): Does not use the profile's places |  |  |
| 196 | P231 | talent_com_fr (6 fixes): Does not read every page of the profile's searches |  |  |
| 197 | P234 | talent_com_fr (6 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 198 | P233 | talent_com_fr (6 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 199 | P236 | talent_com_fr (6 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 200 | P109 | job_room_swiss (6 fixes): Does not use the profile's keywords |  |  |
| 201 | P111 | job_room_swiss (6 fixes): Does not read every page of the profile's searches |  |  |
| 202 | P114 | job_room_swiss (6 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 203 | P113 | job_room_swiss (6 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 204 | P116 | job_room_swiss (6 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 205 | P110 | job_room_swiss (6 fixes): Filters the contract type itself |  |  |
| 206 | P163 | linkedin (6 fixes): Does not use the profile's keywords |  |  |
| 207 | P164 | linkedin (6 fixes): Does not use the profile's places |  |  |
| 208 | P165 | linkedin (6 fixes): Does not read every page of the profile's searches |  |  |
| 209 | P168 | linkedin (6 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 210 | P170 | linkedin (6 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 211 | P167 | linkedin (6 fixes): The site ignores what the plugin asks for the profile |  |  |
| 212 | P219 | smartrecruiters (6 fixes): Does not use the profile's keywords |  |  |
| 213 | P221 | smartrecruiters (6 fixes): Caps the results of the profile's searches |  |  |
| 214 | P220 | smartrecruiters (6 fixes): Does not read every page of the profile's searches |  |  |
| 215 | P224 | smartrecruiters (6 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 216 | P223 | smartrecruiters (6 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 217 | P226 | smartrecruiters (6 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 218 | P066 | glassdoor (7 fixes): Does not use the profile's keywords |  |  |
| 219 | P067 | glassdoor (7 fixes): Does not use the profile's places |  |  |
| 220 | P068 | glassdoor (7 fixes): Does not read every page of the profile's searches |  |  |
| 221 | P072 | glassdoor (7 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 222 | P071 | glassdoor (7 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 223 | P074 | glassdoor (7 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 224 | P070 | glassdoor (7 fixes): The site ignores what the plugin asks for the profile |  |  |

## Phase 5 — rate limits and limited sources (at the end)

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 225 | S8 | shared (no plugin): There is no list of site rate limits; each plugin sets its own wait or none |  |  |
| 226 | P097 | indeed_es: Does not respect the site's rate limit |  | S8 |
| 227 | P120 | jobfluent: Does not respect the site's rate limit |  | S8 |
| 228 | P145 | kairosds: Does not respect the site's rate limit |  | S8 |
| 229 | P172 | manfred: Does not respect the site's rate limit |  | S8 |
| 230 | P186 | paradigma_digital: Does not respect the site's rate limit |  | S8 |
| 231 | P204 | remote_es_list: Does not respect the site's rate limit |  | S8 |
| 232 | P246 | tecnoempleo: Does not respect the site's rate limit |  | S8 |
| 233 | P010 | ageelink: Does not respect the site's rate limit |  | S8 |
| 234 | P016 | apec_fr: Does not respect the site's rate limit |  | S8 |
| 235 | P023 | ashby: Does not respect the site's rate limit |  | S8 |
| 236 | P030 | collective_work: Does not respect the site's rate limit |  | S8 |
| 237 | P036 | dailyremote: Does not respect the site's rate limit |  | S8 |
| 238 | P040 | dynamite_jobs: Does not respect the site's rate limit |  | S8 |
| 239 | P046 | findwork: Does not respect the site's rate limit |  | S8 |
| 240 | P052 | fourday_week: Does not respect the site's rate limit |  | S8 |
| 241 | P058 | france_travail: Does not respect the site's rate limit |  | S8 |
| 242 | P064 | germantechjobs_de: Does not respect the site's rate limit |  | S8 |
| 243 | P073 | glassdoor: Does not respect the site's rate limit |  | S8 |
| 244 | P077 | greenhouse: Does not respect the site's rate limit |  | S8 |
| 245 | P084 | hellowork: Does not respect the site's rate limit |  | S8 |
| 246 | P091 | himalayas: Does not respect the site's rate limit |  | S8 |
| 247 | P104 | indeed_fr: Does not respect the site's rate limit |  | S8 |
| 248 | P115 | job_room_swiss: Does not respect the site's rate limit |  | S8 |
| 249 | P124 | jobgether: Does not respect the site's rate limit |  | S8 |
| 250 | P132 | jobs_ch: Does not respect the site's rate limit |  | S8 |
| 251 | P137 | jobspresso: Does not respect the site's rate limit |  | S8 |
| 252 | P142 | jobup_ch: Does not respect the site's rate limit |  | S8 |
| 253 | P152 | landing_jobs: Does not respect the site's rate limit |  | S8 |
| 254 | P157 | lennys_jobs: Does not respect the site's rate limit |  | S8 |
| 255 | P161 | lever: Does not respect the site's rate limit |  | S8 |
| 256 | P169 | linkedin: Does not respect the site's rate limit |  | S8 |
| 257 | P177 | nodesk: Does not respect the site's rate limit |  | S8 |
| 258 | P183 | pagepersonnel_fr: Does not respect the site's rate limit |  | S8 |
| 259 | P190 | personio: Does not respect the site's rate limit |  | S8 |
| 260 | P199 | reed: Does not respect the site's rate limit |  | S8 |
| 261 | P209 | remotefr: Does not respect the site's rate limit |  | S8 |
| 262 | P218 | remotive: Does not respect the site's rate limit |  | S8 |
| 263 | P225 | smartrecruiters: Does not respect the site's rate limit |  | S8 |
| 264 | P228 | swissdevjobs_ch: Does not respect the site's rate limit |  | S8 |
| 265 | P235 | talent_com_fr: Does not respect the site's rate limit |  | S8 |
| 266 | P239 | teamtailor: Does not respect the site's rate limit |  | S8 |
| 267 | P252 | themuse: Does not respect the site's rate limit |  | S8 |
| 268 | P260 | usajobs: Does not respect the site's rate limit |  | S8 |
| 269 | P265 | wellfound: Does not respect the site's rate limit |  | S8 |
| 270 | P273 | workable: Does not respect the site's rate limit |  | S8 |
| 271 | L1 | adzuna: Adzuna: only 5 keywords × 5 countries × 2 pages per run; the monthly quota allows ~80 calls a day, shared by every profile |  |  |
| 272 | L2 | infojobs_api: Apify (InfoJobs): only 3 keywords; spend per job not measured reliably |  |  |
| 273 | P001 | adzuna: Does not use the profile's places |  |  |
| 274 | P002 | adzuna: Does not read every page of the profile's searches |  |  |
| 275 | P004 | adzuna: Does not decide by the profile's work mode and country |  | S1/S3 |
| 276 | P005 | adzuna: Hides errors: the profile gets fewer jobs without being told |  |  |
| 277 | P007 | adzuna: Uses its own copy instead of the shared code |  | S1–S5 |
| 278 | P106 | infojobs_api: Does not use the profile's places |  |  |
| 279 | P107 | infojobs_api: Hides errors: the profile gets fewer jobs without being told |  |  |
| 280 | P108 | infojobs_api: Uses its own copy instead of the shared code |  | S1–S5 |
| 281 | P006 | adzuna: Does not respect the site's rate limit |  | S8 |

## Checks to run

Not yet known to be bugs: each line is a live check; a failed check becomes a bug line.

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 282 | P311 | adzuna: Not checked | Open |  |
| 283 | P312 | indeed_es: Not checked | Open |  |
| 284 | P313 | indeed_es: Not checked | Open |  |
| 285 | P314 | indeed_fr: Not checked | Open |  |
| 286 | P315 | indeed_fr: Not checked | Open |  |
| 287 | P316 | infojobs_api: Not checked | Open |  |
| 288 | P317 | jobgether: Not checked | Done |  |

## Features

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| F1 | F1 | linkedin, glassdoor, google_jobs + other JobSpy boards: `linkedin.py` (own scraper) brings 0 jobs; no Google Jobs source; `glassdoor.py` is a plain scraper |  | S3 |
| F2 | F2 | consolidate_jobs, db, viewer: No first/last-seen dates; `last_seen_at` in the database is the build time |  |  |
| F3 | F3 | base.py + plugins with detail pages: `_fetch_description` reuses saved descriptions and `run()` loads detail pages only for kept jobs; no per-source count of pages fetched vs reused |  |  |
| F4 | F4 | daily.py, GitHub Actions: Manual runs only |  |  |
| F6 | F6 | run_jobs.py, every plugin, `docs/requirements.md`: Every source runs for every profile (or the profile's `sources` list) |  |  |
