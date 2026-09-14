# E2 Session Prompt — API-Key Sources: Register, Configure, Verify

Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

9 passive source plugins are built but have never been tested against a live endpoint:

- **8 UNVERIFIED** — plugins exist, code is written, but no real API key has ever been used
- **1 SKIPPED** — `careerjet` was built but needs a free affiliate ID to activate

This session tests every one of them. After this session, each plugin is either `OK` (returns
real jobs) or `DEAD`/`SKIP` with a documented reason. Nothing stays UNVERIFIED.

**Not in scope:**
- E1 sources (already OK)
- E3/E4 HTML scrapers
- NEEDS_BROWSER sources (E13 session)
- Active track sources

---

## Sources (9 total)

| Plugin | Key(s) needed | Priority | Notes |
|---|---|---|---|
| `themuse.py` | none — public API | **Test first** | Category-based, no keyword search |
| `france_travail.py` | `france_travail.client_id` + `client_secret` | High | France's largest board; OAuth2 |
| `adzuna.py` | `adzuna.app_id` + `adzuna.app_key` | High | Multi-country; **1,000 calls/month** — quota-sensitive |
| `findwork.py` | `findwork.api_key` | High | Remote-focused global |
| `infojobs_api.py` | `apify.api_key` | High | Spain board; Apify actor |
| `reed.py` | `reed.api_key` | Medium | UK board |
| `job_room_swiss.py` | `apify.api_key` | Medium | Same key as infojobs |
| `usajobs.py` | `usajobs.api_key` + `usajobs.user_agent` | Low | US federal only; real email required in user_agent |
| `careerjet.py` | `careerjet.affid` | Medium | Multi-country; E1 source, just needs affid |

---

## Rules

1. **Check config first** — run Step 0 before touching any plugin. Do not guess which keys are present.
2. **Quota awareness** — Adzuna: 1,000 calls/month. Print the estimated call count before running Adzuna. If the plugin fetches multiple countries × multiple pages, calculate first: `countries × pages × 1 call/page`. Abort if the estimate exceeds 50 calls.
3. **`scripts/run_jobs.py` is the DB-free runner** — writes to `data/jobs_YYYY-MM-DD.json`, not the SQLite DB. Use it for all testing. Same flags as `scout search`.
4. **Decision table:**

   | Signal | Decision |
   |---|---|
   | Returns ≥5 normalized records with valid title + url | Mark `OK` in CLAUDE.md |
   | Returns 0 records, no error | Mark `SUSPECT` — note query params tried; try a broader query before giving up |
   | Auth error (401 / 403) | Verify key is correct in config; if correct → mark `DEAD — auth rejected` |
   | 404 / DNS / timeout | Mark `DEAD` |
   | Quota exceeded | Stop for that source — note remaining quota; do not retry |
   | Actor timeout (Apify) | Retry once with longer timeout; if still fails → mark `SUSPECT — actor timeout` |

5. **SKIP stub** = `src/discovery/sources/passive/<name>.py` — update the `print()` message inside `fetch()` to reflect the confirmed reason and today's date.
6. **Soft fail is already in the plugins** — verify it's there before testing. If a plugin has a bare `except: pass`, flag it — that's a silent failure and violates the no-silent-failures rule.
7. **Wrong output → stop and discuss.** Do not auto-fix unexpected results.
8. **Adzuna multi-country** — the plugin fetches multiple countries. Before running, check `max_pages_per_source` in config (default 5). With 15 countries × 5 pages = 75 calls — too many. Confirm the plugin caps per-country pages (not total), and reduce to 1–2 pages per country for the test run.

---

## Step 0 — Config pre-check

Before testing anything, run this to see which keys are present:

```python
# scripts/probe_e2_config_check.py
import yaml

with open("config/config.yaml") as f:
    cfg = yaml.safe_load(f)

def get_nested(d, key):
    parts = key.split(".")
    for p in parts:
        if not isinstance(d, dict):
            return None
        d = d.get(p)
    return d

checks = {
    "adzuna":         ["adzuna.app_id", "adzuna.app_key"],
    "france_travail": ["france_travail.client_id", "france_travail.client_secret"],
    "reed":           ["reed.api_key"],
    "findwork":       ["findwork.api_key"],
    "infojobs_api + job_room_swiss": ["apify.api_key"],
    "usajobs":        ["usajobs.api_key", "usajobs.user_agent"],
    "careerjet":      ["careerjet.affid"],
}

for source, keys in checks.items():
    missing = [k for k in keys if not get_nested(cfg, k)]
    if missing:
        print(f"  ✗ {source} — MISSING: {missing}")
    else:
        print(f"  ✓ {source} — all keys present")
```

Run: `python scripts/probe_e2_config_check.py`

Record the output in the tracker before doing anything else.

---

## Step 1 — TheMuse (no key, test immediately)

Public API — test regardless of Step 0 results.

```bash
python scripts/run_jobs.py --source themuse --refresh
```

TheMuse is **category-based** — no keyword search. The plugin filters by category (product
management, operations, etc.). Check that the categories in the plugin cover the target roles.
Expected: ≥5 records with valid `title`, `url`, `posting_language`.

If 0 results: open the plugin and check which category codes are being used. TheMuse category
IDs can change — verify against the live API response (`/api/jobs?category=product`).

---

## Step 2 — Test key-present sources

For each source where Step 0 shows ✓, run in this order:

### 2a — Findwork
```bash
python scripts/run_jobs.py --source findwork --refresh
```
Remote-focused global board. Expected: ≥10 records with `remote=True` on most.

### 2b — France Travail
```bash
python scripts/run_jobs.py --source france_travail --refresh
```
OAuth2 flow runs at startup — if it fails, check `client_id`/`client_secret` are correct.
Expected: ≥20 records, all `posting_language=fr`.

### 2c — Adzuna
Before running, open `src/discovery/sources/passive/adzuna.py` and check:
- How many countries does it fetch? List them.
- What is `max_pages_per_source` applied to — per-country or total?
- Estimated call count = `N_countries × pages_per_country`

Print the estimate. If > 30 calls → reduce `max_pages_per_source` for this test to 1, run
with `--refresh`, then restore the config. Report estimate in the output tracker.

```bash
python scripts/run_jobs.py --source adzuna --refresh
```

Expected: largest result set of all sources (100–200+ records across countries).

### 2d — InfoJobs (Spain)
```bash
python scripts/run_jobs.py --source infojobs_api --refresh
```
Apify actor runs synchronously; allow up to 2 minutes. Expected: ≥20 Spanish job listings.

### 2e — Careerjet
```bash
python scripts/run_jobs.py --source careerjet --refresh
```
Multi-country board. Expected: ≥20 records across FR/ES/remote.

### 2f — Reed
```bash
python scripts/run_jobs.py --source reed --refresh
```
UK board with Basic auth (key as username, blank password). Expected: ≥10 UK/remote records.

### 2g — Swiss Job Room
```bash
python scripts/run_jobs.py --source job_room_swiss --refresh
```
Same Apify key as infojobs. Expected: Swiss listings; most will be filtered (not remote, not
Barcelona) — a low kept count is expected. Confirm the plugin itself returns raw records before
the keep filter drops them.

### 2h — USAJobs
```bash
python scripts/run_jobs.py --source usajobs --refresh
```
US federal only. The `user_agent` config field must be a real email — USAJobs rejects generic
strings. Expected: low result count; most filtered. Test that the plugin returns raw records.

---

## Step 3 — Register missing keys

For each source where Step 0 shows ✗:

| Source | Registration URL | Time to key |
|---|---|---|
| Adzuna | https://developer.adzuna.com | Instant |
| France Travail | https://francetravail.io/partenaires | Instant |
| Reed | https://www.reed.co.uk/developers | Instant |
| Findwork | https://findwork.dev/developers | Instant |
| Apify (infojobs + swiss) | https://apify.com | Instant |
| USAJobs | https://developer.usajobs.gov | ~1 day |
| Careerjet | https://www.careerjet.com/partners/ | Instant |

After registering, add keys to `config/config.yaml` exactly as shown in
`config/config.example.yaml`. Then re-run Step 2 for that source.

**Do not commit `config/config.yaml`** — it is gitignored.

---

## Step 4 — 0-result sources

If a source returns 0 records with no error:
1. Check the query params in the plugin — keyword, location, remote filter
2. Try a broader query (remove location filter, use a simpler keyword like "product")
3. If still 0 → mark `SUSPECT`; record in the tracker what was tried

Do NOT mark a source DEAD based on 0 results alone without trying at least 2 query variations.

---

## Output format

Same normalized schema as all other plugins — no new fields:

```json
{
  "source": "findwork",
  "external_id": "abc123",
  "title": "Product Manager",
  "company_name": "Acme Corp",
  "company_domain": "acme.com",
  "url": "https://findwork.dev/jobs/abc123",
  "location": "Remote",
  "remote": true,
  "salary_min": null,
  "salary_max": null,
  "salary_currency": null,
  "posting_language": "en",
  "date_posted": "2026-09-10",
  "date_found": "2026-09-10",
  "tags": [],
  "apply_url": null,
  "contact_email": null,
  "contact_name": null,
  "contact_phone": null,
  "raw_data": {}
}
```

---

## Testing

```bash
# Per source (DB-free, writes to data/jobs_YYYY-MM-DD.json):
python scripts/run_jobs.py --source <name> --refresh

# After all done:
python scripts/run_jobs.py --refresh
# → Compare total job count to post-E13 baseline
```

Spot-check: `title`, `url`, `remote` are non-empty and correct on the first 5 records per source.

---

## Output tracker

| Source | Key present? | Test result | Raw records | Kept after filter | Status | Notes |
|---|---|---|---|---|---|---|
| themuse | n/a | ? | ? | ? | ? | Category IDs to verify |
| france_travail | ? | ? | ? | ? | ? | OAuth2 |
| adzuna | ? | ? | ? | ? | ? | Estimated calls: ? |
| findwork | ? | ? | ? | ? | ? | |
| infojobs_api | ? | ? | ? | ? | ? | Apify |
| reed | ? | ? | ? | ? | ? | UK |
| job_room_swiss | ? | ? | ? | ? | ? | Apify |
| usajobs | ? | ? | ? | ? | ? | US federal |
| careerjet | ? | ? | ? | ? | ? | affid |

**"Raw records"** = what the plugin returns before the keep filter. **"Kept after filter"** = what
actually lands in the output. A large raw/kept gap is expected for USAJobs and Swiss Job Room
(not remote, not Barcelona) — that is normal, not a bug.

---

## Standing rules

1. Update `src/discovery/CLAUDE.md` — change each source from `UNVERIFIED`/`SKIPPED` to its final status
2. Update `config/config.example.yaml` — confirm all tested keys have placeholder entries
3. Update `docs/api-registrations.md` — mark each source as registered/tested
4. Update `~/.claude/projects/.../memory/project_plugin_progress.md` with E2 results
5. Update `docs/session-prompts/README.md` with E2 entry
6. Commit and push to main when done

---

## How to run scout (reference)

```bash
python scripts/run_jobs.py --source <name> --refresh
python scripts/run_jobs.py --refresh
```

Baseline before this session: post-E13 job count (update here before starting).
