# config — Configuration Files

## Files

| File | Committed to git | Role |
|---|---|---|
| `config.example.yaml` | YES | Template — blank values, safe to share |
| `config.yaml` | **NO** | Real values — API keys, passwords, names |
| `cv_versions/` | YES (private repo) | CV PDF files — one per version |

## Rules

- **Never commit `config.yaml`** — it contains API keys and personal data. It is in `.gitignore`.
  A pre-commit hook enforces this: `.pre-commit-config.yaml` blocks committing
  `config/config.yaml`. Run `pip install pre-commit && pre-commit install` once per
  clone to activate it.
- `config.example.yaml` is the source of truth for config structure. Update it whenever a new key is added.
- `config.py` (in `src/`) loads `config.yaml` with `yaml.safe_load` and resolves the active
  profile; it does not validate fields — a missing key surfaces as a plain `KeyError`/`ValueError`
  from whatever reads it.

## Profile fields

Each profile under `profiles:` must have:

| Field | Required | Notes |
|---|---|---|
| `keywords` | Yes | List of job board search terms — order matters, most sources only use the first 3–5 |
| `languages` | Yes | Language codes: en, fr, es |
| `locations` | Yes | On-site cities + `"Remote"`. A job is kept only if it is remote or matches one of these. |
| `salary_min_employee` | Yes | Annual minimum in `salary_currency` |
| `salary_min_independent` | Yes | Annual minimum for freelance/contract |
| `salary_currency` | Yes | e.g. EUR, USD, GBP |
| `apify_api_key` | No | This profile's own Apify key (one account per person: Apify's terms forbid one person having several). Falls back to the global `apify.api_key` |
| `use_apify` | No | `true` lets InfoJobs use Apify for this profile; off by default; overrides `infojobs.use_apify` |
| `apify_max_items` | No | Jobs per Apify run for this profile (default 60) |
| `sources` | No | List of `SOURCE_NAME`s this profile runs, for a profile that searches only some sources (e.g. Spanish ones). Absent or empty = every source. A name that matches no plugin stops the run with an error. `--source <name>` on the command line overrides the list |
| `companies` | No | `false` = `daily.py` skips the active-track company list (`run_companies.py`) for this profile. Default `true` |

## API key quotas (reference)

Full registration guide with URLs → `docs/api-registrations.md`

### Passive sources (E2)

| Key | Quota | Config path | Registration |
|---|---|---|---|
| Adzuna | 25/minute, 250/day, 1,000/week, 2,500/month (developer.adzuna.com/docs/terms_of_service) | `adzuna.app_id` + `adzuna.app_key` | developer.adzuna.com — up to 50 calls per run with 5 countries |
| Remotive | Public (no key) — Remotive asks for at most 4 calls/day and blocks more than 2/minute | — | Scout makes 2 calls/day |
| France Travail | No key — public scraper (2026-09-14) | — | No registration needed |
| Reed | No key — __NEXT_DATA__ scraper (2026-09-14) | — | No registration needed |
| Findwork | No key — public HTML scraper (2026-09-14) | — | No registration needed |
| USAJobs | No key — internal POST endpoint (2026-09-14) | — | No registration needed |
| InfoJobs official API | Not stated on developer.infojobs.net (rate limits, terms unread) | `infojobs.client_id` + `infojobs.client_secret` | developer.infojobs.net — free registration with an InfoJobs account; `docs/api-registrations.md` §5b |
| Apify | $5/month free credit — access blocked once it's used up, no rollover | `apify.api_key` | apify.com — InfoJobs only; runs in every full run when the key is set (3 actor runs/day) |
| Jooble | **500 LIFETIME per key** | `jooble.api_key` | Use sparingly — no plugin uses it today |
| Careerjet | No published number on Careerjet's own page; third-party docs cite ~1,000/hour | `careerjet.api_key` | careerjet.com/partners/api — runs in every full run when the key is set (up to 5 calls/day) |
| The Muse | Public — 500/hour without a key | — | No registration needed; up to 20 calls/day |
| TeamTailor | Public (no key) | `teamtailor.company_slugs` | List of company subdomains to check — not an API key |

No `anthropic` key: `scout sources discover` (the only Claude-powered feature) is deferred post-v1.

## Global (non-profile) keys of note

| Key | Default | Purpose |
|---|---|---|
| `network.max_pages_per_source` | 20 | Safety ceiling per source — sources stop earlier on an empty page |
| `network.scraper_delay_seconds` | 2 | Per-domain politeness delay for scrapers |
| `network.max_seconds_per_source` | 900 | `run_jobs.py` abandons a source that has not finished after this many seconds and reports `TIMEOUT` |

## Adding a new API key

1. Add the key to `config.yaml` (your real credentials).
2. Add a blank entry to `config.example.yaml` with a comment explaining where to get it.
3. Add validation in `src/config.py` so a clear error is raised at startup if the key is missing.
