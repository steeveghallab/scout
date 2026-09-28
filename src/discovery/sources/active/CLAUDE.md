# src/discovery/sources/active — Active Track Company Discovery

Two source plugins, run by `scripts/run_companies.py --profile X` →
`data/raw_companies/X/companies_master.json`.

## Plugin pattern (no profile, no keep filter)

```python
SOURCE_NAME = "..."
SOURCE_TIER = "core" | "best_effort" | "experimental"
NEEDS_BROWSER = bool

def fetch(config: dict) -> list[dict]:
    ...  # returns already-normalized company dicts; no separate normalize() step
```

Every record includes (`None` when the source doesn't provide it): `name`, `domain`, `location`,
`valuation`, `industry_tags`, `description`, `source`, `source_list`, `source_url`, `raw_data`.
`run_companies.py` adds `date_found` and `sources` (list, for cross-source merges).

Shared helpers in `_base.py` (leading underscore = not auto-loaded as a plugin): `load_cache` /
`save_cache` (7-day TTL, cache file name not date-stamped — see `_base.py`), `norm_domain`,
`norm_name`.

## Sources

| File | Source | Type | Tier | Notes |
|---|---|---|---|---|
| `licorne_society.py` | licornesociety.com "French unicorns" list | Static HTML | core | 30 companies: name, valuation, description. No domain (dedup on normalized name). Only this list is scraped; other lists at `/startup-lists/<slug>`: Web3, Made in France, Impact 40/120, Next40/FT120 |
| `frenchtech120.py` | frenchtech120.numeum.fr (French Tech 120/Next40/Green20) | Static HTML (plain `requests` returns the full cards) | core | 263 companies over 8 pages: name, description, website URL (`domain`), program/tech tags. `?p=N`; stops when the page's pagination reports no further page |

## Dedup rule

`run_companies.py` keys each record on normalized `domain` when present, else normalized `name`.
`frenchtech120.py` always has a domain and `licorne_society.py` never does, so the same company
from both sources merges only if the names match after normalization.

## Not built

- The other licornesociety.com list pages (see above).
- `lafrenchtech.gouv.fr`, `lespepitestech.com`, `annuaire-startups.pro` — not checked.
- Contact lookup or outreach — see root `CLAUDE.md` "Current implementation status".
