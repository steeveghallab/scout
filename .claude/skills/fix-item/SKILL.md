---
name: fix-item
description: Fix one bug or build one feature from a backlog (docs/backlog/), by its Issue ID (e.g. P042, S1, D3).
disable-model-invocation: true
---

Fix backlog item $ARGUMENTS. Only this item. When the most robust fix also fixes another backlog
item, propose doing both on this branch, one commit naming each item, each with its own test.

## Read only this

1. The item's index line: `grep -n "| $ARGUMENTS |" docs/backlog/index.md` (the ID column holds
   the ID), and its backlog `<name>`: the last line above it in `grep -n "<!-- " docs/backlog/index.md`
   (`<!-- <name> -->`).
   For a subtask (`S4.B3`) also the group lines at the top of its section in `docs/backlog/index.md`.
2. The item's line: `docs/backlog/$ARGUMENTS.md`.
3. The index line of each item in its **Depends on** cell (same grep, one per ID).
4. The file(s) the line names, completely (for a plugin: `src/discovery/sources/passive/<plugin>.py`).
5. For a line of backlog `backlog`: the section of `docs/requirements.md` its Requirement cell names,
   the section "Requirements for every plugin" of `docs/requirements.md`, and `docs/architecture.md`.
6. `.claude/rules/testing.md`.

## What it is about

Every message that presents the item (step 2) starts with this section:
- Written for someone who doesn't know the code.
- Says what things are in everyday words ("job websites", not "sources").
- Short bullets, one idea each.
- No IDs, file names, code words or project terms.
- Says what goes wrong today, why it matters, and what is different after.

## Steps

1. If a line in **Depends on** is not `Done`, stop and tell the user.
2. Present in plain words:
   - **Requirement**, **Today**, **Proposed fix**, **Expected behavior** (in words, no numbers),
     **Test live**, **Unit test**: the line's cells, explained. When the change touches a `.py` file
     of `src/` or `scripts/` and **Unit test** is `—`: the unit test to write.
   - **Side effects:** anything else that changes or can break (e.g. fewer jobs, and why).
   - **Cleanup:** code the change makes useless anywhere (unused imports, duplicated or dead
     lines), and dead or duplicated code in the files the change touches. Part of this item, not a
     backlog line. It changes no behavior; the push's `pytest tests/` proves it. `—` when there is
     none.
3. From `main`: `git worktree add .claude/worktrees/$ARGUMENTS -b $ARGUMENTS`, then copy
   `config/secrets.yaml` into `.claude/worktrees/$ARGUMENTS/config/`. From here on, every read, edit
   and test happens inside `.claude/worktrees/$ARGUMENTS`, with its `cd` in brackets
   (`(cd .claude/worktrees/$ARGUMENTS && …)`): the session's own folder stays the main folder, or
   Windows refuses to delete the worktree folder in step 8. Every run of Scout in it sets
   `SCOUT_PLACES_DB` to the main folder's `cache/places/places.sqlite` (absolute path), so the place
   data is never downloaded again. When the change touches a `.py` file of `src/` or
   `scripts/`, write its unit test as `testing.md` 1 says: the one the line names, or the one of step 2.
4. If the line names a live test, run it as `testing.md` says and keep the result: this is "before".
5. Make the change, then the cleanup of step 2. Both go in the item's commit.
6. Test. `Done` = the unit test of step 3 passes, and the live test the line names, run again, has
   its "after" matching Expected behavior.
   When Test live and Unit test are both `—`: show the changed text; `Done` = the user's OK.
   Not proven = not done: leave the item open.
7. In `docs/backlog/$ARGUMENTS.md`, set its **Unit test** cell to the test's name (`—` only when no
   `.py` file of `src/` or `scripts/` changed) and
   **Status** to `Done`; in its index line, **Status** to `Done`; run
   `python scripts/make_backlog_html.py <name>` (`<name>` = its backlog, e.g. `backlog-docs`).
8. Report in plain words, facts only, no list of the steps taken: what Scout now does differently;
   then the evidence (`testing.md` item 9), each piece explained in one sentence. Propose the
   commit message: the same facts, no history. The user's OK means: commit the files by name in the
   worktree, then `(cd .claude/worktrees/$ARGUMENTS && git rebase main)`; in the main folder,
   `git push origin $ARGUMENTS`: its hook runs `pytest tests/`. A refused push stops here: show the
   failure; nothing is merged; the user chooses what follows. Then, in the main folder,
   `git merge --ff-only $ARGUMENTS`, `git push`, `git push origin --delete $ARGUMENTS`,
   `git worktree remove .claude/worktrees/$ARGUMENTS`, `git worktree prune`, then `git branch -d` each
   branch `git branch --merged main` lists, except `main`. If the worktree folder is still there after
   `git worktree remove`, run `rmdir` on it from the main folder and say so in the report.
   A branch another worktree uses stays:
   never `-D`. A backlog line added while fixing is committed in the same go, under its own ID. If
   `--ff-only` refuses because `main` moved: `git push origin --delete $ARGUMENTS`, then the rebase
   and the branch's push again.
9. End the report, and each message after it, with: next: `/clear`.
