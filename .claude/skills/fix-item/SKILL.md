---
name: fix-item
description: Fix one bug or build one feature from a backlog file (docs/backlog*.md), by its Issue ID (e.g. P042, S1, D3).
disable-model-invocation: true
---

Fix backlog item $ARGUMENTS. Only this item: do not fix anything else, even if you see it.

## Read only this

1. The item's line: `grep -n "| $ARGUMENTS |" docs/backlog*.md` (the Issue column holds the ID).
   For a subtask (`S4.B3`) also the group lines at the top of its section.
2. The line of each item in its **Depends on** cell (same grep, one per ID).
3. The file(s) the line names, completely (for a plugin: `src/discovery/sources/passive/<plugin>.py`).
4. For a line of `backlog.md`: the section of `docs/requirements.md` its Requirement cell names,
   the section "Requirements for every plugin" of `docs/requirements.md`, and `docs/architecture.md`.
5. `.claude/rules/testing.md`.

## Steps

1. If a line in **Depends on** is not `Done`, stop and tell the user.
2. Present in plain words, then wait for the user's yes:
   - **Requirement**, **Today**, **Proposed fix**, **Expected behavior** (in words, no numbers),
     **Test live**, **Unit test**: the line's cells, explained.
   - **Side effects:** anything else that changes or can break (e.g. fewer jobs, and why).
3. If the line names a unit test, write it; it fails.
4. If the line names a live test, run it as `testing.md` says and keep the result: this is "before".
5. Make the change.
6. Test. `Done` = the tests the line names pass: the unit test, and the live test run again, its
   "after" matching Expected behavior. `pytest tests/` passes after any code change.
   When Test live and Unit test are both `—`: show the changed text; `Done` = the user's OK.
   Not proven = not done: leave the item open.
7. Set the line's **Unit test** cell to the test's name (or `—`) and **Status** to `Done`; run
   `python scripts/make_backlog_html.py <name>` (`<name>` = the line's file without `.md`,
   e.g. `backlog-docs`).
8. Report in plain words, facts only, no list of the steps taken: what Scout now does differently;
   then the evidence (`testing.md` item 9), each piece explained in one sentence. Propose the
   commit message: the same facts, no history; commit only when the user asks.
