---
name: run-error
description: Look into one source's error from the daily run (an ERR or EMPTY line), by its source name. Reports only; changes nothing.
disable-model-invocation: true
---

Look into the daily-run error of source $ARGUMENTS. Report only: no change to code, config or docs
without the user's yes. A source with a key in `config/secrets.example.yaml` spends a quota: ask
before any request to it (steps 3 and 5).

## Steps

1. **Read the error line**: the one the user pasted, else this source's entry (status, note) in the
   newest `cache/passive/run_status_<date>_<profile>.json` where its status is not OK; the file
   name gives the profile. Keep the line as written: a rerun today overwrites that entry. A company
   source (`src/discovery/sources/active/`) has no such file: ask the user for the line and the
   profile.
2. **Read the plugin** completely: `src/discovery/sources/passive/$ARGUMENTS.py` (or `active/`).
3. **Rerun that source alone**, same profile, with `SCOUT_TURSO_DATABASE=test`
   and `SCOUT_RAW_JOBS_DIR` / `SCOUT_RAW_COMPANIES_DIR` set to a temporary folder:
   - jobs: `python scripts/run_jobs.py --profile <profile> --source $ARGUMENTS --refresh`
   - companies: `python scripts/run_companies.py --profile <profile> --source $ARGUMENTS`
4. **Check the raw payload**: the rerun's lines, and for jobs the cache file
   `cache/passive/<source>_<profile>_<today>.json` (each job's `raw_data` as the site sent it).
5. **Check the site is still open**: send the plugin's request by hand: with the keyword `manager`
   when the plugin searches by keyword (every board has jobs for it), as is when it loads one page
   of every job. Jobs back: the site works; the cause is our request or our code.
   An error or no jobs: open the site's home page; the board may have moved or closed
   (`.claude/rules/testing.md` 7).
6. **Read the site's official documentation** (API docs, help pages) on what the error says: a moved
   URL, a new limit, a closed API, a key now required. A site with none (one company's careers
   page): say so. No URL or behavior is guessed.
7. **Report** in plain words: the error line; the rerun's result (same error, another one, or OK);
   what the payload shows; whether the site is open; what its docs say; the cause (our code or the
   site) with its evidence. When our code needs a change: the proposed fix as a new backlog line
   (`docs/backlog/`), every field the header lists filled; ask the user its Issue ID and Plugin cell,
   and, when its folder is under `## Done` or not in `docs/backlog/index.md`, the release that takes the folder. When
   the site failed once and the rerun is OK: no line; say so.
8. **On the user's yes**, write `docs/backlog/<folder>/<ID>.md` as the header of
   `docs/backlog/index.md` says (and the folder's line in `index.md` when it is new or moves), then run
   `python scripts/make_backlog_html.py`. The fix itself is not made.
