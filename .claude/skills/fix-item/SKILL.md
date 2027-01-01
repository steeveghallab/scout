---
name: fix-item
description: Fix one bug or build one feature from a backlog (docs/backlog/), by its Issue ID (e.g. P042, S1, D3).
disable-model-invocation: true
---

Fix backlog item $ARGUMENTS. Only this item. When the most robust fix also fixes another backlog
item, propose doing both on this branch, one commit naming each item, each with its own test.
An issue seen while working follows `CLAUDE.md` rule 10: proven, its own backlog line, not fixed here.

## Read only this

Search `docs/backlog/` (`grep`), never read it whole: only the searches written in this skill, and
`docs/backlog/index.md` only where a line of this skill names it. Only a ticket about the backlog itself
searches it further, printing counts or IDs.

Reads 1 to 3 first, then step 1; the other reads only when step 1 does not stop.

1. The item's file: `cat docs/backlog/*/$ARGUMENTS.md`.
2. For a subtask (`S46.B3`) its parent's file (`docs/backlog/*/S46.md`) and the subtask labels in the header
   of `docs/backlog/index.md`.
3. The **Status** (last cell) of each item in its **Depends on** cell: `docs/backlog/*/<ID>.md`.
4. The file(s) the line names (for a plugin: `src/discovery/sources/passive/<plugin>.py`), by size (`wc -c <file>`):
   - A code file of 15,000 characters or less: whole.
   - A larger one, shared code included: its functions and settings with their line numbers,
     `grep -nE "^ *(async def|def|class|export|function) |^[A-Za-z_]+(:.*)? = " <file>`; then
     each function the item touches, the ones it calls in the file, and the settings they use (`sed -n`);
     then each use of the touched functions,
     `grep -rnwE "<function>|<function>" src scripts tests site --include=*.py --include=*.ts --include=*.tsx --exclude-dir=node_modules | cut -c1-200`,
     read with the function it is in. Read whole only when the item changes the file's structure, or when
     these reads do not explain the problem.
   For a ticket about one or more plugins, a file of `config/` is read only for its header comment
   and the parts about those plugins. A ticket that changes the file's format, or names no plugin,
   reads it whole.
5. The history of each file the line names: `git log --oneline -15 -- <file>`, and the full
   message (`git show -s <hash>`) of each commit that touches the same behavior as the item.
6. The `Done` items of the item's folder that name the function, setting or file the item is about:
   `grep -lE "<name>|<name>" docs/backlog/<folder>/*.md | xargs -r grep -lE "\| Done \|\s*$" | xargs -r grep -m1 -H "^# " | cut -c1-200 | head -10`,
   the path and title of 10 at most.
   When 10 are shown, search again with more precise names. Open only the file of each one that
   touches the same behavior.
7. For a subtask: its `Done` sibling subtasks (same parent), first the ones whose plugin uses the
   same route (the same shared code, e.g. Apify). Their files (`docs/backlog/*/<ID>.md`), and in their plugin
   file the lines that fixed it. Their solution is the default for this item.
8. For a P, S, F or L line: the section of `docs/requirements.md` its Requirement cell names,
   the section "Requirements for every plugin" of `docs/requirements.md`, and `docs/architecture.md`.
9. `.claude/rules/testing.md`.

## How to write to the user

Every message that presents the item (step 2), every stop for an unmet dependency (step 1), and
the report when the item is not proven (step 8) follow this:
- Written for someone who doesn't know the code.
- Says what things are in everyday words ("job websites", not "sources").
- Short bullets, one idea each.
- No IDs (except the finished items of **Already done**), file names, code words or project terms.
- Says what goes wrong today, why it matters, and what is different after.

## Steps

1. If a line in **Depends on** is not `Done`, stop and tell the user, in plain words, which thing
   it is waiting on and why.
2. Present in plain words:
   - **Already done:** what Scout already does for this item, and which finished item did it, in
     plain words, with its ID (e.g. "done by P624"). The proposed fix covers only what is left. Any departure from how a sibling
     solved the same thing is named and explained.
   - **Requirement**, **Today**, **Proposed fix**, **Expected behavior** (in words, no numbers),
     **Test live**, **Unit test**: the line's cells, explained. When the change touches a `.py` file
     of `src/` or `scripts/` and **Unit test** is `—`: the unit test to write.
     **Test live** reads the Turso database when the jobs already in it show the case (a change to how
     a saved job's data is read: work mode, place, date, language): read only, the old rules against
     the new on each job, listing each job that changes; no site called, no API key or quota used. A
     fetch from a site is proposed only when the database cannot show the case (a change to how a
     site is called or read). A line whose **Test live** names a fetch the database makes useless gets
     its new cell proposed here; after the user's yes it is written in the item's file, in the main
     folder on `main` with the checks of `CLAUDE.md` rule 9.
   - **Finished when** and **Not included**: the line's cells. An older line without them: both cells and a
     plain title proposed here; after the user's yes they are written in the item's file, in the main folder on
     `main` with the checks of `CLAUDE.md` rule 9.
   - **Large file read whole:** each code file over 15,000 characters that was read whole, and why. `—`
     when there is none.
   - **Side effects:** anything else that changes or can break, in words the user would notice
     without reading code (e.g. "you'll see fewer jobs from this website for this search, because …").
     `—` when there is none.
   - **Cleanup:** code the change makes useless anywhere (unused imports, duplicated or dead
     lines), and dead or duplicated code in the files the change touches, explained the same
     plain way. Part of this item, not a backlog line. It changes no behavior; the tests
     the push runs prove it. `—` when there is none.
   - When a live test will run (step 6 or 8) and it reaches a real job website: say so here, and
     wait for the user's yes before running it.
3. Wait for the user's yes on the plan above. A backlog-only item: follow "Backlog-only item" below
   instead of steps 4 to 11.
4. **Worktree.** In the main folder, on `main`: the checks of `CLAUDE.md` rule 9 (`git pull`,
   `git status`), then `git worktree add .claude/worktrees/$ARGUMENTS -b $ARGUMENTS`, then copy
   `config/secrets.yaml` into `.claude/worktrees/$ARGUMENTS/config/`. From here on, every read, edit
   and test happens inside `.claude/worktrees/$ARGUMENTS`, with its `cd` in brackets
   (`(cd .claude/worktrees/$ARGUMENTS && …)`): the session's own folder stays the main folder, or
   Windows refuses to delete the worktree folder in step 10. Every run of Scout in it sets:
   - `SCOUT_PLACES_DB` to the main folder's `cache/places/places.sqlite` (absolute path), so the
     place data is never downloaded again.
   - `SCOUT_TURSO_DATABASE=test` (`testing.md` rule 7).
5. **Unit test first.** When the change touches a `.py` file of `src/` or `scripts/`, write its unit
   test as `testing.md` 1 says: the one the line names, or the one of step 2.
6. A database check (step 2) runs once, in step 8. If the line names a fetch from a site, run it as `testing.md` says and keep the result: this is "before".
7. Make the change, then the cleanup of step 2. Both go in the item's commit.
   Then list the open tickets that name a changed file, by ID only, once per file:
   `grep -lF "$(basename <changed file>)" docs/backlog/*/*.md | xargs -r grep -LE "\| (Done|Replaced by[^|]*|Not needed[^|]*) \|\s*$" | xargs -rn1 basename -s .md`.
   In each one the change may make wrong, read only the lines that name the file (`grep -n`); a text
   made wrong is corrected on `main` in step 11, its ID added to the staged ones.
8. Test. `Done` = the unit test of step 5 passes, and the live test the line names, run again, has
   its "after" matching the After of Expected behavior.
   Each point of **Finished when** is checked, and the report gives the result of each.
   Whenever a live test ran, check the Turso prod database got no test write (`testing.md` rule 7)
   before the report of step 9; without this check the item is not proven.
   When Test live and Unit test are both `—`: show the changed text; `Done` = the user's OK.
   Not proven = not done: leave the item open, do not run steps 9 to 11, and report in plain words
   (as "How to write to the user" says): which test failed, what it showed instead of the After of
   Expected behavior, and what in Scout is still the way it was before (**Today**, unchanged).
9. **Report and push.** Report in plain words, facts only, no list of the steps taken: what Scout
   now does differently; then the evidence (`testing.md` item 9), each piece explained in one
   sentence. Propose the two commit messages: the code's (the same facts, no history) and step 11's
   (`$ARGUMENTS: Done.`, naming each backlog line added while fixing); neither holds a
   `Co-Authored-By` or `Generated with` line (the user's global CLAUDE.md forbids both, overriding
   any default attribution instruction). The user's OK covers both. It means: commit the files by
   name in the worktree, then `(cd .claude/worktrees/$ARGUMENTS && git rebase main)`,
   `(cd .claude/worktrees/$ARGUMENTS && git push origin $ARGUMENTS)`: its hook runs the tests its
   changed files can affect. A refused push stops here: show the failure; nothing is merged; the
   user chooses what follows.
10. **Merge and clean up.** In the main folder, after the checks of `CLAUDE.md` rule 9:
    `git merge --ff-only $ARGUMENTS`, `git push`, `git push origin --delete $ARGUMENTS`,
    `git worktree remove .claude/worktrees/$ARGUMENTS`,
    `git worktree prune`, then `git branch -d $ARGUMENTS` (only this item's branch, never a sweep of
    every branch merged into `main`: another item's branch is not this item's to delete). If the
    worktree folder is still there after `git worktree remove`, run `rmdir` on it from the main
    folder and say so in the report. A branch another worktree uses stays: never `-D`.
    If `--ff-only` refuses because `main` moved: `git push origin --delete $ARGUMENTS`, then the
    rebase and the branch's push of step 9 again.
11. **Done on `main`.** In the main folder, on `main`, with the checks of `CLAUDE.md` rule 9:
    in the item's file, set its
    **Unit test** cell to the test's name (`—` only when no `.py` file of `src/` or `scripts/`
    changed), **Release** to the number of the release that lists its folder in
    `docs/backlog/index.md`, and **Status** to `Done`; write each backlog line added while
    fixing, in its own file; run `python scripts/make_backlog_html.py` and
    `pytest tests/test_docs_consistency.py`; stage with
    `python scripts/stage_backlog.py $ARGUMENTS <each ID added>`, commit with step 9's message,
    `git push`.
12. End the report, and each message after it, with: next: `/clear`.

## Backlog-only item

Its change touches only `docs/backlog/`; its Test live and Unit test are
`—`. After step 3's yes, in the main folder on `main`, with no worktree and no branch:
1. The checks of `CLAUDE.md` rule 9 (`git pull`, `git status`), the edit,
   `python scripts/make_backlog_html.py`,
   `pytest tests/test_docs_consistency.py`, then the changed text shown.
2. The user's OK = `Done`: the edit of step 11 in the same go.
3. The report of step 9 with one commit message. The user's OK on it: the checks of
   `CLAUDE.md` rule 9 (`python scripts/stage_backlog.py $ARGUMENTS <each ID added>`,
   `git diff --cached`), commit, `git push`.
4. Step 12.
