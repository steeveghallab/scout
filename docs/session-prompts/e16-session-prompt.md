# E16 Session Prompt — JobSpy: Replace Playwright Scrapers for Indeed/Glassdoor

Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

Three experimental Playwright scrapers (`indeed_fr.py`, `indeed_es.py`, `glassdoor.py`) are slow,
fragile, and require the browser extra. Research (2026-09-18) confirmed that **python-jobspy**
(`pip install python-jobspy`, speedyapply/JobSpy, 4.3k ★) supports all three via plain HTTP
— no browser, no Playwright. This session probes each source with JobSpy and rewrites the plugin
wherever the probe succeeds.

**Not in scope:**
- `linkedin.py` — JobSpy covers it but LinkedIn enforcement has tightened significantly
  (18+ open library issues); treat as a separate decision
- `wellfound.py` or any other source
- DB, outreach, or any other module

**Decision gate per source:** probe first with a minimal JobSpy call. If it returns ≥ 1 result
with non-empty title + url → rewrite. If it throws or returns 0 → search online before giving
up (see Rules). Never rewrite without a passing probe.

---

## Setup

```bash
pip install python-jobspy
pip show python-jobspy  # note the exact version for requirements.txt
```

Add `python-jobspy==<exact version>` to `requirements.txt` under the scraper dependencies section.
Check whether `pandas` is already present; JobSpy requires it — add if missing.

---

## Exact behaviour

For each of the 3 sources, in order: probe → (if passing) rewrite → test.

### Source 1 — indeed_es

Probe script (save in scratchpad directory, not the project):
```python
from jobspy import scrape_jobs

jobs = scrape_jobs(
    site_name=["indeed"],
    search_term="product manager",
    location="Spain",
    country_indeed="SPAIN",
    results_wanted=5,
    is_remote=True,
    hours_old=72,
)
print(f"indeed_es probe: {len(jobs)} results")
if len(jobs):
    print(jobs[["title", "company", "job_url", "is_remote", "min_amount", "currency"]].head(3).to_string())
```

### Source 2 — indeed_fr

```python
from jobspy import scrape_jobs

jobs = scrape_jobs(
    site_name=["indeed"],
    search_term="product manager",
    location="France",
    country_indeed="FRANCE",
    results_wanted=5,
    is_remote=True,
    hours_old=72,
)
print(f"indeed_fr probe: {len(jobs)} results")
if len(jobs):
    print(jobs[["title", "company", "job_url", "is_remote", "min_amount", "currency"]].head(3).to_string())
```

### Source 3 — glassdoor

```python
from jobspy import scrape_jobs

jobs = scrape_jobs(
    site_name=["glassdoor"],
    search_term="product manager",
    location="Remote",
    results_wanted=5,
    is_remote=True,
    hours_old=72,
)
print(f"glassdoor probe: {len(jobs)} results")
if len(jobs):
    print(jobs[["title", "company", "job_url", "is_remote", "min_amount", "currency"]].head(3).to_string())
```

### Rewrite pattern (for each passing source)

JobSpy returns a pandas DataFrame. Convert immediately:
```python
raw_list = jobs.to_dict("records")
```

Then in `fetch()`, return `raw_list` (cache it first as usual).

### JobSpy output schema → normalize() field mapping

| JobSpy field | Our normalized field | Notes |
|---|---|---|
| `title` | `title` | Direct |
| `company` | `company_name` | Direct |
| `job_url` | `url` + `apply_url` | Use same URL for both |
| `location` | `location` | Direct |
| `is_remote` | `remote` | Bool, direct |
| `min_amount` | `salary_min` | May be None or NaN — convert NaN → None |
| `max_amount` | `salary_max` | Same |
| `currency` | `salary_currency` | May be None |
| `interval` | — | If not "yearly": convert (hourly × 2080, monthly × 12); if None, store as-is |
| `date_posted` | `date_posted` | datetime/date object — call `.isoformat()[:10]`; handle None |
| `description` | `description` | Full text — call `self._clean_description()` |
| `job_url` (fallback) | `external_id` | Use as external_id since JobSpy doesn't always expose a native id |
| `emails` | `contact_email` | First entry if present, else None |

**NaN handling:** pandas uses `float('nan')` for missing numerics. Convert to None before
storing:
```python
import math
def _nan_to_none(v):
    if v is None:
        return None
    try:
        return None if math.isnan(v) else v
    except TypeError:
        return v
```

---

## Rules

1. **Probe before rewriting** — never change a plugin without a passing probe
2. **If a probe fails or returns 0 results** — do NOT conclude JobSpy is broken. First run a web
   search: `"python-jobspy" github issues 2026`, `"python-jobspy" indeed 0 results`,
   `"python-jobspy" glassdoor error`. Check for: recent commits that fix the issue, alternative
   parameter combinations (different `country_indeed`, no `hours_old` filter, `offset` param).
   If the issue is known and unfixed upstream, document and skip that source — keep the existing
   Playwright plugin unchanged.
3. **Keep `NEEDS_BROWSER = True` until probe passes** — only flip to `False` after confirmed results
4. **Do not add proxy support** — if a source only works with a proxy, skip it
5. **pandas NaN → None** — pandas uses NaN for missing numeric fields; always convert before
   writing to the normalized dict (see `_nan_to_none` above)
6. **Do not import pandas at module level** — call `.to_dict("records")` inside `fetch()` and
   work with plain dicts from that point forward

---

## Reference data

Current plugin states:
| Plugin | Current approach | Records |
|---|---|---|
| `indeed_es.py` | Playwright, `div.job_seen_beacon` | 15 |
| `indeed_fr.py` | Playwright, same structure, French locale | 12 |
| `glassdoor.py` | Playwright, `li[data-jobid]` | 30 |

---

## What NOT to build

- `linkedin.py` replacement (out of scope this session)
- Proxy / IP rotation support
- Rate limiting beyond what JobSpy handles internally
- Any source not listed above

---

## Test

For each successfully rewritten plugin:
```bash
python scripts/run_jobs.py --source indeed_es --refresh --include-experimental
python scripts/run_jobs.py --source indeed_fr --refresh --include-experimental
python scripts/run_jobs.py --source glassdoor --refresh --include-experimental
```

Minimum bar per rebuilt source:
- ≥ 5 records returned
- `title` and `url` non-empty on all records
- `NEEDS_BROWSER = False` in the file
- No unhandled exceptions

**Wrong output or fewer than 5 records → stop, report, do not auto-fix.**

---

## Output tracker

| Source | Probe result | Rewrite done | Test result |
|---|---|---|---|
| indeed_es | | | |
| indeed_fr | | | |
| glassdoor | | | |

---

## Standing rules

1. **Update `src/discovery/CLAUDE.md`** — add an "E16 results" section after the E16–E18 planned
   block. One row per source: `| plugin.py | **OK (N records)** | JobSpy, NEEDS_BROWSER=False |`
   or `| plugin.py | **SKIPPED** | reason (e.g. JobSpy broken on source X, GitHub issue #NNN) |`
2. **Update `requirements.txt`** — add `python-jobspy==<version>` and `pandas==<version>` if not
   already present (pinned exact version from `pip show`)
3. **Run `python scripts/check_docs.py --strict`** — must be clean before reporting done
4. **Update memory** — `~/.claude/projects/.../memory/project_plugin_progress.md` with new plugin
   statuses
5. **Commit:** `E16: replace Playwright scrapers with python-jobspy (indeed_fr, indeed_es, glassdoor)`

---

## Reference — how to run scout

```bash
# Single source test
python scripts/run_jobs.py --source indeed_es --refresh --include-experimental
python scripts/run_jobs.py --source indeed_fr --refresh --include-experimental
python scripts/run_jobs.py --source glassdoor --refresh --include-experimental
```

Scratchpad for probe scripts: see `Scratchpad directory` in the system prompt — put probe scripts
there, not in the project folder.
