---
name: grill
description: Do a backlog ticket that only checks something (Proposed fix starts with "Check only."), by its ID (e.g. D143.2): check, ask the user one question at a time, then write the small tickets they choose.
disable-model-invocation: true
---

Check backlog item $ARGUMENTS. Change nothing in Scout except `docs/backlog/`. No worktree, no branch.

1. In the main folder, on `main`: `git pull`, `git status`.
2. Read `docs/backlog/*/$ARGUMENTS.md`, then only the files and pages its questions need. Not
   `.claude/rules/testing.md`, not a file's history, unless a question needs it. Search
   `docs/backlog/` (`grep`), never read it whole.
   - **Proposed fix** does not start with "Check only.": stop, name `/fix-item` (`/build-item` for a V line).
   - A line in **Depends on** is not `Done`: stop, say which one.
3. Do the check. Measure; what is not measured is said to be unknown.
4. Ask the user what only they can decide; find the rest yourself. First the questions whose answer
   changes the others. One question per message, then wait. Each question has:
   - what the check found, in one or two short sentences;
   - the question, in everyday words: no code names, no file names, no IDs;
   - two or three answers, each with what it changes and what it stops doing;
   - the recommended answer, and why. "Yes" accepts it.

   An answer can change the next question. A question the user does not understand is asked again with
   an example. When nothing is unclear, show all the answers in a few lines and ask if they are right.
5. After their yes, show a short numbered list of small tickets: one line each, what the user will
   notice, and which one must come first. Each is useful alone and small enough for one chat. Name an
   existing ticket that already covers one. The user chooses; none is a valid choice.
6. After the user's choice, write the chosen tickets as the header of `docs/backlog/index.md` says. In
   the item's file, add at the end of **Proposed fix** each answer, with the choices
   refused and why; set its **Status** to `Done` and its **Release** to the number of the
   release that lists its folder in `docs/backlog/index.md`. Run
   `python scripts/make_backlog_html.py` and `pytest tests/test_docs_consistency.py`. Show the tickets
   written and the commit message (`$ARGUMENTS: Done.`, naming each new ID).
7. After the user's OK: the checks of `CLAUDE.md` rule 9,
   `python scripts/stage_backlog.py $ARGUMENTS <each new ID>`, `git diff --cached`, commit, `git push`.
   End with: next: `/clear`.
