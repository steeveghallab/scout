# Scout

Personal Python tool for a job search: job postings (passive track) and companies to target
(active track). Data is JSON files checked into git, so they sync between two laptops, plus a local
SQLite database (`data/scout.db`). Each step is a standalone script in `scripts/`; each script's
docstring says what it reads, writes and prints.

## First-time setup

Needs Python 3.11+ and Git.

```bash
pip install -r requirements.txt
copy config\secrets.example.yaml config\secrets.yaml   # then fill in keys, name and email
pip install -r requirements-dev.txt                    # pytest
pip install pre-commit && pre-commit install           # secrets + database-dump hooks
```

### API keys

Register once, paste the values into `config/secrets.yaml`. All other sources need no key.

| Source | Register | Notes |
|---|---|---|
| Adzuna | developer.adzuna.com → `app_id`, `app_key` | 25/minute, 250/day, 1,000/week, 2,500/month |
| InfoJobs | developer.infojobs.net → `client_id`, `client_secret` | New app registration closed; terms §3.3/§3.5 restrict aggregators — ask gestiondatos@infojobs.net first |
| Apify (InfoJobs fallback) | apify.com → Settings → API & integrations | $5/month free credit, blocked once used; a profile can use its own key (`apify_api_key`, `use_apify: true`) |
| Careerjet | careerjet.com/partners/api | Add each machine's outgoing IP in the publisher dashboard (the IP named in the 403 message), else every call is 403 |

## Daily use

```bash
python scripts/daily.py --profile SG              # all steps, then commits that profile's data + the dump; never pushes
python scripts/daily.py --profile SG --dry-run    # show the steps only
python scripts/daily.py --profile SG --no-commit  # everything except the commit
```

Steps it runs: `run_jobs.py` → `consolidate_jobs.py` → `build_jobs_db.py` → `run_companies.py` →
`generate_viewer.py` → `db_dump.py` → commit. Results: `viewer/scout_viewer_<profile>.html` (open
in a browser, not committed).

Useful single commands:

```bash
python scripts/run_jobs.py --profile SG --source adzuna   # one source only (--refresh ignores the cache)
python scripts/query_jobs.py --profile SG --stage Applied
python scripts/set_job_stage.py 42 Applied                # Saved → Applied → Interview → Offer → Rejected
python scripts/quota_status.py
```

## Two laptops

`data/scout.db` is never committed; its text dump `data/scout_dump.sql` is, refreshed by a
pre-commit hook (if the dump changed, the commit stops once: `git add data/scout_dump.sql` and
commit again). After `git pull` on the other laptop: `python scripts/db_restore.py`. If both
laptops changed the database, choose: `python scripts/db_restore.py` (take the other laptop's
version; yours is kept as `.bak`) or `python scripts/db_dump.py --force` (keep this one).
`config/secrets.yaml` is not in git: copy key, name and email changes by hand.

To try something on a copy: `SCOUT_DB_PATH=/path/to/copy.db` (also `SCOUT_RAW_JOBS_DIR`,
`SCOUT_RAW_COMPANIES_DIR`).

## Troubleshooting

- **`FileNotFoundError` for the config:** copy `config/secrets.example.yaml` to `config/secrets.yaml`.
- **A source returns 0 results:** run it alone with `--source`; check its key in `config/secrets.yaml`.
- **SSL `certificate verify failed` on a corporate network:** `pip install python-certifi-win32`
  (in `requirements.txt`).
- **Results look wrong:** stop, don't re-run, ask Claude.

Bugs and features: `docs/backlog*.md` (view: `python scripts/make_backlog_html.py <name>` →
`docs/<name>.html`).
