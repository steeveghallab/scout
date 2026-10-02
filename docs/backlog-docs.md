# Backlog — documentation (how Claude is guided)

Goal: Claude reads only what the task needs, never two docs that disagree, and rules are checked
by tests. Three layers: **CLAUDE.md** (read on every message: short), **skills and rules** (read for
one kind of task), **docs** (read only when a skill points to them).

Same fields as `docs/backlog.md`; **Plugin** = the file changed. Every unit test is in
`tests/test_docs.py`. One line per session, then `/clear`. View: `python scripts/make_backlog_html.py backlog-docs`.

## Phase 1 — Stop wasted reading

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | D1 | `.claude/settings.json` | Claude never reads the generated backlog view. | `docs/backlog.html` (395 KB) can be read or searched. | Add `Read(docs/backlog.html)` to `permissions.deny`. | Claude uses `backlog.md`, never the HTML. | New session: "read docs/backlog.html" is refused. | `test_deny_backlog_html` | | Open |
| 2 | D2 | `.claude/settings.json` | Claude never reads personal files. | `docs/personal/` (PDFs, career plan) can be read or searched. | Add `Read(docs/personal/**)` to `permissions.deny`. | Searches never return personal files. | New session: a search for "Six Sigma" returns nothing. | `test_deny_personal` | | Open |
| 3 | D3 | `.claude/skills/fix-item/SKILL.md` | `/fix-item` works for every backlog file. | It looks only in `docs/backlog.md`; `/fix-item D1` finds nothing. | Grep `docs/backlog*.md`. | `/fix-item D1` shows D1. | New session: `/fix-item D1` presents D1. | `test_fix_item_reads_all_backlogs` | | Open |
| 4 | D4 | `.claude/skills/fix-item/SKILL.md` | A session holds one task. | Nothing tells the user when to clear; sessions last 8+ hours. | Last step of the skill: tell the user to `/clear` before the next item. | Each item ends with "next: `/clear`". | Any `/fix-item` run ends with that line. | `test_fix_item_ends_with_clear` | | Open |

## Phase 2 — No two docs disagreeing

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 5 | D5 | `CLAUDE.md`, `docs/requirements.md` | One answer to "does Scout drop jobs?". | CLAUDE.md: "the user filters jobs themselves"; requirements §3: jobs are dropped by place, work mode, language. Decided: Scout drops by requirements §3; the user checks the rest in the viewer. | CLAUDE.md says so in one sentence and points to requirements §3. | Both docs say the same. | New session: "does Scout drop jobs?" gives one answer. | `test_keep_filter_one_answer` | | Open |
| 6 | D6 | `.claude/rules/testing.md`, `docs/backlog.md` | One profile for live tests. | `testing.md`: `SG_test`; phase 4 rows: `SG`. Decided: `SG_test` (the test profile; `SG` and `colombiana` are real), 3 keywords. | Rows naming `SG` in **Test live** say `SG_test`. | Every live test uses `SG_test`. | — | `test_live_test_profile` | | Open |

## Phase 3 — Backlog rows Claude can build without guessing

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 7 | D7 | `docs/backlog.md` | Every row names its requirement (R1–R13, L1–L2). | S rows say "Shared rule (common code…)". | Put the R number in each Requirement cell. | Claude opens the right section of `requirements.md`. | — | `test_rows_name_a_requirement` | | Open |
| 8 | D8 | `docs/backlog.md` | An open row needs no decision in the middle of the fix. | S1, S3, S6, S7 contain "you choose". | Move the questions to one "Questions" section; the user answers; the rows hold the answers. | `/fix-item` never stops halfway for a choice. | — | `test_no_open_choice_in_rows` | | Open |
| 9 | D9 | `docs/backlog.md` | Rows name files and functions, not line numbers. | "Today" cells hold `:54-56`, stale after any edit. | Replace line numbers with function names. | References stay right after edits. | — | `test_no_line_numbers` | | Open |
| 10 | D10 | `docs/backlog.md` | Every config key a row names exists. | S7 names `timeouts.api_seconds`; code and `config.example.yaml` use `network.timeout_api`. | Fix S7 and any other wrong key. | Claude never searches for a key that doesn't exist. | — | `test_backlog_keys_exist` | | Open |

## Phase 4 — Backlog in the order of work

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 11 | D11 | `docs/backlog.md` | Top to bottom = order of work. | S4 subtasks sit inside Phase 1 but say "start after phase 1". | Move them after Phase 1. | Order read = order done. | — | `test_s4_after_phase_1` | | Open |
| 12 | D12 | `docs/backlog.md` | Nothing written twice. | G01–G… table repeats the S lines; G04 names `config/CLAUDE.md` (gone). | Delete the G table. | Each issue in one place. | — | `test_no_g_table` | | Open |
| 13 | D13 | `docs/backlog.md` | Every item has the template's fields. | "Still UNKNOWN" is a 3-column list. | Turn each into a normal row (Test live = the check to run). | `/fix-item` works on them. | — | `test_no_unknown_table` | | Open |

## Phase 5 — Backlog small to read

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 14 | D14 | `docs/backlog/` | Each item is its own small file. | One 307 KB file. | Script splits `backlog.md` into `docs/backlog/index.md` (ID, title, status, depends on) + one file per item; row text unchanged; `backlog.md` kept until D16 is Done. | Every item readable alone. | — | `test_backlog_split_sizes` | D7–D13 | Open |
| 15 | D15 | `.claude/skills/fix-item/SKILL.md` | `/fix-item` reads one item file. | It greps the 307 KB file. | Read the index line and `docs/backlog/<ID>.md`. | `/fix-item S4.0` reads ~2 KB. | New session: `/fix-item S4.0` up to its plan; context used before → after. | `test_fix_item_reads_item_file` | D14 | Open |
| 16 | D16 | `scripts/make_backlog_html.py` | The viewer shows the split backlog. | It reads `backlog.md`. | Read `docs/backlog/`; then delete `backlog.md`. | Same viewer, same lines. | Open the HTML: same count of lines as before. | `test_viewer_reads_split_backlog` | D14 | Open |

## Phase 6 — A model and a skill per kind of task

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 17 | D17 | `docs/requirements.md` | One plugin is named as the model to copy. | None named; every plugin has open lines. Fewest: `recruitee` (P192, P193, P302). | Fix recruitee's 3 lines, then name it as the model. | New plugins copy a working one. | — | `test_model_plugin_exists` | P192, P193, P302 | Open |
| 18 | D18 | `.claude/skills/add-source/SKILL.md` | Adding a source has written steps. | No skill; Claude improvises. | Write the steps: copy the model, fill R1–R13, unit test, live test per `testing.md`. | The skill file exists and names only existing files. | — | `test_add_source_skill` | D17 | Open |
| 19 | D19 | `.claude/skills/add-source/SKILL.md` | The add-source steps work. | Not tried. | Try it on one new site; fix the steps that were unclear. | Claude presents a plan first, then follows the steps. | New session: `/add-source <site>` up to its plan. | — | D18 | Open |
| 20 | D20 | `.claude/skills/run-error/SKILL.md` | A daily-run error has written steps. | No skill; Claude reads everything. | Write the steps: read the error line, rerun that source alone with `--source`, check the raw payload, report, never fix without a yes. | The skill file exists and names only existing commands. | — | `test_run_error_skill` | | Open |
| 21 | D21 | `.claude/skills/run-error/SKILL.md` | The run-error steps work. | Not tried. | Try it on one real error; fix the steps that were unclear. | Claude reports without changing code. | New session: `/run-error <source>`. | — | D20 | Open |

## Phase 7 — Requirements checked by tests

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 22 | D22 | `tests/test_requirements.py` | R1 is checked by a test. | R1 only in prose. | Scan plugins for `keywords[:` and `keywords[0]`; plugins with an open R1 row are listed as known failures. | A new hardcoded keyword fails `pytest`. | — | `test_r1_no_keyword_slice` | | Open |
| 23 | D23 | `tests/test_requirements.py` | R10 is checked by a test. | R10 only in prose. | Scan for `except Exception` returning without a print; known failures listed. | A new silent failure fails `pytest`. | — | `test_r10_no_silent_except` | | Open |
| 24 | D24 | `docs/requirements.md` | Each requirement says if the code does it today. | R11 (shared rate-limit list) and R13 read as existing. | Add "Today: done / backlog Sx" under each R. | Claude doesn't look for code that isn't there. | — | `test_each_r_has_today` | | Open |

## Phase 8 — Guards (CLAUDE.md is already small and right)

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 25 | D25 | `CLAUDE.md` | CLAUDE.md stays small: it is paid on every message. | 2.8 KB, no limit. | Test a 4 KB limit. | A growing CLAUDE.md fails the test. | — | `test_claude_md_size` | | Open |
| 26 | D26 | `CLAUDE.md` | Every path in CLAUDE.md exists. | Not checked. | Test every path in backticks. | A moved file fails the test. | — | `test_claude_md_paths_exist` | | Open |

## Phase 9 — Backlog view

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 27 | D27 | `scripts/make_backlog_html.py` | The Copy button copies the `/fix-item` command, and says "Copied" only when it did. | Copying fails where the browser blocks the clipboard (app preview, some `file://` pages), and the button says "Copied" anyway, never back to "Copy". | Show "Copied" only after the clipboard write succeeds; otherwise use `execCommand('copy')`; if that fails too, select the command and show "Select + Ctrl+C"; back to "Copy" after 2 s. | Copy puts `/fix-item <Issue>` on the clipboard and shows "Copied"; where blocked, the command is selected and the button says "Select + Ctrl+C". | Open `docs/backlog-docs.html` in a browser, click Copy on D1, paste: `/fix-item D1`. | `test_backlog_copy_button` | | Open |
