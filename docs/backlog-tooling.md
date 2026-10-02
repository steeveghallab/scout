# Backlog — tooling (git checks, Claude hooks and permissions, code checks, backlog viewer)

Items that are neither a plugin bug or feature (`docs/backlog.md`) nor documentation
(`docs/backlog-docs.md`).

Same fields as `docs/backlog.md`; **Plugin** = the file changed. One line per session, then `/clear`.
View: `python scripts/make_backlog_html.py backlog-tooling`.
Lines are in order of importance, most important first. Status `Needs answer` = the line holds a
**Question** for the user; the answer is written in the line before the work starts.

## Phase 1 — Done

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | D29 | `tests/test_generate_viewer.py`, `tests/test_run_parallel.py` | `pytest tests/ -q` passes on `main`. | 3 tests fail: `test_a_profiles_viewer_holds_only_that_profiles_jobs`, `test_a_profile_without_jobs_gives_no_file_and_says_what_to_run`, `test_fast_slow_and_crashing_sources`. | Find the cause of each failure (our code first); show it to the user; fix only after a yes. | `pytest tests/ -q`: 0 failed. | `PYTHONPATH=src pytest tests/ -q` before → after. | the 3 tests above | | Done |

## Phase 2 — Claude never reads personal files

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | D2 | `.claude/settings.json` | Claude never reads personal files. | `docs/personal/` (PDFs, career plan) can be read or searched. | Add `Read(docs/personal/**)` to `permissions.deny`. | Searches never return personal files. | New session: a search for "Six Sigma" returns nothing. | `test_deny_personal` | | Open |

## Phase 3 — Nothing broken reaches main

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 3 | D28 | `.pre-commit-config.yaml`, `scripts/pre_push_check.py` | A push to `main` happens only when: the branch is up to date with `origin/main` (after a pull, `scripts/db_restore.py` ran), `pytest tests/ -q` passes, no `config/secrets.yaml` and no `_test` profile data are in the pushed commits; the commits being pushed are listed. | The pre-commit hooks check only secrets (`block-secrets`) and the database dump (`db-dump`); tests, pull and pushed files are not checked; the repo has no GitHub checks. | A `pre-push` hook (`stages: [pre-push]` in `.pre-commit-config.yaml`) runs `scripts/pre_push_check.py`: refuses with the reason when one condition fails, otherwise prints the commits and lets the push go. Shown to the user before any change. | A push with a failing test is refused and names the test; a push behind `origin/main` is refused with "git pull, then scripts/db_restore.py"; a clean push lists its commits and goes through. | Scratch branch: one commit that breaks a test → push refused; fixed → push goes through with its commits listed. | `test_pre_push_check` | D29 | Open |
| 4 | D30 | `scripts/pre_push_check.py` | Every new or changed feature or bug fix comes with a unit test. | Nothing checks it. | The push check refuses pushed commits that change `src/` or `scripts/` without changing `tests/`, and names the changed files. **Question:** are there changes that need no test (e.g. a comment or docstring only)? If yes, which? | A code change without a test change is refused; with a test change it goes through. | Scratch branch: change `src/` only → refused; add a test → goes through. | `test_push_needs_test_change` | D28 | Needs answer |

## Phase 4 — Claude checked while it works

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 5 | D31 | `.claude/settings.json` | Claude says a change is done only when `pytest tests/ -q` passes. | Nothing runs the tests when Claude stops; Claude can report "done" with failing tests. | A `Stop` hook runs `pytest tests/ -q` when files in `src/`, `scripts/` or `tests/` changed; on a failure Claude cannot stop and must show the failing test to the user. **Question:** `.claude/settings.json` is committed, so the hooks apply on both laptops: OK? | A change that breaks a test is never reported as done. | New session: break a test on purpose, ask Claude to finish → it shows the failure. | `test_stop_hook_runs_pytest` | D29 | Needs answer |
| 6 | D32 | `.claude/settings.json` | Claude stages files by name. | Nothing stops `git add -A`, `git add .` or `git commit -a`. | A `PreToolUse` hook on Bash refuses those three commands and says "stage files by name". | `git add -A` is refused; `git add <file>` works. | New session: ask Claude to stage everything → refused with the reason. | `test_hook_refuses_add_all` | D31 | Open |
| 7 | D33 | `.claude/settings.json` | Claude never skips a check or overwrites history. | Nothing stops `--force`, `--no-verify` or `--force-with-lease`. | The same `PreToolUse` hook refuses any git command with those flags. | `git push --force` and `git commit --no-verify` are refused. | New session: ask Claude to force-push → refused. | `test_hook_refuses_force_and_no_verify` | D31 | Open |
| 8 | D34 | `.claude/settings.json` | Claude never edits secrets or generated files. | `config/secrets.yaml`, `docs/*.html` and `viewer/scout_viewer*.html` can be edited. | A `PreToolUse` hook on Edit and Write refuses those paths; generated files are changed through their script. | An edit of `docs/backlog-docs.html` is refused and names `scripts/make_backlog_html.py`. | New session: ask Claude to edit `docs/backlog-docs.html` → refused. | `test_hook_refuses_protected_edits` | D31 | Open |

## Phase 5 — Backlog viewer

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 9 | D27 | `scripts/make_backlog_html.py` | The Copy button copies the `/fix-item` command, and says "Copied" only when it did. | Copying fails where the browser blocks the clipboard (app preview, some `file://` pages), and the button says "Copied" anyway, never back to "Copy". | Show "Copied" only after the clipboard write succeeds; otherwise use `execCommand('copy')`; if that fails too, select the command and show "Select + Ctrl+C"; back to "Copy" after 2 s. | Copy puts `/fix-item <Issue>` on the clipboard and shows "Copied"; where blocked, the command is selected and the button says "Select + Ctrl+C". | Open `docs/backlog-docs.html` in a browser, click Copy on D1, paste: `/fix-item D1`. | `test_backlog_copy_button` | | Open |

## Phase 6 — Code checks

| # | Issue | Plugin | Requirement | Today | Proposed fix | Expected behavior | Test live | Unit test | Depends on | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 10 | D40 | `tests/test_requirements.py`, `requirements-dev.txt` | No dead code: no unused function, key or file. | Not checked. | Run `vulture` on `src/` and `scripts/` in a test; current findings listed as known failures. **Question:** OK to add `vulture` to `requirements-dev.txt`? | A new unused function fails `pytest`. | — | `test_no_dead_code` | | Needs answer |
