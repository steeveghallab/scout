# src/discovery — Passive Track Fetchers

## What this module does

Fetches job postings from multiple sources (APIs + scrapers), normalizes them, deduplicates, and writes to the `jobs` table. All fetchers run in parallel during `scout search`.

## Plugin pattern

Sources live in `src/discovery/sources/passive/`. Every `.py` file in that folder is auto-loaded at startup — no manual registration needed. To add a new source: drop a file in `sources/passive/`, implement `BaseSource`, set `SOURCE_NAME`. It will be picked up automatically.

Active track sources live in `src/discovery/sources/active/` — same pattern.

## base.py — interface every fetcher must implement

```python
class BaseSource:
    def fetch(self, profile: dict) -> list[dict]   # returns raw records
    def normalize(self, raw: dict) -> dict          # returns normalized job dict
    def compute_dedup_hash(self, title: str, domain: str) -> str
```

- `fetch()` saves the raw response to cache before returning — always, even on partial results.
- `normalize()` must extract: `title, url, location, remote, salary_min, salary_max, salary_currency, posting_language, date_posted`.
- `compute_dedup_hash()`: `SHA256(normalize(title) + company_domain)` where normalize = lowercase + strip punctuation + strip city suffixes.

## Cache rules

- Cache path: `cache/passive/<source_name>_<YYYY-MM-DD>.json`
- Check cache first. If file exists and is < 24h old → load from file, no API call.
- Write to cache only on HTTP 2xx with valid body. Never write errors or empty responses.
- `--refresh` flag bypasses cache for this run only.

## Per-source limits

| Source | Type | Limit | Special rules |
|---|---|---|---|
| Adzuna | API | 1,000 calls/month | Primary. 24 months history via `--historical`. |
| Jooble | API | **500 LIFETIME per key** | Spain key only. Never use in `--historical`. Warn on every call. |
| Arbeitnow | API | Unlimited | EU + UK remote. |
| Remotive | API | 4 calls/day max | ~0.4% coverage. Attribution required. |
| France Travail | API | OAuth rate limits | France's largest board. OAuth client required. |
| InfoJobs | Scrape (Apify) | Apify credits | Spain's largest. Requires Apify token. |
| JobFluent | Scrape | None | Spain + Portugal tech. |
| Working Nomads | RSS | None | Remote-only RSS feed. Parse directly. |
| Jobgether | Scrape | None | Global remote. Scrapeable listing pages. |
| Tecnoempleo | Scrape | None | Spain IT. Keywords in Spanish. |
| Manfred | Scrape | None | Spain tech. |
| Wellfound | Scrape | None | Barcelona startups. UI scraping — no public API. |
| startup.jobs | Scrape | None | Barcelona. |
| WTTJ | Scrape | None | Spain + France in one scraper. |
| Landing.jobs | Scrape | None | Spain + Portugal. |
| Freelancermap | Scrape | None | EU IT freelance. |
| LinkedIn Jobs | Scrape | None | US + Canada filter. |
| Dice | Scrape | None | US tech roles. |
| RemoteOK | API | None | Remote worldwide. |
| Indeed CA | Scrape | None | Canada — Toronto, Vancouver, Montreal. |
| Bayt.com | Scrape | None | Gulf — UAE, Saudi, Kuwait, Qatar. |
| GulfTalent | Scrape | None | UAE, Saudi, Qatar — professional roles. |
| Naukrigulf | Scrape | None | Gulf-wide. |

## Failure mode

- **Soft fail per source.** If a source fails (timeout, HTTP error, parse error): log a clear warning, continue with the rest.
- Never abort the whole run because one source failed.
- Timeouts: 10s for APIs, 15s for scrapers — from config, never hardcoded.
- Print a per-source status line at the end of each run.

## deduplicator.py

- Checks `dedup_hash` against the `jobs` table UNIQUE constraint.
- On collision: skip silently + increment counter.
- Print total skipped at end: "X duplicates skipped across all sources."
- Dedup is cross-source and cross-run — checks full DB, not just current run.

## Normalization rules

- Salary: extract min/max/currency from free-text if necessary. `null` if not parseable — never guess.
- `posting_language`: detect from title/description — `en`, `fr`, `es`.
- `remote`: `True` if posting explicitly says remote. `False` otherwise — never assume.
- `date_posted`: use source date if available. `date_found` = today (when tool fetched it).
- `raw_data`: always set to the complete original record dict before normalization.
