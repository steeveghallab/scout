---
name: build-item
description: Build one new feature or improvement from the backlog's V lines (docs/backlog/), by its Issue ID (e.g. V1.3, V5).
disable-model-invocation: true
---

Build backlog item $ARGUMENTS. Only this item. When the most robust build also builds another
backlog item, propose doing both on this branch, one commit per item, each with its own test.

## Read only this

1. The item's index line: `grep -n "| $ARGUMENTS |" docs/backlog/index.md` (the ID column holds
   the ID). Its ID starts with `V`; if not, stop and tell the user to use `/fix-item`.
   For a subtask `V<n>.<m>` also its parent line `V<n>` (same grep).
2. The item's line: `docs/backlog/$ARGUMENTS.md`.
3. The index line of each item in its **Depends on** cell (same grep, one per ID).
4. The file(s) the line names, completely (those that exist).
5. The item(s) of section 6 of `docs/requirements.md` its Requirement cell names; R1–R13 only when it
   names them.
6. `docs/architecture.md`, only when **Files** names a file of `src/` or `scripts/`.
7. `.claude/rules/testing.md`.

## What it is about

Every message that presents the item (steps 2, 3 and 4) starts with this section:
- Written for someone who doesn't know the code.
- Says what things are in everyday words ("job websites", not "sources").
- Short bullets, one idea each.
- No IDs, file names, code words or project terms.
- Says what goes wrong today, why it matters, and what is different after.

## Steps

1. If a line in **Depends on** is not `Done`, stop and tell the user.
2. If **Status**, or a cell needed to work (**Files**, **Proposed fix**, **Test live**, **Unit test**),
   says `To define`: stop, name the cells and propose their content. After the user's yes, write it
   in `docs/backlog/$ARGUMENTS.md` and its index line, then continue.
3. Present in plain words, then wait for the user's yes:
   - **Requirement**, **Today**, **Proposed fix**, **Expected behavior** (in words, no numbers),
     **Test live**, **Unit test**: the line's cells, explained.
   - **Side effects:** anything else that changes or can break.
   - **Cleanup:** code the change makes useless anywhere (unused imports, duplicated or dead
     lines), and dead or duplicated code in the files the change touches. Part of this item, not a
     backlog line. It changes no behavior; `npm test` and the tests the push runs prove it. `—`
     when there is none.
   - **What it stops doing.**
   - **Cost:** each free-plan limit the change uses (Turso, Vercel, GitHub), read now from the official
     limits page.
4. If the line turns out too big or wrong: stop, say why, and propose its split as new `V<n>.<m>`
   lines. Never grow the item.
5. From `main`: `git worktree add .claude/worktrees/$ARGUMENTS -b $ARGUMENTS`; copy
   `config/secrets.yaml` into it; run `npm ci` in its `site/`. From here on, every read, edit
   and test happens inside `.claude/worktrees/$ARGUMENTS`.
   If **Files** is `— (done by the user)`: no code. Read the official docs now (current year), then
   give the user numbered steps, one action each; wait for each step; then check **Expected
   behavior** with the user. Never create an account, add a payment method, or use a key or quota
   for the user. Go to step 10.
6. Write the test first:
   - A `.py` file of `src/` or `scripts/`: as `testing.md` says.
   - A TypeScript file (site): the test the line names. When `testing.md` has no rule for
     it: stop, ask the user how to test it, and propose that rule as a new backlog line (not in this
     item).
7. If the line names a live test, run it, only on the test profile `testing.md` rule 5 names, with `SCOUT_TURSO_DATABASE=test`
   (`testing.md` rule 7), and keep the result: this is "before".
8. Make the change, then the cleanup of step 3. Both go in the item's commit. A new key goes in
   `config/secrets.yaml` and its empty field in `config/secrets.example.yaml`; GitHub and Vercel
   keys in their own settings; never committed.
9. Test. `Done` = the test of step 6 passes, and the live test, run again, has its "after" matching
   the After of **Expected behavior**; then check the Turso prod database got no test write (`testing.md` rule 7).
   When **Test live** and **Unit test** are both `—`: show the changed text; `Done` = the user's OK.
   Not proven = not done: leave the item open.
10. Report in plain words, facts only: what Scout now does differently, then the evidence, each piece
    explained in one sentence. Propose the two commit messages: the code's, starting with the ID, and
    step 11's (`$ARGUMENTS: Done.`, naming each backlog line added while building). The user's OK
    covers both. It means: commit the files by name in the worktree, then `git rebase main` in it,
    `(cd .claude/worktrees/$ARGUMENTS && git push origin $ARGUMENTS)`: its hook runs the tests its changed files can affect. A refused push stops here: show the
    failure; nothing is merged; the user chooses what follows. Then, in the main folder,
    `git merge --ff-only $ARGUMENTS`, `git push`, `git push origin --delete $ARGUMENTS`,
    `git worktree remove .claude/worktrees/$ARGUMENTS`, `git worktree prune`, then `git branch -d` each
    branch `git branch --merged main` lists, except `main`. A branch another worktree uses stays: never
    `-D`. If `--ff-only` refuses because `main` moved: `git push origin --delete $ARGUMENTS`, then the
    rebase and the branch's push again.
11. In the main folder, on `main`: in `docs/backlog/$ARGUMENTS.md`, set **Unit test** to the test's
    name (`—` when no code changed) and **Status** to `Done`; in its index line, **Status** to `Done`,
    the line staying in its release (`/finish-release` moves it to `## Done`); write each backlog line
    added while building, under its own ID; run `python scripts/make_backlog_html.py` and
    `pytest tests/test_docs_consistency.py`; commit the files by name with step 10's message,
    `git push`.
12. End the report, and each message after it, with: next: `/clear`.
