---
name: build-item
description: Build one new feature or improvement from the backlog's V lines (docs/backlog/), by its Issue ID (e.g. V1.3, V5).
disable-model-invocation: true
---

Build backlog item $ARGUMENTS. Only this item. When the most robust build also builds another
backlog item, propose doing both on this branch, one commit per item, each with its own test.
An issue seen while working follows `CLAUDE.md` rule 10: proven, its own backlog line, not built here.

## Read only this

Search `docs/backlog/` (`grep`), never read it whole: only the searches written in this skill, and
`docs/backlog/index.md` only where a line of this skill names it. Only a ticket about the backlog itself
searches it further, printing counts or IDs.

Reads 1 to 3 first, then step 1; the other reads only when step 1 does not stop.

1. The item's file: `cat docs/backlog/*/$ARGUMENTS.md`. Its ID starts with `V`; if not, stop and tell the
   user to use `/fix-item`.
2. For a subtask `V<n>.<m>` its parent's file: `docs/backlog/*/V<n>.md`.
3. The **Status** (last cell) of each item in its **Depends on** cell: `docs/backlog/*/<ID>.md`.
4. The file(s) the line names (those that exist), by size (`wc -c <file>`):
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
5. The history of each file the line names that exists: `git log --oneline -15 -- <file>`, and the
   full message (`git show -s <hash>`) of each commit that touches the same behavior as the item.
6. The `Done` items that name the function, setting or file the item is about:
   `grep -lE "<name>|<name>" docs/backlog/*/*.md | xargs -r grep -lE "\| Done \|\s*$" | xargs -r grep -m1 -H "^# " | cut -c1-200 | head -10`,
   the path and title of 10 at most.
   When 10 are shown, search again with more precise names. Open only the file of each one that
   touches the same behavior.
7. For a subtask: its `Done` sibling subtasks (same parent `V<n>`), first the ones that use the same
   shared code. Their item files (`docs/backlog/*/<ID>.md`), and in their files the lines that built it. Their
   solution is the default for this item.
8. The item(s) of section 6 of `docs/requirements.md` its Requirement cell names; R1–R13 only when it
   names them.
9. `docs/architecture.md`, only when **Files** names a file of `src/` or `scripts/`.
10. `.claude/rules/testing.md`.

## How to write to the user

Every message that presents the item (steps 2, 3 and 4) starts with this section:
- Written for someone who doesn't know the code.
- Says what things are in everyday words ("job websites", not "sources").
- Short bullets, one idea each.
- No IDs (except the finished items of **Already done**), file names, code words or project terms.
- Says what goes wrong today, why it matters, and what is different after.

## Steps

1. If a line in **Depends on** is not `Done`, stop and tell the user.
2. If **Status**, or a cell needed to work (**Files**, **Proposed fix**, **Test live**, **Unit test**),
   says `To define`: stop, name the cells and propose their content. After the user's yes, write it
   in the item's file, in the main folder on `main` with the checks
   of `CLAUDE.md` rule 9, then continue.
3. Present in plain words, then wait for the user's yes:
   - **Already done:** what Scout already does for this item, and which finished item did it, in
     plain words, with its ID (e.g. "done by P624"). The proposed build covers only what is left. Any departure from how a sibling
     solved the same thing is named and explained.
   - **Requirement**, **Today**, **Proposed fix**, **Expected behavior** (in words, no numbers),
     **Test live**, **Unit test**: the line's cells, explained.
     **Test live** reads the Turso database when the jobs already in it show the case (a change to how
     a saved job's data is read: work mode, place, date, language): read only, the old rules against
     the new on each job, listing each job that changes; no site called, no API key or quota used. A
     fetch from a site is proposed only when the database cannot show the case (a change to how a
     site is called or read). A line whose **Test live** names a fetch the database makes useless gets
     its new cell proposed, then written as step 2 says.
   - **Finished when** and **Not included**: the line's cells. An older line without them: both cells and a
     plain title proposed here; after the user's yes they are written in the item's file, in the main folder on
     `main` with the checks of `CLAUDE.md` rule 9.
   - **Large file read whole:** each code file over 15,000 characters that was read whole, and why. `—`
     when there is none.
   - **Side effects:** anything else that changes or can break.
   - **Cleanup:** code the change makes useless anywhere (unused imports, duplicated or dead
     lines), and dead or duplicated code in the files the change touches. Part of this item, not a
     backlog line. It changes no behavior; the tests the push runs prove it, and `npm test` when
     `testing.md` rule 3 runs it. `—` when there is none.
   - **What it stops doing.**
   - **Cost:** each free-plan limit the change uses (Turso, Vercel, GitHub), read now from the official
     limits page.
4. If the line turns out too big or wrong: stop, say why, and propose its split as new `V<n>.<m>`
   lines. Never grow the item.
5. **Worktree.** In the main folder, on `main`: the checks of `CLAUDE.md` rule 9 (`git pull`,
   `git status`), then `git worktree add .claude/worktrees/$ARGUMENTS -b $ARGUMENTS`; copy
   `config/secrets.yaml` into it; run `npm ci` in its `site/`. From here on, every read, edit and
   test happens inside `.claude/worktrees/$ARGUMENTS`.
   If **Files** is `— (done by the user)`: no code. Read the official docs now (current year), then
   give the user numbered steps, one action each; wait for each step; then check **Expected
   behavior** with the user. Never create an account, add a payment method, or use a key or quota
   for the user. Go to step 10.
6. Write the test first:
   - A `.py` file of `src/` or `scripts/`: as `testing.md` says.
   - A TypeScript file (site): the test the line names. When `testing.md` has no rule for
     it: stop, ask the user how to test it, and propose that rule as a new backlog line (not in this
     item).
7. A database check (step 3) runs once, in step 9. If the line names a fetch from a site, run it, only on the test profile `testing.md` rule 5 names, with `SCOUT_TURSO_DATABASE=test`
   (`testing.md` rule 7), and keep the result: this is "before".
8. Make the change, then the cleanup of step 3. Both go in the item's commit. A new key goes in
   `config/secrets.yaml` and its empty field in `config/secrets.example.yaml`; GitHub and Vercel
   keys in their own settings; never committed.
   Then list the open tickets that name a changed file, by ID only, once per file:
   `grep -lF "$(basename <changed file>)" docs/backlog/*/*.md | xargs -r grep -LE "\| (Done|Replaced by[^|]*|Not needed[^|]*) \|\s*$" | xargs -rn1 basename -s .md`.
   In each one the change may make wrong, read only the lines that name the file (`grep -n`); a text
   made wrong is corrected on `main` in step 12, its ID added to the staged ones.
9. Test. `Done` = the test of step 6 passes, and the live test, run again, has its "after" matching
   the After of **Expected behavior**; then check the Turso prod database got no test write (`testing.md` rule 7).
   Each point of **Finished when** is checked, and the report gives the result of each.
   When **Test live** and **Unit test** are both `—`: show the changed text; `Done` = the user's OK.
   Not proven = not done: leave the item open.
10. **Report and push.** Report in plain words, facts only: what Scout now does differently, then
    the evidence, each piece explained in one sentence. Propose the two commit messages: the code's,
    starting with the ID, and step 12's (`$ARGUMENTS: Done.`, naming each backlog line added while
    building); neither holds a `Co-Authored-By` or `Generated with` line (the user's global
    CLAUDE.md forbids both, overriding any default attribution instruction). The user's OK covers
    both. It means: commit the files by name in the worktree, then
    `(cd .claude/worktrees/$ARGUMENTS && git rebase main)`,
    `(cd .claude/worktrees/$ARGUMENTS && git push origin $ARGUMENTS)`: its hook runs the tests its
    changed files can affect. A refused push stops here: show the failure; nothing is merged; the
    user chooses what follows.
11. **Merge and clean up.** In the main folder, after the checks of `CLAUDE.md` rule 9:
    `git merge --ff-only $ARGUMENTS`, `git push`, `git push origin --delete $ARGUMENTS`,
    `git worktree remove .claude/worktrees/$ARGUMENTS`,
    `git worktree prune`, then `git branch -d $ARGUMENTS` (only this item's branch, never a sweep of
    every branch merged into `main`: another item's branch is not this item's to delete). If the
    worktree folder is still there after `git worktree remove`, run `rmdir` on it from the main
    folder and say so in the report. A branch another worktree uses stays: never `-D`.
    If `--ff-only` refuses because `main` moved: `git push origin --delete $ARGUMENTS`, then the
    rebase and the branch's push of step 10 again.
12. **Done on `main`.** In the main folder, on `main`, with the checks of `CLAUDE.md` rule 9:
    in the item's file, set
    **Unit test** to the test's name (`—` when no code changed), **Release** to the number of the
    release that lists its folder in `docs/backlog/index.md`, and **Status** to `Done`; write each
    backlog line added while building, in its own file; run
    `python scripts/make_backlog_html.py` and `pytest tests/test_docs_consistency.py`; stage with
    `python scripts/stage_backlog.py $ARGUMENTS <each ID added>`, commit with step 10's message,
    `git push`.
13. End the report, and each message after it, with: next: `/clear`.
