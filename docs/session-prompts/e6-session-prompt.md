# E6 Session Prompt — Consolidation Script (jobs_master.json)

## Goal

Build `scripts/consolidate_jobs.py` — a standalone utility that scans all `data/jobs_*.json`
files and merges them into a single `data/jobs_master.json`, deduplicated and sorted.

No DB. No scout package imports. Pure Python stdlib + no dependencies beyond what's already installed.

---

## Exact behaviour

1. Scan `data/` for all files matching `jobs_YYYY-MM-DD.json` (exclude `jobs_master.json` itself)
2. Load each file sorted by date ascending (oldest first) — so earliest `date_found` wins on duplicate
3. Deduplicate on `source` + `external_id` — same pair from two files = keep the first occurrence
4. Write merged list to `data/jobs_master.json` (overwrite if exists)
5. Print summary:
   ```
   Files read: 2 (jobs_2026-09-07.json, jobs_2026-09-08.json)
   Total records: 1,234
   Duplicates removed: 87
   Written: data/jobs_master.json (1,147 jobs)
   ```

---

## Rules

- Sort output by `date_found` descending (newest first) — most useful for browsing
- Encoding: always `utf-8` on read and write
- If a file fails to parse: print a warning and skip it, continue with the rest
- If `data/jobs_master.json` already exists: overwrite silently (it's always re-generated)
- No argparse needed — the script has no flags; just run `python scripts/consolidate_jobs.py`
- Script lives in `scripts/` — NOT in the `scout` package, no `src/` imports
- After writing, print the top 5 sources by job count so the user can see the mix

---

## Output format

`jobs_master.json` is a JSON array of normalized job records, same schema as the daily files:

```json
[
  {
    "source": "...",
    "external_id": "...",
    "title": "...",
    "company_name": "...",
    "company_domain": "...",
    "url": "...",
    "location": "...",
    "remote": true,
    "salary_min": null,
    "salary_max": null,
    "salary_currency": null,
    "posting_language": "en",
    "date_posted": "...",
    "date_found": "...",
    "tags": [],
    "apply_url": null,
    "contact_email": null,
    "contact_name": null,
    "contact_phone": null,
    "raw_data": {}
  }
]
```

No schema changes — just merged and deduplicated.

---

## Test

After building, run:
```
python scripts/consolidate_jobs.py
```

Verify:
- Summary printed correctly
- `data/jobs_master.json` exists and is valid JSON
- Record count matches (total - duplicates)
- Run twice — second run produces same count (idempotent)

---

## Standing rules

- Confirm the script works before committing
- Update `docs/CLAUDE.md` (add e6 row) and `scripts/CLAUDE.md` (add consolidate_jobs.py entry)
- Commit and push when done
