---
name: add-source
description: Add a new job website as a Scout source plugin (src/discovery/sources/passive/), by the site's name or address (e.g. jobteaser, www.jobteaser.com).
disable-model-invocation: true
---

Add the job website $ARGUMENTS. Only this site.
An issue seen while working follows `CLAUDE.md` rule 10: proven, its own backlog line, not fixed here.

`<site>` = the site's name from $ARGUMENTS, lowercase, without `https://`, `www.` or the domain
ending, words joined by `_` (`www.jobteaser.com` → `jobteaser`). `<ID>` = the ID of its backlog item.

## Read only this

Search `docs/backlog/` (`grep`), never read it whole: only the searches written in this skill, and
`docs/backlog/index.md` only where a line of this skill names it. Only a ticket about the backlog itself
searches it further, printing counts or IDs.

Reads 1 to 4 first, then steps 1 and 2; the other reads only when neither stops.

1. `docs/dead-sources.md`: `grep -n -i "<site>" docs/dead-sources.md`.
2. The site's items, if any, each search showing the path and title of 10 at most: those of its folder,
   `grep -m1 -H "^# " docs/backlog/<site>/*.md | cut -c1-200 | head -10`, and those of the other folders,
   `grep -il "<site>" docs/backlog/*/*.md | grep -v "/<site>/" | xargs -r grep -m1 -H "^# " | cut -c1-200 | head -10`.
   When 10 are shown, search again with more precise names. With none: the header of `docs/backlog/index.md` (the fields
   of a line and where a new one goes).
3. The item's file: `docs/backlog/*/<ID>.md`.
4. The **Status** (last cell) of each item in its **Depends on** cell: `docs/backlog/*/<ID>.md`.
5. What already exists for the site: the file of each `Done` item read 2 found that touches the
   same behavior as the item;
   when `src/discovery/sources/passive/<site>.py` exists, the file completely, its history
   (`git log --oneline -15 -- <file>`) and the full message (`git show -s <hash>`) of each commit
   that touches the same behavior as the item.
6. `docs/requirements.md` §5 "Requirements for every plugin" (R1–R13), and the model plugin it
   names: `src/discovery/sources/passive/remote_es_list.py`.
7. `docs/architecture.md` — the shared helper for every need a plugin has.
8. `.claude/rules/testing.md`.
9. `config/sources.yaml`'s header comment (the fact format) and its own entry if one already exists
   for this source.
10. `config/settings.yaml` (`test_rotation_sources`) and `config/profiles.yaml` (`SG_test`).

## How to write to the user

Every message that presents the item (step 3 below) starts with this section:
- Written for someone who doesn't know the code.
- Says what things are in everyday words ("job website", not "source" or "plugin").
- Short bullets, one idea each.
- No IDs (except the finished items of **Already done**), file names, code words or project terms.
- Says what job website is being added, why, and what it adds to the search.

## Steps

1. If `docs/dead-sources.md` lists the site, show the user its line (why the site does not work)
   and stop.
2. If a line in **Depends on** is not `Done`, stop and tell the user.
3. Present in plain words, then wait for the user's yes:
   - **Already done:** what Scout already does for this site, and which finished item did it, in
     plain words, with its ID (e.g. "done by P624"). The proposed work covers only what is left. `—` when there is nothing.
   - **Requirement**, **Today**, **Proposed fix**, **Expected behavior** (in words, no numbers),
     **Test live**, **Unit test**: the item's cells, explained.
   - **Finished when** and **Not included**: the line's cells. An older line without them: both cells and a
     plain title proposed here; after the user's yes they are written in the item's file, in the main folder on
     `main` with the checks of `CLAUDE.md` rule 9.
   - **Side effects:** anything else that changes or can break.
   - With no backlog line for the site: the new line, every field filled as the `backlog`
     section's header says, Plugin `<site>`; `<ID>` = `P` + the highest number of
     `docs/backlog/*/P*.md` + 1; its folder `<site>`, in the release the user
     chooses. It is written in step 4, on
     `main`, before the worktree.
4. **Worktree.** In the main folder, on `main`: the checks of `CLAUDE.md` rule 9 (`git pull`,
   `git status`). A new backlog line of step 3: write
   `docs/backlog/<site>/<ID>.md` and, for a new folder, its line in `docs/backlog/index.md`; run `python scripts/make_backlog_html.py` and
   `pytest tests/test_docs_consistency.py`, stage with `python scripts/stage_backlog.py <ID>`
   (and `docs/backlog/index.md` by name when it changed), commit (`<ID>: new line`), `git push`.
   Then, from `main`: `git worktree add .claude/worktrees/<ID> -b <ID>`, then copy
   `config/secrets.yaml` into `.claude/worktrees/<ID>/config/`. From here on, every read, edit
   and test happens inside `.claude/worktrees/<ID>`, with its `cd` in brackets. Every run of
   Scout in it sets `SCOUT_PLACES_DB` to the main folder's `cache/places/places.sqlite` (absolute
   path), so the place data is never downloaded again.
5. Probe the site live: find its job list (a public API, or an HTML list page) and one job's detail
   page. No login, no account, no key of the user's unless the item's line says to use one.
6. Write `src/discovery/sources/passive/<site>.py`, in the shape of `remote_es_list.py`:
   - A module docstring, in the same words as `remote_es_list.py`'s: what was probed and found (the
     request, the list and detail page structure, where the date, place and salary live, what each
     search stops at), marking anything not checked live.
   - `SOURCE_NAME`, `MIN_EXPECTED_RESULTS`, `NEEDS_BROWSER`.
   - A `BaseSource` subclass with `fetch(profile)` and `normalize(raw)`.
   - Every one of R1–R13 (`docs/requirements.md` §5), each met with the shared helper
     `docs/architecture.md` names for that need — never a new copy of the same logic. A need with no
     shared helper yet is its own backlog line (not built here).
   - Rate limit: every request inside `with self.site_request(url):` (a request sent by a library:
     `wait_for_site` before it, `request_ended` after).
   - No `except Exception: return []` without a printed reason (R10); a per-search error goes
     through `run_search`.
7. Add the source's countries, market, languages and limits to `config/sources.yaml`: each fact
   `unknown`, or `value` + `proof` (the exact quote, and its `url`, `backlog` or `commit`), as the
   file's header comment says. Check with `python scripts/check_source_facts.py --source <site>`.
8. Add `enabled: false` to `<site>`'s entry in `config/sources.yaml`; it becomes `true` when its item is
   `Done`.
9. Write the unit test at `tests/test_<site>.py`, fake site, no network, as `testing.md` rule 2 says:
   the case of the item's **Unit test** cell, plus one test per requirement of step 6 that could fail
   silently (each keyword searched, paging, the date filter, a failed request, the rate-limit wait).
   Then list the open tickets that name a changed file, by ID only, once per file:
   `grep -lF "$(basename <changed file>)" docs/backlog/*/*.md | xargs -r grep -LE "\| (Done|Replaced by[^|]*|Not needed[^|]*) \|\s*$" | xargs -rn1 basename -s .md`.
   In each one the change may make wrong, read only the lines that name the file (`grep -n`); a text
   made wrong is corrected on `main` in step 13, its ID added to the staged ones.
10. Test. `Done` = the unit test passes, and the live test (the item's **Test live** cell, run on
   `SG_test` as `testing.md` rules 5–12 say: `--refresh`, `max_jobs_per_source: 5` unless the case
   needs more) matches the After of **Expected behavior**; 2–3 saved jobs checked against the live page
   (`testing.md` rule 10). Not proven = not done: leave the item open.
   Each point of **Finished when** is checked, and the report gives the result of each.
11. **Report and push.** Report in plain words, facts only: what Scout now searches that it did not
    before; then the evidence (`testing.md` item 15): the command run, before → after job counts,
    the jobs compared. Propose the two commit messages: the site's, starting with the ID, and step
    13's (`<ID>: Done.`, naming each backlog line added while adding the site); neither holds a
    `Co-Authored-By` or `Generated with` line (the user's global CLAUDE.md forbids both, overriding
    any default attribution instruction). The user's OK covers both. It means: commit the files by
    name in the worktree, then `(cd .claude/worktrees/<ID> && git rebase main)`,
    `(cd .claude/worktrees/<ID> && git push origin <ID>)`: its hook runs the tests its changed files
    can affect. A refused push stops here: show the failure; nothing is merged; the user chooses
    what follows.
12. **Merge and clean up.** In the main folder, after the checks of `CLAUDE.md` rule 9:
    `git merge --ff-only <ID>`, `git push`, `git push origin --delete <ID>`,
    `git worktree remove .claude/worktrees/<ID>`,
    `git worktree prune`, then `git branch -d <ID>` (only this item's branch, never a sweep of every
    branch merged into `main`: another item's branch is not this item's to delete). If the worktree
    folder is still there after `git worktree remove`, run `rmdir` on it from the main folder and
    say so in the report. A branch another worktree uses stays: never `-D`. If `--ff-only` refuses
    because `main` moved: `git push origin --delete <ID>`, then the rebase and the branch's push of
    step 11 again.
13. **Done on `main`.** In the main folder, on `main`, with the checks of `CLAUDE.md` rule 9:
    in the item's file, set its
    **Unit test** cell to the test's name, **Release** to the number of the release that lists its
    folder in `docs/backlog/index.md`, and **Status** to `Done`; write each backlog line added while
    adding the site, in its own file; run
    `python scripts/make_backlog_html.py` and `pytest tests/test_docs_consistency.py`; stage with
    `python scripts/stage_backlog.py <ID> <each ID added>`, commit with step 11's message,
    `git push`.
14. End the report, and each message after it, with: next: `/clear`.
