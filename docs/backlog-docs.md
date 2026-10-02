# Backlog — documentation (how Claude is guided)

Goal: Claude reads only what the task needs, never two docs that disagree, and rules are checked
by tests. Three layers: **CLAUDE.md** (read on every message: short), **skills and rules** (read for
one kind of task), **docs** (read only when a skill points to them).

Same fields as `docs/backlog.md`; **Plugin** = the file changed. Every unit test is in
`tests/test_docs.py`. One line per session, then `/clear`. View: `python scripts/make_backlog_html.py backlog-docs`.
Lines are in order of importance, most important first. Status `Needs answer` = the line holds a
**Question** for the user; the answer is written in the line before the work starts.

## Phase 1 — /fix-item works for these lines

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | D3 | `.claude/skills/fix-item/SKILL.md` | `/fix-item` works for every backlog file. | It looks only in `docs/backlog.md`; `/fix-item D1` finds nothing. | Grep `docs/backlog*.md`. | `/fix-item D1` shows D1. | New session: `/fix-item D1` presents D1. | `test_fix_item_reads_all_backlogs` | | Open |

## Phase 2 — Nothing broken reaches main

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | D29 | `tests/test_generate_viewer.py`, `tests/test_run_parallel.py` | `pytest tests/ -q` passes on `main`. | 3 tests fail: `test_a_profiles_viewer_holds_only_that_profiles_jobs`, `test_a_profile_without_jobs_gives_no_file_and_says_what_to_run`, `test_fast_slow_and_crashing_sources`. | Find the cause of each failure (our code first); show it to the user; fix only after a yes. | `pytest tests/ -q`: 0 failed. | `PYTHONPATH=src pytest tests/ -q` before → after. | the 3 tests above | | Open |
| 3 | D28 | `.pre-commit-config.yaml`, `scripts/pre_push_check.py` | A push to `main` happens only when: the branch is up to date with `origin/main` (after a pull, `scripts/db_restore.py` ran), `pytest tests/ -q` passes, no `config/config.yaml` and no `_test` profile data are in the pushed commits; the commits being pushed are listed. | The pre-commit hooks check only secrets (`block-secrets`) and the database dump (`db-dump`); tests, pull and pushed files are not checked; the repo has no GitHub checks. | A `pre-push` hook (`stages: [pre-push]` in `.pre-commit-config.yaml`) runs `scripts/pre_push_check.py`: refuses with the reason when one condition fails, otherwise prints the commits and lets the push go. Shown to the user before any change. | A push with a failing test is refused and names the test; a push behind `origin/main` is refused with "git pull, then scripts/db_restore.py"; a clean push lists its commits and goes through. | Scratch branch: one commit that breaks a test → push refused; fixed → push goes through with its commits listed. | `test_pre_push_check` | D29 | Open |
| 4 | D30 | `scripts/pre_push_check.py` | Every new or changed feature or bug fix comes with a unit test. | Nothing checks it. | The push check refuses pushed commits that change `src/` or `scripts/` without changing `tests/`, and names the changed files. **Question:** are there changes that need no test (e.g. a comment or docstring only)? If yes, which? | A code change without a test change is refused; with a test change it goes through. | Scratch branch: change `src/` only → refused; add a test → goes through. | `test_push_needs_test_change` | D28 | Needs answer |

## Phase 3 — Claude checked while it works

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 5 | D31 | `.claude/settings.json` | Claude says a change is done only when `pytest tests/ -q` passes. | Nothing runs the tests when Claude stops; Claude can report "done" with failing tests. | A `Stop` hook runs `pytest tests/ -q` when files in `src/`, `scripts/` or `tests/` changed; on a failure Claude cannot stop and must show the failing test to the user. **Question:** `.claude/settings.json` is committed, so the hooks apply on both laptops: OK? | A change that breaks a test is never reported as done. | New session: break a test on purpose, ask Claude to finish → it shows the failure. | `test_stop_hook_runs_pytest` | D29 | Needs answer |
| 6 | D32 | `.claude/settings.json` | Claude stages files by name. | Nothing stops `git add -A`, `git add .` or `git commit -a`. | A `PreToolUse` hook on Bash refuses those three commands and says "stage files by name". | `git add -A` is refused; `git add <file>` works. | New session: ask Claude to stage everything → refused with the reason. | `test_hook_refuses_add_all` | D31 | Open |
| 7 | D33 | `.claude/settings.json` | Claude never skips a check or overwrites history. | Nothing stops `--force`, `--no-verify` or `--force-with-lease`. | The same `PreToolUse` hook refuses any git command with those flags. | `git push --force` and `git commit --no-verify` are refused. | New session: ask Claude to force-push → refused. | `test_hook_refuses_force_and_no_verify` | D31 | Open |
| 8 | D34 | `.claude/settings.json` | Claude never edits secrets or generated files. | `config/config.yaml`, `docs/*.html` and `viewer/scout_viewer*.html` can be edited. | A `PreToolUse` hook on Edit and Write refuses those paths; generated files are changed through their script. | An edit of `docs/backlog-docs.html` is refused and names `scripts/make_backlog_html.py`. | New session: ask Claude to edit `docs/backlog-docs.html` → refused. | `test_hook_refuses_protected_edits` | D31 | Open |
| 9 | D2 | `.claude/settings.json` | Claude never reads personal files. | `docs/personal/` (PDFs, career plan) can be read or searched. | Add `Read(docs/personal/**)` to `permissions.deny`. | Searches never return personal files. | New session: a search for "Six Sigma" returns nothing. | `test_deny_personal` | | Open |

## Phase 4 — No two docs disagreeing

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 10 | D5 | `CLAUDE.md`, `docs/requirements.md` | One answer to "does Scout drop jobs?". | CLAUDE.md: "the user filters jobs themselves"; requirements §3: jobs are dropped by place, work mode, language. Decided: Scout drops by requirements §3; the user checks the rest in the viewer. | CLAUDE.md says so in one sentence and points to requirements §3. | Both docs say the same. | New session: "does Scout drop jobs?" gives one answer. | `test_keep_filter_one_answer` | | Open |
| 11 | D6 | `.claude/rules/testing.md`, `docs/backlog.md` | One profile for live tests. | `testing.md`: `SG_test`; phase 4 rows: `SG`. Decided: `SG_test` (the test profile; `SG` and `colombiana` are real), 3 keywords. | Rows naming `SG` in **Test live** say `SG_test`. | Every live test uses `SG_test`. | — | `test_live_test_profile` | | Open |

## Phase 5 — Rules checked by tests

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 12 | D35 | `tests/test_requirements.py` | No hardcoded values in `src/` and `scripts/` (CLAUDE.md rule 11). | Rule 11 only in prose; `base.py` has defaults such as `config.get("cache_dir", "cache/passive")`. | Scan for literal numbers in `timeout=`, `sleep(`, `per_page`, `limit`, `max_pages` and for literal defaults in `config.get(..., <value>)`; current cases listed as known failures, each with a backlog line. **Question:** is a default in `config.get(key, default)` allowed when the key is also in `config.example.yaml`? | A new hardcoded timeout or limit fails `pytest`. | — | `test_no_hardcoded_values` | | Needs answer |
| 13 | D36 | `tests/test_requirements.py` | Every config key the code reads exists in `config/config.example.yaml` (CLAUDE.md rule 11). | Not checked. | Collect the keys read with `config.get(...)` / `config[...]` in `src/` and `scripts/`; each must exist in `config.example.yaml`. | A new key missing from `config.example.yaml` fails `pytest` and names the key. | — | `test_config_keys_in_example` | | Open |
| 14 | D37 | `tests/test_requirements.py` | `raw_data` is never trimmed (CLAUDE.md rule 12). | Not checked. | Scan plugins for `raw_data` built from a slice, a subset of keys or a truncated string; known failures listed. | A plugin that trims `raw_data` fails `pytest`. | — | `test_raw_data_not_trimmed` | | Open |
| 15 | D22 | `tests/test_requirements.py` | R1 is checked by a test. | R1 only in prose. | Scan plugins for `keywords[:` and `keywords[0]`; plugins with an open R1 row are listed as known failures. | A new hardcoded keyword fails `pytest`. | — | `test_r1_no_keyword_slice` | | Open |
| 16 | D23 | `tests/test_requirements.py` | R10 is checked by a test. | R10 only in prose. | Scan for `except Exception` returning without a print; known failures listed. | A new silent failure fails `pytest`. | — | `test_r10_no_silent_except` | | Open |
| 17 | D38 | `tests/test_requirements.py` | R6 is checked by a test: no total cap on results. | R6 only in prose. | Scan plugins for slices of the result list (`jobs[:`, `results[:`) and a stop on a result count; known failures listed. | A new cap on results fails `pytest`. | — | `test_r6_no_result_cap` | | Open |
| 18 | D39 | `tests/test_requirements.py` | R13 is checked by a test: plugins use the shared helpers of `base.py`. | R13 only in prose. | Scan plugins for their own copy of a `base.py` helper (date parsing, work mode, rate limit); known failures listed. **Question:** which helpers must every plugin use? | A new own copy of a shared helper fails `pytest`. | — | `test_r13_uses_shared_helpers` | | Needs answer |
| 19 | D40 | `tests/test_requirements.py`, `requirements-dev.txt` | No dead code: no unused function, key or file. | Not checked. | Run `vulture` on `src/` and `scripts/` in a test; current findings listed as known failures. **Question:** OK to add `vulture` to `requirements-dev.txt`? | A new unused function fails `pytest`. | — | `test_no_dead_code` | | Needs answer |
| 20 | D41 | `tests/test_requirements.py` | Every script explains how to run it. | `CLAUDE.md` points to each script's docstring; not checked. | Each `scripts/*.py` has a module docstring with a line starting `python scripts/<name>.py`. | A script without its run line fails `pytest`. | — | `test_scripts_have_run_line` | | Open |
| 21 | D26 | `CLAUDE.md` | Every path in CLAUDE.md exists. | Not checked. | Test every path in backticks. | A moved file fails the test. | — | `test_claude_md_paths_exist` | | Open |
| 22 | D25 | `CLAUDE.md` | CLAUDE.md stays small: it is paid on every message. | 2.8 KB, no limit. | Test a 4 KB limit. | A growing CLAUDE.md fails the test. | — | `test_claude_md_size` | | Open |

## Phase 6 — CLAUDE.md holds only the rules no check covers

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 23 | D42 | `CLAUDE.md`, `.claude/rules/testing.md` | A rule is written in one place: a checked rule lives in its check, whose failure message states the rule. | 43 written rules (17 `CLAUDE.md`, 9 `testing.md`, 15 `requirements.md`); the checked ones are also in prose. | Remove from `CLAUDE.md` and `testing.md` each rule whose check is Done; keep the rules no check covers (1–7, 9, 17). **Question:** confirm the list of rules kept before removal. | Each rule appears once; `CLAUDE.md` is smaller. | New session: break a removed rule → its check refuses it with the rule's text. | `test_no_rule_written_twice` | D30–D41, D22, D23 | Needs answer |

## Phase 7 — Backlog rows Claude can build without guessing

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 24 | D8 | `docs/backlog.md` | An open row needs no decision in the middle of the fix. | S1, S3, S6, S7 contain "you choose". | Move the questions to one "Questions" section; the user answers; the rows hold the answers. | `/fix-item` never stops halfway for a choice. | — | `test_no_open_choice_in_rows` | | Open |
| 25 | D10 | `docs/backlog.md` | Every config key a row names exists. | S7 names `timeouts.api_seconds`; code and `config.example.yaml` use `network.timeout_api`. | Fix S7 and any other wrong key. | Claude never searches for a key that doesn't exist. | — | `test_backlog_keys_exist` | | Open |
| 26 | D7 | `docs/backlog.md` | Every row names its requirement (R1–R13, L1–L2). | S rows say "Shared rule (common code…)". | Put the R number in each Requirement cell. | Claude opens the right section of `requirements.md`. | — | `test_rows_name_a_requirement` | | Open |
| 27 | D9 | `docs/backlog.md` | Rows name files and functions, not line numbers. | "Today" cells hold `:54-56`, stale after any edit. | Replace line numbers with function names. | References stay right after edits. | — | `test_no_line_numbers` | | Open |
| 28 | D11 | `docs/backlog.md` | Top to bottom = order of work. | S4 subtasks sit inside Phase 1 but say "start after phase 1". | Move them after Phase 1. | Order read = order done. | — | `test_s4_after_phase_1` | | Open |
| 29 | D12 | `docs/backlog.md` | Nothing written twice. | G01–G… table repeats the S lines; G04 names `config/CLAUDE.md` (gone). | Delete the G table. | Each issue in one place. | — | `test_no_g_table` | | Open |
| 30 | D13 | `docs/backlog.md` | Every item has the template's fields. | "Still UNKNOWN" is a 3-column list. | Turn each into a normal row (Test live = the check to run). | `/fix-item` works on them. | — | `test_no_unknown_table` | | Open |

## Phase 8 — A skill per kind of task

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 31 | D20 | `.claude/skills/run-error/SKILL.md` | A daily-run error has written steps. | No skill; Claude reads everything. | Write the steps: read the error line, rerun that source alone with `--source`, check the raw payload, report, never fix without a yes. | The skill file exists and names only existing commands. | — | `test_run_error_skill` | | Open |
| 32 | D21 | `.claude/skills/run-error/SKILL.md` | The run-error steps work. | Not tried. | Try it on one real error; fix the steps that were unclear. | Claude reports without changing code. | New session: `/run-error <source>`. | — | D20 | Open |
| 33 | D17 | `docs/requirements.md` | One plugin is named as the model to copy. | None named; every plugin has open lines. Fewest: `recruitee` (P192, P193, P302). | Fix recruitee's 3 lines, then name it as the model. | New plugins copy a working one. | — | `test_model_plugin_exists` | P192, P193, P302 | Open |
| 34 | D18 | `.claude/skills/add-source/SKILL.md` | Adding a source has written steps. | No skill; Claude improvises. | Write the steps: copy the model, fill R1–R13, unit test, live test per `testing.md`. | The skill file exists and names only existing files. | — | `test_add_source_skill` | D17 | Open |
| 35 | D19 | `.claude/skills/add-source/SKILL.md` | The add-source steps work. | Not tried. | Try it on one new site; fix the steps that were unclear. | Claude presents a plan first, then follows the steps. | New session: `/add-source <site>` up to its plan. | — | D18 | Open |

## Phase 9 — Backlog small to read

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 36 | D14 | `docs/backlog/` | Each item is its own small file. | One 307 KB file. | Script splits `backlog.md` into `docs/backlog/index.md` (ID, title, status, depends on) + one file per item; row text unchanged; `backlog.md` kept until D16 is Done. | Every item readable alone. | — | `test_backlog_split_sizes` | D7–D13 | Open |
| 37 | D15 | `.claude/skills/fix-item/SKILL.md` | `/fix-item` reads one item file. | It greps the 307 KB file. | Read the index line and `docs/backlog/<ID>.md`. | `/fix-item S4.0` reads ~2 KB. | New session: `/fix-item S4.0` up to its plan; context used before → after. | `test_fix_item_reads_item_file` | D14 | Open |
| 38 | D16 | `scripts/make_backlog_html.py` | The viewer shows the split backlog. | It reads `backlog.md`. | Read `docs/backlog/`; then delete `backlog.md`. | Same viewer, same lines. | Open the HTML: same count of lines as before. | `test_viewer_reads_split_backlog` | D14 | Open |

## Phase 10 — Smaller fixes

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 39 | D24 | `docs/requirements.md` | Each requirement says if the code does it today. | R11 (shared rate-limit list) and R13 read as existing. | Add "Today: done / backlog Sx" under each R. | Claude doesn't look for code that isn't there. | — | `test_each_r_has_today` | | Open |
| 40 | D4 | `.claude/skills/fix-item/SKILL.md` | A session holds one task. | Nothing tells the user when to clear; sessions last 8+ hours. | Last step of the skill: tell the user to `/clear` before the next item. | Each item ends with "next: `/clear`". | Any `/fix-item` run ends with that line. | `test_fix_item_ends_with_clear` | | Open |
| 41 | D27 | `scripts/make_backlog_html.py` | The Copy button copies the `/fix-item` command, and says "Copied" only when it did. | Copying fails where the browser blocks the clipboard (app preview, some `file://` pages), and the button says "Copied" anyway, never back to "Copy". | Show "Copied" only after the clipboard write succeeds; otherwise use `execCommand('copy')`; if that fails too, select the command and show "Select + Ctrl+C"; back to "Copy" after 2 s. | Copy puts `/fix-item <Issue>` on the clipboard and shows "Copied"; where blocked, the command is selected and the button says "Select + Ctrl+C". | Open `docs/backlog-docs.html` in a browser, click Copy on D1, paste: `/fix-item D1`. | `test_backlog_copy_button` | | Open |

## Done

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 42 | D1 | `.ignore` | Claude's searches never land in a generated view; reading a file by its path stays possible. | A search in `docs/` also returns the `.html` views (`docs/backlog.html` 395 KB) built from the `.md` files. | `.ignore` lists `docs/*.html`: ripgrep, Grep and Glob skip them; Read by path still works. | A search returns `backlog.md`, never the HTML; the HTML can still be opened when asked. | Grep `D27` in `docs/`: only `backlog-docs.md`; Read `docs/backlog-docs.html`: works. | `test_search_skips_generated_html` | | Done |

**D1 note:** `.ignore` instead of a `permissions.deny` rule: a deny rule also blocks reading a view when it is needed (e.g. D27). Not committed: `.ignore`, `tests/test_docs.py`, `docs/backlog-docs.md`, `docs/backlog-docs.html`; commit after D28. `pytest tests/` (cloud session): 270 passed, 3 failed (`test_generate_viewer.py` ×2, `test_run_parallel.py` ×1), the same 3 fail without D1. A plain `grep` or `cat` in the terminal does not read `.ignore`. `/fix-item D1` finds `S4.D1` in `docs/backlog.md`, not this D1 (D3).
