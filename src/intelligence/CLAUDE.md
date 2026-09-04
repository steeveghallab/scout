# src/intelligence — Hiring Signal Scoring

## Files

| File | Role |
|---|---|
| `signal.py` | Compute hiring_signal per company, per profile, at query time |

## signal.py rules

Signal is **never stored** on `companies`. It is computed via JOIN at query time, filtered by `profile_id`.

```
High:    ≥1 job posted in last 30 days
Medium:  ≥1 job posted in last 90 days  OR  ≥2 jobs in last 12 months
Low:     ≥1 job seen, all older than 90 days
Unknown: no jobs seen for this profile (active-only company)
```

- `companies.signal_last_calculated` is updated after every `scout search` run.
- Signal is recalculated for all companies touched in the current run.
- Called in step 3 of the data flow — after passive and active tracks complete, before contact lookup.
- Signal result gates Apollo lookup: only `High` triggers automatic contact enrichment.
