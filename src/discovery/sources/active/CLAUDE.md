# src/discovery/sources/active — Active Track Company Discovery

## Current status (2026-09-13)

**2 real, working source plugins exist**, collected via a DB-free JSON script
(`scripts/run_companies.py` → `data/raw_companies/companies_master.json`) — the same pattern as
the passive track's `scripts/run_jobs.py`. This is a *different* pair of sources than the original
3-source spec (`remote_es.py`, `curated_list.py`, `wellfound_active.py`, all DB/`active_targets`-
table-oriented) — that spec is still 0/3 built and archived in full at `docs/full-tool-spec.md`
§ "src/discovery/sources/active — Active Track Company Discovery". Treat that section as the
target design for whenever the DB layer exists; this file describes what's actually running today.

Both were built 2026-09-13 after re-investigating two passive-track dead ends
(`la_french_tech.py`, `licorne_society.py`) — see `docs/dead-sources.md`
§ "Resolved — passive dead ends that led to a built ACTIVE-track source" for the
full story of how each was found.

## Plugin pattern (different from passive — no profile, no keep-filter)

Company directories aren't scoped to job keywords/locations the way job postings are, so active
plugins are simpler than passive ones:

```python
SOURCE_NAME = "..."
SOURCE_TIER = "core" | "best_effort" | "experimental"
NEEDS_BROWSER = bool

def fetch(config: dict) -> list[dict]:
    ...  # returns a list of already-normalized company dicts, no separate normalize() step
```

Every record should include (use `None` where the source doesn't provide it): `name`, `domain`,
`location`, `valuation`, `industry_tags`, `description`, `source`, `source_list`, `source_url`,
`raw_data`. `scripts/run_companies.py` adds `date_found` and `sources` (list, for cross-source
merges) itself — plugins don't need to set those.

Shared helpers live in `_base.py` (leading underscore — excluded from the plugin auto-loader, same
convention as `run_jobs.py`'s passive-track loader): `load_cache`/`save_cache` (7-day TTL, cache
file name is NOT date-stamped, unlike passive's 24h TTL — see `_base.py`'s docstring for why),
`norm_domain`, `norm_name` (the dedup-key fallback when a source has no domain).

## Sources

| File | Source | Type | Tier | Notes |
|---|---|---|---|---|
| `licorne_society.py` | licornesociety.com "French unicorns" list | Static HTML scrape | core | 30 companies: name, valuation, description. No domain per entry (dedup falls back to normalized name). Only one of that site's several list pages is scraped so far (Web3, Made in France, Impact 40/120, Next40/FT120 lists exist at the same `/startup-lists/<slug>` pattern, not yet added). |
| `frenchtech120.py` | frenchtech120.numeum.fr French Tech 120/Next40/Green20 directory | Static HTML scrape (looked JS-heavy, verified live it isn't — plain `requests` returns the same cards as a full Playwright render) | core | 263 companies across 8 pages: name, description, **website URL** (`domain` populated directly — no name-only fallback needed for this source), program/tech tags. Paginated via `?p=N`; stops when the page's own pagination widget reports no further pages. |

Both verified live 2026-09-13 — see `docs/dead-sources.md` for the investigation trail.

## Dedup rule (resolves root CLAUDE.md's "Open questions" §1 for these two sources)

`scripts/run_companies.py` keys each record on `domain` (normalized) when present, else
`normalize(name)`. Since `frenchtech120.py` always has a domain and `licorne_society.py` never
does, cross-source overlaps between these two specifically will only merge if a licorne_society
company's *name* happens to normalize-match a frenchtech120 entry's name — domain-vs-name matching
across different key types is not attempted. This is a real limitation, not a bug: without a
shared identifier, two records for "the same" company from these two sources can end up as two
separate rows in `companies_master.json` if the names don't match exactly after normalization.

## What's NOT built

- The other list pages on licornesociety.com (Web3, Made in France, Impact 40/120, Next40/FT120).
- The official `lafrenchtech.gouv.fr` directory or the other third-party trackers noted in
  `docs/dead-sources.md` (`lespepitestech.com`, `annuaire-startups.pro`) — not checked for
  scrape-friendliness yet.
- Any DB write path — `data/raw_companies/companies_master.json` is the only output. Wiring this
  into an `active_targets` table is part of the still-unbuilt full spec.
- Contact lookup, outreach, or anything past "collect the company list" — out of scope per the
  current legal-only/no-forced-enrichment policy (see root `CLAUDE.md` "Current implementation
  status").
