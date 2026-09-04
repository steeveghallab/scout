# src/discovery/sources/active — Active Track Company Discovery

## What this module does

Finds companies to target directly (not job postings). Runs in parallel with passive fetchers during `scout search`. Results are upserted into the `companies` table.

## Sources

Source files live in this folder (`src/discovery/sources/active/`) — plugin folder, auto-loaded at startup.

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

## After upsert — what happens next

Active track upserts companies only. It does **not** trigger contact lookup directly.

Contact lookup happens in step 4 of the main `scout search` flow — after signal has been computed (step 3). `intelligence/signal.py` runs first, then the main flow checks `companies.last_contact_lookup` for all High-signal companies. See root `CLAUDE.md` data flow for the full sequence.
