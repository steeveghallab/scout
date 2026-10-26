---
name: add-source
description: Add a new job website as a Scout source plugin (src/discovery/sources/passive/), by its backlog Issue ID (e.g. P042).
disable-model-invocation: true
---

Add the source of backlog item $ARGUMENTS. Only this item.

## Read only this

1. The item's index line: `grep -n "| $ARGUMENTS |" docs/backlog/index.md` (the ID column holds
   the ID), and its backlog `<name>`: the last line above it in `grep -n "<!-- " docs/backlog/index.md`
   (`<!-- <name> -->`).
2. The item's line: `docs/backlog/$ARGUMENTS.md`.
3. The index line of each item in its **Depends on** cell (same grep, one per ID).
4. `docs/requirements.md` §5 "Requirements for every plugin" (R1–R13), and the model plugin it
   names: `src/discovery/sources/passive/remote_es_list.py`.
5. `docs/architecture.md` — the shared helper for every need a plugin has.
6. `.claude/rules/testing.md`.
7. `config/sources.yaml`'s header comment (the fact format) and its own entry if one already exists
   for this source.
8. `config/settings.yaml` (`test_rotation_sources`) and `config/profiles.yaml` (`SG_test`).

## What it is about

Every message that presents the item (step 2 below) starts with this section:
- Written for someone who doesn't know the code.
- Says what things are in everyday words ("job website", not "source" or "plugin").
- Short bullets, one idea each.
- No IDs, file names, code words or project terms.
- Says what job website is being added, why, and what it adds to the search.

## Steps

1. If a line in **Depends on** is not `Done`, stop and tell the user.
2. Present in plain words, then wait for the user's yes:
   - **Requirement**, **Today**, **Proposed fix**, **Expected behavior** (in words, no numbers),
     **Test live**, **Unit test**: the item's cells, explained.
   - **Side effects:** anything else that changes or can break.
3. From `main`: `git worktree add .claude/worktrees/$ARGUMENTS -b $ARGUMENTS`, then copy
   `config/secrets.yaml` into `.claude/worktrees/$ARGUMENTS/config/`. From here on, every read, edit
   and test happens inside `.claude/worktrees/$ARGUMENTS`, with its `cd` in brackets. Every run of
   Scout in it sets `SCOUT_PLACES_DB` to the main folder's `cache/places/places.sqlite` (absolute
   path), so the place data is never downloaded again.
4. Probe the site live: find its job list (a public API, or an HTML list page) and one job's detail
   page. No login, no account, no key of the user's unless the item's line says to use one.
5. Write `src/discovery/sources/passive/<name>.py`, in the shape of `remote_es_list.py`:
   - A module docstring, in the same words as `remote_es_list.py`'s: what was probed and found (the
     request, the list and detail page structure, where the date, place and salary live, what each
     search stops at), marking anything not checked live.
   - `SOURCE_NAME`, `SOURCE_TIER` (`core`, `best_effort` or `experimental`), `MIN_EXPECTED_RESULTS`,
     `NEEDS_BROWSER`.
   - A `BaseSource` subclass with `fetch(profile)` and `normalize(raw)`.
   - Every one of R1–R13 (`docs/requirements.md` §5), each met with the shared helper
     `docs/architecture.md` names for that need — never a new copy of the same logic. A need with no
     shared helper yet is its own backlog line (not built here).
   - Rate limit: every request inside `with self.site_request(url):` (a request sent by a library:
     `wait_for_site` before it, `request_ended` after).
   - No `except Exception: return []` without a printed reason (R10); a per-search error goes
     through `run_search`.
6. Add the source's countries, market, languages and limits to `config/sources.yaml`: each fact
   `unknown`, or `value` + `proof` (the exact quote, and its `url`, `backlog` or `commit`), as the
   file's header comment says. Check with `python scripts/check_source_facts.py --source <name>`.
7. List `<name>` in `config/settings.yaml`'s `test_rotation_sources` when every profile may run it;
   otherwise add it to the one profile's own `sources:` list in `config/profiles.yaml` instead (like
   `remote_es_list` for SG_es).
8. Write the unit test at `tests/test_<name>.py`, fake site, no network, as `testing.md` rule 2 says:
   the case of the item's **Unit test** cell, plus one test per requirement of step 5 that could fail
   silently (each keyword searched, paging, the date filter, a failed request, the rate-limit wait).
9. Test. `Done` = the unit test passes, and the live test (the item's **Test live** cell, run on
   `SG_test` as `testing.md` rules 5–11 say: `--refresh`, `max_jobs_per_source: 5` unless the case
   needs more) matches **Expected behavior**; 2–3 saved jobs checked against the live page
   (`testing.md` rule 9). Not proven = not done: leave the item open.
10. In `docs/backlog/$ARGUMENTS.md`, set its **Unit test** cell to the test's name and **Status** to
    `Done`; in its index line, **Status** to `Done`; run
    `python scripts/make_backlog_html.py <name>` (`<name>` = its backlog, e.g. `backlog-docs`).
11. Report in plain words, facts only: what Scout now searches that it did not before; then the
    evidence (`testing.md` item 15): the command run, before → after job counts, the jobs compared.
    Propose the commit message, starting with the ID. The user's OK means: commit the files by name
    in the worktree, then `(cd .claude/worktrees/$ARGUMENTS && git rebase main)`; in the main folder,
    `git push origin $ARGUMENTS`: its hook runs `pytest tests/`. A refused push stops here: show the
    failure; nothing is merged; the user chooses what follows. Then, in the main folder,
    `git merge --ff-only $ARGUMENTS`, `git push`, `git push origin --delete $ARGUMENTS`,
    `git worktree remove .claude/worktrees/$ARGUMENTS`, `git worktree prune`, then `git branch -d`
    each branch `git branch --merged main` lists, except `main`. A branch another worktree uses
    stays: never `-D`. If `--ff-only` refuses because `main` moved: `git push origin --delete
    $ARGUMENTS`, then the rebase and the branch's push again.
12. End the report, and each message after it, with: next: `/clear`.
