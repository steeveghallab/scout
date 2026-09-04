# src/sources — Source Discovery Agent

## Files

| File | Role |
|---|---|
| `discover.py` | Claude-powered web search to find new contact/email lookup tools |

## discover.py rules

Called by `scout sources discover [--country <code>]`.

Country codes: `es`, `fr`, `de`, `uk`, `us`, `ca`, `ae`, `sa`, `global`.

### Flow

1. Build a search prompt: "Find email finder / contact lookup tools for [country] professionals — free tier, API, GDPR compliance, coverage"
2. Claude performs web search and evaluates results
3. For each tool found, collect: name, URL, free tier limits, paid plans, geographic coverage, API available (yes/no), GDPR compliant (yes/no), notes
4. Save report to `data/source_reports/YYYY-MM-DD_<country>.json`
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
