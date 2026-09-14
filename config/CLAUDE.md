# config — Configuration Files

## Files

| File | Committed to git | Role |
|---|---|---|
| `config.example.yaml` | YES | Template — blank values, safe to share |
| `config.yaml` | **NO** | Real values — API keys, passwords, names |
| `cv_versions/` | YES (private repo) | CV PDF files — one per version |

## Rules

- **Never commit `config.yaml`** — it contains API keys and personal data. It is in `.gitignore`.
  A pre-commit hook enforces this: `.pre-commit-config.yaml` (added 2026-09-13) blocks committing
  `config/config.yaml` and `*.db`. Run `pip install pre-commit && pre-commit install` once per
  clone to activate it.
- `config.example.yaml` is the source of truth for config structure. Update it whenever a new key is added.
- `config.py` (in `src/`) loads `config.yaml`, validates all required fields at startup with
  Pydantic v2, and raises named errors for anything missing — not generic Python KeyErrors.

## Profile fields

Each profile under `profiles:` must have:

| Field | Required | Notes |
|---|---|---|
| `sender_name` | Yes | Used in outreach templates as `{{ sender_name }}` |
| `sender_email` | Yes | Gmail address outreach is sent from |
| `profile_summary` | Yes | One-line pitch used in templates as `{{ profile_summary }}` |
| `keywords` | Yes | List of job board search terms |
| `languages` | Yes | Language codes: en, fr, es |
| `locations` | Yes | On-site cities + `"Remote"`. A job is kept only if it is remote or matches one of these. |
| `salary_min_employee` | Yes | Annual minimum in `salary_currency` |
| `salary_min_independent` | Yes | Annual minimum for freelance/contract |
| `salary_currency` | Yes | e.g. EUR, USD, GBP |
| `followup_reminder_days` | Yes | Days before flagging an unanswered outreach |
| `outreach_targets` | Yes | titles, company_size_min/max, industries |

## API key quotas (reference)

Full registration guide with URLs → `docs/api-registrations.md`

### Passive sources (E2)

| Key | Quota | Config path | Registration |
|---|---|---|---|
| Adzuna | 1,000 calls/month | `adzuna.app_id` + `adzuna.app_key` | developer.adzuna.com |
| France Travail | OAuth rate limits | `france_travail.client_id` + `france_travail.client_secret` | francetravail.io/partenaires |
| Reed | No stated cap | `reed.api_key` | reed.co.uk/developers |
| Findwork | No stated cap | `findwork.api_key` | findwork.dev/developers |
| USAJobs | No stated cap | `usajobs.api_key` + `usajobs.user_agent` (email) | developer.usajobs.gov |
| Apify | Free tier credits | `apify.api_key` | apify.com — covers InfoJobs + Swiss Job Room |
| Jooble | **500 LIFETIME per key** | `jooble.api_key` | Use sparingly — never in `--historical` |
| Careerjet | Unlimited | `careerjet.affid` | careerjet.com/partners/ — currently SKIPPED |
| The Muse | Public (no key) | — | No registration needed |
| TeamTailor | Public (no key) | `teamtailor.company_slugs` | List of company subdomains to check — not an API key |

### Contact enrichment / verification (deferred — outreach/contacts on hold, see root CLAUDE.md)

| Key | Quota | Notes |
|---|---|---|
| Apollo | 100 email credits/month | High-signal only — monitor at apollo.io |
| Snov | 50 credits one-time | Verification only — not bulk |
| Hunter | 50 verifications/month | Free tier |
| ZeroBounce | 100 verifications/month | Free tier |
| Dropcontact | Varies (paid) | FR-specific — layer 6 verification only |
| Kaspr | Varies (paid) | EU-specific — layer 6 verification only |

No `anthropic` key: `scout sources discover` (the only Claude-powered feature) is deferred post-v1.

## Global (non-profile) keys of note

| Key | Default | Purpose |
|---|---|---|
| `email.send_max_per_run` | 20 | Outreach send cap per invocation |
| `email.send_gap_seconds` | `[45, 90]` | Random pause between sends |
| `verification.smtp_probe` | `false` | Enables verifier layers 2 & 7 (live SMTP) |
| `network.max_pages_per_source` | 5 | Page cap on normal (non-`--historical`) runs |
| `network.scraper_delay_seconds` | 2 | Per-domain politeness delay for scrapers |

## Adding a new API key

1. Add the key to `config.yaml` (your real credentials).
2. Add a blank entry to `config.example.yaml` with a comment explaining where to get it.
3. Add validation in `src/config.py` so a clear error is raised at startup if the key is missing.
