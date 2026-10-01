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
| `nearby_locations` | No | Places near the profile's cities (e.g. the towns around Barcelona). An on-site or hybrid job whose location names one of them is kept (whole words, case and accents ignored). When set, hybrid jobs elsewhere are dropped (indeed_es, indeed_fr, jobup_ch, jobs_ch); absent or empty = hybrid kept anywhere |
| `viewer_language` | No | Language of the HTML viewer's own texts (labels, filters, stage names): `en` or `es`, default `en`. Job content is not translated; stages stay in English in the database |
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

### Passive sources

| Key | Quota | Config path | Registration / use |
|---|---|---|---|
| Adzuna | 25/minute, 250/day, 1,000/week, 2,500/month (developer.adzuna.com/docs/terms_of_service) | `adzuna.app_id` + `adzuna.app_key` | developer.adzuna.com — up to 50 calls per run with 5 countries |
| Remotive | Public (no key) — at most 4 calls/day, more than 2/minute blocked | — | Scout makes 2 calls/day |
| InfoJobs official API | Not stated on developer.infojobs.net | `infojobs.client_id` + `infojobs.client_secret` | developer.infojobs.net — registration currently closed; `docs/api-registrations.md` §2 |
| Apify | $5/month free credit — access blocked once used up, no rollover | profile `apify_api_key`, else `apify.api_key` | apify.com — InfoJobs only, when the profile's `use_apify` is on; up to 3 actor runs per run |
| Jooble | **500 LIFETIME per key** | `jooble.api_key` | No plugin uses it |
| Careerjet | Not published by Careerjet; third-party docs cite ~1,000/hour | `careerjet.api_key` | careerjet.com/partners/api — one query per profile keyword, paged with `offset`; the outgoing IP must be whitelisted in the publisher dashboard |
| The Muse | Public — 500/hour without a key | — | No registration |
| TeamTailor | Public (no key) | `teamtailor.company_slugs` | Company subdomains to check |

France Travail, Reed, Findwork, USAJobs and Workable need no key.

No `anthropic` key: source discovery (`src/source_finder/`) is deferred.

## Global (non-profile) keys of note

| Key | Default | Purpose |
|---|---|---|
| `network.max_pages_per_source` | 20 | Safety ceiling per source — sources stop earlier on an empty page |
| `network.scraper_delay_seconds` | 2 | Per-domain politeness delay for scrapers |
| `network.max_seconds_per_source` | 900 | `run_jobs.py` kills a source (and its browser) that has not finished after this many seconds and reports `TIMEOUT` |
| `network.first_run_days` | 30 | How far back `BaseSource.fetch_since()` reaches for a source the profile has no complete run of yet |
| `network.max_concurrent` | 3 | Sources `run_jobs.py` runs at once, each in its own process (one browser source at a time); 1 = one by one |

## Adding a new API key

1. Add the key to `config.yaml` (your real credentials).
2. Add a blank entry to `config.example.yaml` with a comment explaining where to get it.
3. The plugin prints a clear `SKIPPED` line when its key is missing (see `careerjet.py`) —
   `config.py` does not validate keys.
