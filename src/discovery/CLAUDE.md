# src/discovery — Passive Track Fetchers

## Plugin pattern

One `.py` file per source in `sources/passive/`, auto-loaded. A plugin subclasses `BaseSource`
(`base.py`), implements `fetch(profile)` (raw records, saved with `_save_cache()`) and
`normalize(raw)` (one job dict), and sets at module level:

| Attribute | Meaning |
|---|---|
| `SOURCE_NAME` | Unique id: `--source`, cache file names, logs |
| `SOURCE_TIER` | `core` / `best_effort` / `experimental` — a label only, every source runs |
| `NEEDS_BROWSER` | Needs Playwright (`browser.fetch_rendered()`) |

What each plugin does (endpoint, limits, quirks) → its own docstring. Active-track sources →
`sources/active/CLAUDE.md`.

## What `normalize()` must return

- `title, url, location, remote, salary_min, salary_max, salary_currency, posting_language,
  date_posted, description`, the contact fields (`apply_url`, `contact_email`, `contact_name`,
  `contact_phone`, `null` when absent) and `raw_data` (the complete original record).
- `remote` and `location` without the job page: `run()` calls `normalize()` once with job pages
  off to apply the keep filter, then again for kept jobs only.
- `remote`: `True` only when the posting says so. Salary: `self._parse_salary_range(text)`, `null`
  when not parseable — never guess.
- `description`: from the payload if there, else `self._fetch_description(url)` (reuses saved
  descriptions; also reads the page's publication date). Strip HTML with `self._clean_description()`.
- `date_posted`: wherever the site shows it; helpers in `dates.py` (`relative_date`, `date_value`).
  A date only on the job page → `DATE_FROM_DETAIL = True` (+ `DETAIL_DATE_FIELDS` if named differently).
- `posting_language`: `run()` detects it from the ad's words; the plugin's value is only the
  fallback for too little text.
- Hybrid vs full remote from the ad's words: `work_mode.work_mode()`.

## Since last run

`self.fetch_since()` = first publication day to fetch (the profile's last complete fetch of the
source, else today − `network.first_run_days`). `self.days_since()` for a site that takes a number
of days; `self.pick_window(choices)` for fixed "last N days" choices (`None` = no filter).
Call `self.mark_fetch_complete()` only after every page was read.

## Must

- Cache write only on HTTP 2xx **and** ≥ 1 parsed record.
- Soft fail: warn, return, never abort the run.
- Never `verify=False`.

## Rules for adding or changing sources

- **"0 results, no error" is not proof of "no data"** — suspect a wrong field name first. Check the raw payload.
- **Prove the code with a positive control** — the same request on a case that should return data.
- **Diff the raw payload against what `normalize()` extracts** — data in `raw_data` missing from the output is a silent bug.
- **"0 kept" can mean the keep filter works** — check the raw records' locations before diagnosing.
- **First test = smallest test:** one keyword, 1–2 pages.
- **Re-probe a source live before trusting any "dead" note**; retired sources (`docs/dead-sources.md`) stay retired without a new, specific reason.
