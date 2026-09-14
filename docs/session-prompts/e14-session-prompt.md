# E14 Session Prompt — LinkedIn Guest API Plugin

Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

Build a working `linkedin.py` passive source plugin using LinkedIn's **public guest API** —
no credentials, no login, no Playwright required. LinkedIn serves job search results through
an anonymous HTTP endpoint (`/jobs-guest/jobs/api/seeMoreJobPostings/`) that works with plain
`requests`. This session probes the endpoint live, discovers the current HTML card structure,
and ships a fully working plugin.

**Scope:**
- One new plugin: `src/discovery/sources/passive/linkedin.py`
- No login, no cookies, no account required for this version
- Plain `requests` scraper — `NEEDS_BROWSER = False`
- Remote Product Manager search (English, global)
- Conservative page cap (≤5 pages per run to avoid rate limiting)

**Not in scope:**
- Cookie/session-based scraping (LinkedIn account login) — that is the escalation path if
  this version returns too few results; do not build it now
- Any changes to other existing plugins
- Any new config keys (no credentials needed)
- Indeed, Glassdoor, Wellfound — already built in the prior session (2026-09-14)

---

## Context — what was built in the prior session (2026-09-14)

These are now working and do NOT need to be touched:
- `src/discovery/sources/passive/indeed_es.py` — Playwright, `div.job_seen_beacon` cards, 15 records
- `src/discovery/sources/passive/indeed_fr.py` — Playwright, same structure, French locale, 12 records
- `src/discovery/sources/passive/glassdoor.py` — Playwright, `li[data-jobid]` cards, 30 records
- `src/discovery/sources/passive/wellfound.py` — Playwright, `a[href^='/jobs/']` links, 40 records
- `src/discovery/browser.py` — updated in that session; now has a `wait_until` parameter
  (default `"networkidle"`, wellfound uses `"domcontentloaded"` to avoid SPA timeout)

---

## Step 1 — Probe the LinkedIn guest API

Before writing any plugin code, confirm the endpoint works and inspect the current response
structure. **LinkedIn changes their markup regularly — do not rely on any selector mentioned
in this prompt without verifying it live first.**

Write a temporary probe script (in the scratchpad, not in the project):

```python
import requests
from bs4 import BeautifulSoup

BASE = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/"
params = {
    "keywords": "product manager",
    "location": "",
    "f_WT": "2",       # remote only
    "start": "0",
}
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}

r = requests.get(BASE, params=params, headers=headers, timeout=15, verify=False)
print(f"Status: {r.status_code}  |  Content-Type: {r.headers.get('Content-Type','?')}")
print(f"Body length: {len(r.text)}")
print(f"\n--- First 3000 chars ---\n{r.text[:3000]}")

# Parse and inspect structure
soup = BeautifulSoup(r.text, "lxml")
cards = soup.find_all("li")
print(f"\nTop-level <li> elements: {len(cards)}")

if cards:
    c = cards[0]
    print(f"\n=== First card HTML (first 2000 chars) ===\n{str(c)[:2000]}")

    # Walk all data-* attributes
    print("\nAll data-* attrs in first card:")
    for el in c.find_all(True):
        da = {k: v for k, v in el.attrs.items() if k.startswith("data-")}
        if da:
            print(f"  <{el.name}> {da}")

    # All <a> links
    print("\nAll <a> in first card:")
    for a in c.find_all("a"):
        print(f"  href={a.get('href','')[:80]!r}  text={a.get_text(strip=True)[:50]!r}")

    # All text nodes in order
    texts = [t.strip() for t in c.stripped_strings if t.strip()]
    print(f"\nAll text nodes: {texts[:15]}")
```

**Decision based on probe result:**

| Signal | Decision |
|---|---|
| HTTP 200 + HTML with `<li>` job cards | Build plugin (proceed to Step 2) |
| HTTP 429 / 999 / redirect to login page | Document the block, do not build; report to user |
| HTTP 200 but empty body or no `<li>` | Try with `start=0` and different `f_WT` values; if still empty, report |

If the endpoint returns job cards, also check pagination:
```python
# Probe page 2 (start=25) to confirm pagination works
params["start"] = "25"
r2 = requests.get(BASE, params=params, headers=headers, timeout=15, verify=False)
print(f"Page 2 status: {r2.status_code}  |  length: {len(r2.text)}")
```

---

## Step 2 — Identify the card selectors

From the probe HTML, identify the stable selectors for:
- **Job ID** — likely in a `data-entity-urn` attribute (e.g. `urn:li:jobPosting:123456789`)
  or `data-job-id` attribute on the `<li>` or an inner element
- **Title** — likely in an `<h3>` or `<a>` element
- **Company** — likely in an `<h4>` or a nested `<a>`
- **Location** — likely in a `<span>` element
- **Date** — likely in a `<time datetime="YYYY-MM-DD">` element
- **Job URL** — from the main `<a href>` link; note that LinkedIn job URLs contain
  `/jobs/view/{id}/` — the job ID can also be extracted from the URL

**Do not guess selectors — read them from the actual probe output.** Record the exact
selectors you found before proceeding.

---

## Step 3 — Implement `linkedin.py`

File: `src/discovery/sources/passive/linkedin.py`

```
SOURCE_NAME = "linkedin"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 10
NEEDS_BROWSER = False
```

**Fetch approach:**
- Plain `requests.get` — no Playwright
- URL: `https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/`
- Params: `keywords=product+manager`, `f_WT=2` (remote), `start={page * 25}`
- Parse response as HTML with BeautifulSoup/lxml
- Deduplicate on job ID

**Pagination:**
- `start` increments by 25 per page
- Stop when response body is empty or contains no `<li>` cards
- Hard cap: `self.max_pages` from config (default 5 for conservative rate limiting)

**Rate limiting:**
- Add a 2-second delay between page requests (`time.sleep(2)`)
- If a 429 response is received, stop immediately and return what was collected so far
  (do not retry — log a warning)

**Cache:**
- `_load_cache()` at the start of `fetch()`
- `_save_cache(records)` before returning, only if ≥1 record was collected

**BaseSource contract — must follow exactly:**
```python
class BaseSource:
    def __init__(self, config: dict):
        # config has: network.max_pages_per_source, cache_dir
    def fetch(self, profile: dict) -> list[dict]:   # returns raw records
    def normalize(self, raw: dict) -> dict           # returns normalized job dict
```

**normalize() output — all fields required:**
```json
{
  "source": "linkedin",
  "external_id": "<job_id>",
  "title": "...",
  "company_name": "...",
  "company_domain": null,
  "url": "https://www.linkedin.com/jobs/view/<job_id>/",
  "location": "...",
  "remote": true,
  "salary_min": null,
  "salary_max": null,
  "salary_currency": null,
  "posting_language": "en",
  "date_posted": "YYYY-MM-DD",
  "date_found": "<today>",
  "tags": [],
  "description": null,
  "apply_url": null,
  "contact_email": null,
  "contact_name": null,
  "contact_phone": null,
  "raw_data": {}
}
```

Notes:
- `salary_*` — LinkedIn does not include salary in guest API results; leave `null`
- `description` — LinkedIn guest API returns no description in list results, and per-job detail
  pages are login-gated. Set `description=None` directly — **do NOT call `self._fetch_description()`**
  on each job, it would add ~N blocked requests with zero yield. This is a known, intentional
  exception to the project's "description for every record" rule; add a comment in the plugin
  explaining why (`# LinkedIn detail pages are login-gated — description unavailable via guest API`).
- `remote` — `True` for all results since we're filtering with `f_WT=2`; double-check by
  scanning the location text for "remote" as a fallback
- `posting_language` — use `self._detect_language(title or "")` (already on BaseSource) rather
  than re-implementing; defaults to `"en"` when no FR/ES keywords match
- `date_posted` — parse from the `<time datetime="...">` attribute directly (ISO date already)

---

## Step 4 — Test

```bash
# From project root:
python scripts/run_jobs.py --source linkedin --refresh
```

Verify in output:
- ≥10 records
- `title`, `url`, `company_name` non-empty on all records
- `url` contains `/jobs/view/` (not a redirect)
- `remote` is `True` on all records
- No duplicate `external_id` values

If fewer than 10 records: check if LinkedIn returned a 429 mid-run or if pagination stopped early.
If 0 records: re-run the probe from Step 1 to see if the endpoint changed.

**Wrong output → stop and report.** Do not auto-fix.

---

## What NOT to build

- No cookie-based login or session injection
- No Playwright (this is a plain requests scraper)
- No per-job detail page fetching — no `_fetch_description()` calls
- No new config keys
- No changes to any existing plugin
- No changes to `browser.py`, `base.py`, or `scripts/run_jobs.py`

---

## Standing rules (apply at end of session)

1. **Update `src/discovery/CLAUDE.md`** — add a new **"E14 results"** section (after the E9
   table) with a `linkedin.py` row. Use format:
   `| linkedin.py | **OK (N records)** | Guest API /jobs-guest/; f_WT=2 remote filter; 25/page; N records in test |`
2. **Update `src/discovery/CLAUDE.md` source count** if the intro paragraph has one
3. **Update `CLAUDE.md` (root)** — bump "55 passive source plugins" to 56 if linkedin.py is new
4. **No memory updates needed** — this is a contained plugin build

---

## How to run scout (reference)

```bash
python scripts/run_jobs.py --source linkedin --refresh
python scripts/run_jobs.py --include-experimental --refresh
```

Cache location: `cache/passive/linkedin_YYYY-MM-DD.json`
Output: `data/raw_jobs/jobs_YYYY-MM-DD.json`
