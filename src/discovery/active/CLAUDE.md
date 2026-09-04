# src/discovery/active — Active Track Company Discovery

## What this module does

Finds companies to target directly (not job postings). Runs in parallel with passive fetchers during `scout search`. Results are upserted into the `companies` table.

## Sources

| File | Source | Type | Cache TTL |
|---|---|---|---|
| `remote_es.py` | github.com/remote-es/remotes | Parse GitHub README | 7 days |
| `wellfound_active.py` | Wellfound Barcelona | Scrape (company list mode) | 7 days |
| `curated_list.py` | Static curated list | Hardcoded | N/A (always loaded) |

## Cache rules

- Cache path: `cache/active/<source_name>_<YYYY-MM-DD>.json`
- TTL is **7 days** (not 24h like passive sources — company lists change slowly).
- Same write rules: 2xx + valid body only. Never cache errors.
- `curated_list.py` has no cache — it reads from a hardcoded list in the file.

## Output — what gets written to DB

Each source returns a list of companies. For each company:
1. Check if `companies.domain` already exists in DB.
2. If new → INSERT with `source=<source_name>`, `raw_data=<full record>`.
3. If existing → UPDATE `source` field (append new source name if not already there), update `last_job_posted` if relevant. Do not overwrite existing fields with nulls.

## curated_list.py

- Contains a hardcoded list of Agile consulting firms: Centric, PA Consulting, Miratech, TEKsystems, CGI, and others.
- Update this list manually when new firms are identified.
- Each entry: `name, domain, notes` — minimal, enough to upsert a company record.

## Contact lookup — triggered here

After company upsert, for each **new** High-signal company (signal computed by `intelligence/signal.py`):
- Trigger Apollo contact lookup if `companies.last_lookup` is null or > 30 days.
- This is the only place auto-lookup is triggered. Medium/Low signal = skip, wait for on-demand.
