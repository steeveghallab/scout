# E5 Session Prompt — Surface Contact & Apply Fields from Every Source

## Goal

Every job posting should carry the maximum contact/apply information that the source provides.
Right now `normalize()` only extracts title, company, url, location, salary, dates.
If the source returns a recruiter name, contact email, phone, or direct apply URL — we throw it away.

This session fixes that: research every source, find what contact fields exist, update the plugins.

---

## New standard fields to add to every normalized record

Add these 4 fields to `base.py` normalize() output spec and to `src/discovery/CLAUDE.md`:

| Field | Type | Meaning |
|---|---|---|
| `apply_url` | `str \| null` | Direct application URL (may differ from job posting URL) |
| `contact_email` | `str \| null` | Email to send CV to — recruiter, HR inbox, ATS mailbox |
| `contact_name` | `str \| null` | Recruiter or hiring manager name, if provided |
| `contact_phone` | `str \| null` | Phone number, if provided |

Rules:
- Always present in every normalized record — `null` when not available
- Never guess or infer — only populate when the source explicitly provides the value
- `apply_url` = dedicated application form URL. If the source only has one URL (the posting), set `apply_url = null` (the `url` field already covers it)
- `raw_data` still stores the complete original payload — these fields are surfaced FROM raw_data, not instead of it

---

## Process for each source

1. **Read the plugin file** to understand what the source returns
2. **Check the API docs or probe the live endpoint** to confirm what fields are available
3. **Update `normalize()`** to extract the new fields where present
4. **Do NOT update `fetch()`** — raw_data already captures everything; we just need to surface it
5. Mark result as: `OK (field: value)` / `OK (nothing available)` / `NEEDS_KEY` (can't verify without API key)

---

## Source inventory — what we know so far

### Already confirmed from raw_data probe (2026-09-08)

| Source | Plugin | Known contact fields |
|---|---|---|
| remoteok | remoteok.py | `apply_url` in raw_data |
| recruitee | recruitee.py | `mailbox_email` + `careers_apply_url` in raw_data |
| lever | lever.py | `applyUrl` in raw_data |
| teamtailor | teamtailor.py | hiring org name/URL only — no personal contact |
| greenhouse | greenhouse.py | `absolute_url` in raw_data — check if different from job URL |
| arbeitnow | arbeitnow.py | nothing found — verify against docs |
| himalayas | himalayas.py | nothing found — verify against docs |
| jobicy | jobicy.py | nothing found — verify against docs |
| remotive | remotive.py | nothing found — verify against docs |
| smartrecruiters | smartrecruiters.py | nothing found — check deeper (nested objects) |
| landing_jobs | landing_jobs.py | nothing found — check for apply_url in full payload |
| personio | personio.py | XML source — check for contact fields in schema |
| ashby | ashby.py | not tested (0 results) — check API docs |
| workable | workable.py | not tested (0 results) — check API docs |
| weworkremotely | weworkremotely.py | RSS feed — check if feed items include contact |
| jobspresso | jobspresso.py | HTML scraper — check if listing page shows recruiter |
| nodesk | nodesk.py | HTML scraper — check card HTML for contact info |
| tecnoempleo | tecnoempleo.py | HTML scraper — check listing HTML for contact |
| dailyremote | dailyremote.py | HTML scraper — check article card for contact |
| remotefr | remotefr.py | HTML scraper — check listing for contact |
| jobfluent | jobfluent.py | HTML scraper — check listing for contact |
| jobgether | jobgether.py | HTML scraper — check card for contact |
| kairosds | kairosds.py | Single-company HTML — check card for contact |
| paradigma_digital | paradigma_digital.py | Single-company HTML — check listing for contact |
| jobteaser | jobteaser.py | HTML scraper — check li card for contact fields |

### NEEDS_KEY — cannot verify without API credentials

| Source | Plugin | What to check when key available |
|---|---|---|
| adzuna | adzuna.py | Check API response for `recruiter`, `apply_url`, `contact` fields |
| france_travail | france_travail.py | Check OAuth response for `contact`, `email`, `telephone` fields |
| reed | reed.py | **HIGH PRIORITY** — Reed UK listings often include recruiter name + phone |
| findwork | findwork.py | Check response for contact fields |
| infojobs_api | infojobs_api.py | **HIGH PRIORITY** — InfoJobs ES listings often include recruiter info |
| usajobs | usajobs.py | Check response for HR contact, `ApplyURI` |
| job_room_swiss | job_room_swiss.py | Check Apify actor output for contact fields |
| themuse | themuse.py | Public API — probe now, no key needed |

### NEEDS_BROWSER — skip for this session

All NEEDS_BROWSER skeletons: skip. Add a note in the skeleton docstring:
`# Contact fields: unknown — implement when Playwright support is added`

### SKIPPED sources — not a job board

careerjet.py, wttj.py, working_nomads.py — no action needed.

---

## themuse — probe now (no key needed)

```python
import requests
resp = requests.get("https://www.themuse.com/api/public/jobs?page=1&level=Senior+Level&category=Product", timeout=10, verify=False)
data = resp.json()
print(list(data['results'][0].keys()))
print(data['results'][0])
```

---

## What to update

1. **`src/discovery/base.py`** — add 4 fields to the normalize() docstring/interface
2. **Every non-NEEDS_BROWSER plugin** — add the 4 fields to `normalize()` return dict
3. **`src/discovery/CLAUDE.md`** — document the 4 new fields in the normalization rules section
4. **`docs/CLAUDE.md`** — update e5 row

---

## Standing rules (from CLAUDE.md)

- Probe before writing — confirm the field exists in a live response before adding it
- If a source needs a key and you can't test it, add the fields as `null` with a `# TODO: verify` comment
- Never guess — `null` is always better than a fabricated value
- After every plugin update: run `scout search --source <name> --test --refresh` to confirm no breakage
- Update `src/discovery/CLAUDE.md` contact-fields column after completing all sources
- Commit at end of session
