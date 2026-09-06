# src/source_finder — Source Discovery Agent

<!-- Renamed from src/sources/ to avoid confusion with src/discovery/sources/ (the actual plugins). -->


> **STATUS: DEFERRED — not in v1.** Designed, not built. Not wired to the CLI, not in the default
> folder walk, and `anthropic` must stay out of `requirements.txt` until this ships. The spec
> below is retained for whenever it is picked up. Do not implement `discover.py` without
> re-confirming the approach first.

## Files

| File | Role |
|---|---|
| `discover.py` | Claude-powered web search to find new job board sources and contact tools |

## discover.py rules

Called by `scout sources discover [--country <code>] [--type jobs|contacts|all]`.

Country codes: `es`, `fr`, `de`, `uk`, `us`, `ca`, `ae`, `sa`, `global`.
Type: `jobs` (job board sources), `contacts` (email/contact tools), `all` (default — both).

### Flow

1. Build search prompt based on country + type
   - Jobs: "Find job boards, job aggregators, and career sites for [country] — API, scraping feasibility, volume"
   - Contacts: "Find email finder / contact lookup tools for [country] professionals — free tier, API, GDPR compliance"
2. Claude performs web search and evaluates results
3. For each tool found, collect: name, URL, type, free tier limits, paid plans, geographic coverage, API available (yes/no), GDPR compliant (yes/no), notes
4. Save report to `data/source_reports/YYYY-MM-DD_<country>_<type>.json`
5. Print summary table in terminal

### Output format (JSON)

```json
{
  "country": "fr",
  "date": "2026-09-04",
  "tools": [
    {
      "name": "Dropcontact",
      "url": "https://dropcontact.com",
      "free_tier": "100/month",
      "api": true,
      "gdpr": true,
      "coverage": "France-focused",
      "notes": "Best France B2B enrichment"
    }
  ]
}
```

- `data/source_reports/` is excluded from git — reports may contain tool pricing that changes.
- Run quarterly or when entering a new country market.
- User decides what to add after reviewing the report — never auto-add sources.
