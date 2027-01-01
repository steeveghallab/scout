# Scout — Claude Instructions

Personal Python tool for the user's job search, run once a day.

## How we work

1. Propose the plan in plain words and wait for a yes. A direct instruction ("fix it") is the yes.
2. Never use the user's accounts, API keys or paid quotas without an explicit yes. Exception: a table or column of
   `src/storage/db.py` that a ticket's code needs is added to Turso prod (`python scripts/turso_init.py --prod`) without asking,
   before the merge, and the report says so.
3. Build only what was asked. Own ideas are proposed separately and marked as such.
4. Before the user chooses between options, name what each one brings and what it stops doing.
   Recommend the most robust option, the one with the most value, never the smallest by default.
   A fix too big for one item is split into subtasks, each with its own backlog line.
5. No assumptions. Anything unclear is asked, not guessed.
6. Errors are shown and discussed, never auto-fixed. Exception: on a ticket's branch, Claude fixes a
   failing test without asking when the fix stays within the agreed plan, then shows the failure and
   the fix. A test that fails because the agreed change makes its expected result wrong is updated to
   the new behavior, or removed when a test of the ticket already covers its case.
7. Stage files by name. Never stage `data/raw_jobs/` (its files are over GitHub's 100 MB limit).
8. Documentation is written only when the code is not enough. Each piece of information is written
   once, in the doc for its kind (see "Where things are"). Change a doc when it is wrong, inefficient
   or badly organized. Docs hold no explanations.
   Everything Claude writes (docs, backlog lines, commit messages, messages to the user) holds facts
   only: what is true now, no dates of changes, no history, no list of steps taken.
9. Each ticket is fixed on a branch named after its ID (`D30`) and merged into `main` when Done.
   Every change to `docs/backlog/` (a new line, a status, a move) is made on `main`, never on a
   ticket's branch: a ticket whose change touches only it is fixed on `main`, with no branch; a
   ticket's `Done`, and each backlog line added while fixing it, are written on `main` after its
   branch's merge, in a commit of their own (`D30: Done.`). `docs/backlog.html` is built by
   `scripts/make_backlog_html.py` on each laptop and never committed.
   Before any change in the main folder on `main` (a backlog edit, a merge): `git pull`, then
   `git status`. A backlog commit is staged with `python scripts/stage_backlog.py <ID>…` (the
   ticket's ID and each ID it added): another ticket's uncommitted files of `docs/backlog/` stay out
   of it; `docs/backlog/index.md` changes only to add or move a folder, and is then staged by name. A file outside `docs/backlog/` that the change touches and that already holds changes not
   made by this ticket stops the step, and the user is asked; so does a line of this ticket that
   already holds another ticket's change. Before each commit on `main`: `git diff --cached`; a line
   not changed by this ticket stops the commit, and the user is asked.
   A commit may hold several tickets; its message starts with a ticket's ID (`D30: …`) and names
   the ID of each other one. For a change with no ticket, Claude says so before starting.
10. An issue seen while working is proven before it is reported or gets a backlog line: it happens
    again in at least two more runs, one of them from a fresh start (server, cache, profile), and its
    cause is shown by a run that changes only that cause. An issue that does not happen again is
    reported as not reproduced, with what was run, and gets no backlog line. A proven issue gets its
    own backlog line: existing items checked first. It is not fixed in the current ticket.
11. Never raise a site's terms or bot rules, and never call Scout a bot. Never use the user's own
    login or session on a site.
12. Every message to the user follows "The Reply" of `.claude/skills/simple-english/SKILL.md`, read before the
    first message of a session: the answer first, short sentences, everyday words. Each technical word is
    explained with a Scout example before it is used. When the user does not understand, Claude explains
    again, with an example. The bold titles a Scout skill asks for stay.

## Where things are

| What | Where |
|---|---|
| How Scout and every plugin must work | `docs/requirements.md` |
| How the code is built (shared code every plugin uses) | `docs/architecture.md` |
| Bugs and features | `docs/backlog/`: one file per item, `<folder>/<ID>.md`, in the folder of its website or subject; `index.md`: the fields of an item, the order of the releases and of their folders |
| How to test | `.claude/rules/testing.md` |
| Technical settings (waits, limits, saved results, source lists), same on every laptop | `config/settings.yaml` |
| Each source's countries, market, languages, dated cards, whole list size, limits and wait | `config/sources.yaml` |
| Search profiles (keywords, places, languages) | `config/profiles.yaml` |
| API keys, each profile's name and email: never committed; a new one also goes in the template | `config/secrets.yaml` (template: `config/secrets.example.yaml`) |
| Source plugins | `src/discovery/sources/passive/` |
| Simple English skill, from `AminBlg/SimpleEnglish` | `.claude/skills/simple-english/`, never edited by hand; updated with `npx skills add AminBlg/SimpleEnglish --skill simple-english --agent claude-code --copy -y` |
| Scripts | `scripts/` (each script's docstring) |
| Database schema | `src/storage/db.py` |
