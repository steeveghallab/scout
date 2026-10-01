# Shared fixes (one item per chat)

The user names one item (S1 … S7, L1, L2). Do only that item. Keep the context small: read only the
files listed under the item, and the matching lines of `docs/source-audit-report.md` section 2
(`grep -n` the item's key words; do not read the whole report).

For every item: propose the change in 3–5 lines and **wait for the user's yes**; add a pytest test;
`pytest tests/ -q` passes; one live check on a DB copy (root `CLAUDE.md` rule 16) with
`--profile SGTest --source <one plugin>` (3 keywords, temp cache), run before and after the change; write the proof file `proofs/<item>.md` (command, before → after, 2–3 jobs checked, verdict); update the docs named; set the item's Status to `Done` in `order.md`, and its `G…` rows at the end of `order.md`.
No commit unless the user asks.

## S1 — Work-mode setting + hybrid only in the profile's places
- Problem: no work-mode setting; `keep_hybrid` keeps hybrid jobs anywhere for SG (201 Swiss hybrid jobs).
- Read: `src/discovery/work_mode.py`, `BaseSource._matches_profile` in `src/discovery/base.py`, `config/config.example.yaml` (profile part).
- Ask the user first: setting name and values (e.g. `work_modes: [remote, hybrid, onsite]`).
- Docs: `config/CLAUDE.md`, `config.example.yaml`, root `CLAUDE.md` "Keep filter".

## S2 — Language keep rule
- Problem: `profile["languages"]` is read by nothing; SG keeps 231 German ads.
- Read: `_matches_profile` / `run()` language lines in `base.py`, `src/discovery/language.py` (function list only).
- Ask the user first: are Catalan ads kept for a Barcelona profile? Undetected language → kept.
- Docs: root `CLAUDE.md` "Keep filter", `config/CLAUDE.md`.

## S3 — Remote jobs limited to other countries
- Problem: ~2,000 SG remote jobs are "US only", "Canada", etc.
- Read: `_matches_profile` in `base.py`, `work_mode.py`.
- Build: country of residence from the first city (Barcelona → Spain), one region table (EU, Europe, EMEA …);
  a remote job naming only other countries is dropped; unknown → kept. The run prints "Profile SG: lives in Barcelona, Spain".
- Also build: a profile setting for how far remote reaches (e.g. Spain only / Europe / worldwide), read through one shared helper;
  plugins with country editions (careerjet `locale_code`, indeed…) use it to choose which countries they search for remote jobs.
- Ask the user first: the setting's name and values, and the default when a profile has none.
- Docs: root `CLAUDE.md` "Keep filter" and "Profile system", `src/discovery/CLAUDE.md`, `config/CLAUDE.md`, `config.example.yaml`.

## S4 — Shared "since last run" helper
- Problem: only infojobs_api uses `since_date`; no one-month first-run default.
- Read: `since_date` / `fetch_completed` lines in `base.py` and `scripts/run_jobs.py`; the group lines at the top of "S4 subtasks" in `order.md`.
- Build, in `src/discovery/base.py` only (no plugin, no change to `run_jobs.py`, which already reads and writes `source_runs`):
  - `fetch_since()`: the profile's last complete run of the source (`since_date`), else today − `network.first_run_days`; prints one line with the date and where it comes from.
  - `mark_fetch_complete()`: sets `fetch_completed`; a plugin calls it only when it read every page.
  - `days_since()` (group B: number of days to send) and `pick_window(choices)` (group C: smallest choice that reaches the date, none if older than the largest).
  - Config key `network.first_run_days: 30` in `config.yaml` and `config.example.yaml`.
- Test (no fetch): pytest with a fake plugin, a temporary database and the real `run_jobs.py` read/write functions: no date stored → today − 30, complete → today written; date stored → that date, not complete → date unchanged; rerun after a complete run → today. Plus `days_since` / `pick_window` cases. Replaces the live check for this item; each plugin gets its live check in its subtask. Proof `proofs/S4.md` says so.
- Docs: `src/discovery/CLAUDE.md` (how a plugin uses the helper), root `CLAUDE.md` (`source_runs` paragraph: helper + first-run default, list of plugins using it), `config/CLAUDE.md`, `config.example.yaml`.
- Subtasks: the 54 lines under "S4 subtasks" in `order.md` (one per plugin, grouped A–E). Rate-limited plugins (adzuna, infojobs_api, remotive) last.
- Status: subtask S4.0 (this shared code) is `Done` when its test passes. S4, G10, G16 and G17 stay open until S4.0 and the 54 plugin subtasks are `Done`; then mark them `Done`.

## S5 — Shared page loop with "page limit reached"
- Problem: plugins stop at `max_pages` silently.
- Read: `__init__` and `run()` of `base.py`, the status record in `run_jobs.py` (`grep -n note`).
- Build: helper or flag a plugin sets when it stops at the ceiling; the run status shows it.

## S6 — SUSPECT means 0 raw records
- Problem: SUSPECT = 0 kept (paradigma_digital SUSPECT every run); `MIN_EXPECTED_RESULTS` read by nothing; no "may be broken" counter although docs say so.
- Read: status lines of `scripts/run_jobs.py` (`grep -n SUSPECT`).
- Ask the user: build the consecutive-SUSPECT counter, or remove it from the docs.

## S7 — Timeouts from the real config
- Problem: `config.yaml` has `timeouts.api_seconds`; the code reads `network.timeout_api`.
- Read: `grep -n timeout src/discovery/base.py config/config.example.yaml`. Ask the user which key name to keep.

## L1 — Adzuna rotation + daily budget
- Read: `src/discovery/sources/passive/adzuna.py`, `_record_adzuna_quota` in `scripts/run_jobs.py`,
  report section 6 table (`grep -n "Adzuna (250" docs/source-audit-report.md`, ~25 lines).
- Ask the user: share of the quota, countries, pages. Also add `max_days_old` (S4).

## L2 — Apify budget
- Read: `src/discovery/sources/passive/infojobs_api.py`, report section 6 Apify table (~15 lines).
- Ask the user: share per day, jobs per keyword. First measure the real cost per job again.

## S8 — One shared list of site rate limits
- Problem: no list of site limits; 9 plugins read `network.scraper_delay_seconds` themselves, others wait nothing.
- Read: `grep -n "delay" src/discovery/base.py scripts/run_jobs.py`.
- Build: one list (domain → seconds between requests) in one place, and a `base.py` helper that waits by it.
  Plugins adopt it in their own R11 issue chat.
