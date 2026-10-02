---
name: fix-item
description: Fix one bug or build one feature from a backlog file (docs/backlog*.md), by its Issue ID (e.g. P042, S1, D3).
disable-model-invocation: true
---

Fix backlog item $ARGUMENTS. Only this item: do not fix anything else, even if you see it.

## Read only this

1. The item's line: `grep -n "| $ARGUMENTS |" docs/backlog*.md` (the Issue column holds the ID).
   For a subtask (`S4.B3`) also the group lines at the top of its section.
2. The file(s) the line names, completely (for a plugin: `src/discovery/sources/passive/<plugin>.py`).

## Steps

1. If a line in **Depends on** is not `Done`, stop and tell the user.
2. Present in plain words, then wait for the user's yes:
   - **Requirement:** the line's requirement.
   - **Today:** what happens now, in one sentence.
   - **Change:** what will change.
   - **What you'll see:** the expected behavior, with the live test numbers before → after.
   - **Side effects:** anything else that changes (e.g. fewer jobs, and why).
3. If the line names a unit test, write it; it fails.
4. Make the change.
5. Test as `.claude/rules/testing.md` says. Done = the unit test (if any) passes, `pytest tests/` passes,
   the live test before and after matches the expected behavior, 2–3 jobs compared with the site.
   Not proven = not done: leave the item open.
6. Set the line's **Unit test** cell to the test's name (or `—`) and **Status** to `Done`; run
   `python scripts/make_backlog_html.py <name>` (`<name>` = the line's file without `.md`,
   e.g. `backlog-docs`).
7. Report: what changed, the evidence (command, before → after, jobs compared with URLs). Propose
   the commit message with this evidence; commit only when the user asks.
