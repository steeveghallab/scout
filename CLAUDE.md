# Scout — Claude Instructions

Personal Python tool for the user's job search, run once a day. It fetches every job board source
into `data/raw_jobs/<profile>/` and `data/scout.db`, and lists companies to target into
`data/raw_companies/<profile>/`.

**Daily command:** `python scripts/daily.py --profile <name>` (`--no-commit`, `--dry-run`).

## How we work

1. Propose the plan in plain words and wait for a yes. A direct instruction ("fix it") is the yes.
2. Never use the user's accounts, API keys or paid quotas without an explicit yes.
3. Build only what was asked. Own ideas are proposed separately and marked as such.
4. Before the user chooses between options, name what each one stops doing.
5. No assumptions. Anything unclear is asked, not guessed.
6. When two docs disagree, tell the user, the user decides, then fix the doc.
7. Errors are shown and discussed, never auto-fixed.
8. Stage files by name. After `git pull`, run `scripts/db_restore.py` first. If the
   database dump refuses because both laptops changed it, the user chooses; never `--force`.
9. Documentation is simple: each piece of information is written in only one place. Change a doc
   when it is wrong, inefficient or badly organized. Technical information the code itself does
   not show goes in `docs/architecture.md`, and only that. Facts only: no dates, history or explanations.

## How we build

10. Every bug or feature follows the template in `docs/backlog.md`. Done = its unit test passes
    (a line names one only when needed) and its live test matches the expected behavior (`.claude/rules/testing.md`).
11. No hardcoded values: keywords, places, limits, timeouts and keys come from the config files.
    A new setting goes in `config/settings.yaml`; a new secret also in `config/secrets.example.yaml`.
12. Every external record keeps its full raw data (`raw_data`, never trimmed).
13. Never drop a job because of its title. Never exclude a source; a broken one is fixed.
14. `date_posted` = the latest publication date seen. Times are stored in UTC; date-only
    comparisons use the local calendar date.
15. Cache first: check the cache before fetching. Cache only an OK response with ≥ 1 record.
16. One profile never touches another's data: its own folders, cache and database rows.
17. A source error never stops the run: print it clearly and continue. Suspect our own code first;
    "impossible" needs the official docs and a live test as proof. Legitimate routes only: no
    defeating captchas or anti-bot checks.

## Where things are

| What | Where |
|---|---|
| How Scout and every plugin must work | `docs/requirements.md` |
| How the code is built (shared code every plugin uses) | `docs/architecture.md` |
| Bugs and features | `docs/backlog*.md` |
| How to test | `.claude/rules/testing.md` |
| Technical settings (waits, limits, saved results, source lists), same on every laptop | `config/settings.yaml` |
| Search profiles (keywords, places, languages) | `config/profiles.yaml` |
| API keys, each profile's name and email: never committed | `config/secrets.yaml` (template: `config/secrets.example.yaml`) |
| Source plugins | `src/discovery/sources/passive/` (shared code: `src/discovery/base.py`) |
| Scripts | `scripts/` (each script's docstring) |
| Database schema | `src/db.py` |
