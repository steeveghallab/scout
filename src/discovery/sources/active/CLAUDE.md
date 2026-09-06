# src/discovery/sources/active — Active Track Company Discovery

## What this module does

Finds companies to target directly (not job postings). Runs in parallel with passive fetchers during `scout search`. Results are upserted into the `companies` table.

## Sources

Source files live in this folder (`src/discovery/sources/active/`) — plugin folder, auto-loaded
at startup. Same attributes as passive sources (`SOURCE_NAME`, `SOURCE_TIER`, `SOURCE_REGIONS`,
`NEEDS_BROWSER`) — see `src/discovery/CLAUDE.md`.

| File | Source | Type | Tier | Cache TTL |
|---|---|---|---|---|
| `remote_es.py` | github.com/remote-es/remotes | Parse GitHub README | best_effort | 7 days |
| `curated_list.py` | Static curated list | Hardcoded | core | N/A (always loaded) |
| `wellfound_active.py` | Wellfound Barcelona | Scrape (browser) | experimental | 7 days |

`wellfound_active.py` is `experimental` + `NEEDS_BROWSER` — JS-rendered, bot-blocked. Off by
default; runs only with `--include-experimental`. `remote_es.py` parses a Markdown table in a
GitHub README — expected to break on format changes; the 7-day TTL absorbs most of that.

## Cache rules

- Cache path: `cache/active/<source_name>_<YYYY-MM-DD>.json`
- TTL is **7 days** (not 24h like passive sources — company lists change slowly).
- Same write rules: 2xx + valid body only. Never cache errors.
- `curated_list.py` has no cache — it reads from a hardcoded list in the file.

## Output — what gets written to DB

Each source returns a list of companies. For each company:
1. Match against the DB on normalized `domain`; if `domain` is null, match on `normalize(name)`.
   Never create a second row for a null-domain name that already exists.
2. If new → INSERT with `source=<source_name>`, `raw_data=<full record>`.
3. If existing → append `source` (if not already listed), refresh `last_job_posted` if relevant.
   Never overwrite an existing non-null field with a null.

## curated_list.py

- Contains a hardcoded list of Agile consulting firms: Centric, PA Consulting, Miratech, TEKsystems, CGI, and others.
- Update this list manually when new firms are identified.
- Each entry: `name, domain, notes` — minimal, enough to upsert a company record.

## After upsert — what happens next

Active track upserts companies only. It does **not** trigger contact lookup directly.

Contact lookup happens in step 4 of the main `scout search` flow — after signal has been computed (step 3). `intelligence/signal.py` runs first, then the main flow checks `companies.last_contact_lookup` for all High-signal companies. See root `CLAUDE.md` data flow for the full sequence.
