# E11 Session Prompt — Playwright Infrastructure + P2 NEEDS_BROWSER Plugins

Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

Set up Playwright browser automation and build working plugins for the P2 NEEDS_BROWSER sources
(10 sources confirmed JS-only in E4/E1). These are real job boards that require a browser to
render listings — server HTML is empty or config-only.

**Scope of this session:**
- wttj, working_nomads (E1 — confirmed NEEDS_BROWSER)
- dynamite_jobs, germantechjobs_de, swissdevjobs_ch, jobtic_ch, manfred, shakers, fourday_week, joinup_ch (P2 — confirmed NEEDS_BROWSER in E4)

**Not in scope:**
- P3 French boards (apec_fr, cadremploi, hellowork, etc.) — next session
- P4 French agencies — mostly 404/connection error, low value
- P5 communities (scrum_league, frenchproduit, women_in_product) — next session
- Indeed, Glassdoor, Wellfound, tietalent — **ToS risk or login-walled, do not touch**

---

## Step 1 — Install Playwright

```bash
pip install playwright
playwright install chromium
```

Verify:
```python
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto("https://example.com")
    print(page.title())
    browser.close()
```

---

## Step 2 — Build shared browser helper

Create `src/discovery/browser.py` — a thin wrapper used by all NEEDS_BROWSER plugins.

**What it must do:**
- Launch Chromium in headless mode
- Set a realistic User-Agent
- Navigate to a URL and wait for network idle
- Return the rendered HTML as a string
- Accept a `wait_for` CSS selector parameter — wait until that element appears before returning
- Accept a `timeout` parameter (milliseconds, default 15000)
- Raise `BrowserNotAvailableError` (defined in this file) if Playwright is not installed — so the
  plugin can catch it and return an empty list cleanly rather than crashing the whole run

```python
class BrowserNotAvailableError(Exception):
    pass

def fetch_rendered(url: str, wait_for: str = None, timeout: int = 15000) -> str:
    """Return fully rendered HTML for url. Raises BrowserNotAvailableError if playwright not installed."""
    ...
```

Do not add pagination logic here — each plugin handles its own pagination.

---

## Rules

1. **Probe before building** — confirm jobs are visible in rendered HTML before writing the plugin
2. **`BrowserNotAvailableError` must be caught** — plugin returns `[]` cleanly if Playwright not installed
3. **Cache still required** — same cache rules as all other plugins (`_load_cache` / `_save_cache`)
4. **`NEEDS_BROWSER = True` stays on the class** — even after building; it signals the orchestrator
5. **Soft fail** — if render times out or CAPTCHA appears, return `[]` with a warning; do not crash
6. **Wrong output → stop and discuss** — do not auto-fix unexpected results
7. **Test each source before moving to the next** — `python scripts/run_jobs.py --source <name> --refresh`

---

## Step 3 — Probe each source with Playwright

For each of the 10 sources, create a **temporary** script at `scripts/probe_browser.py`, run it
manually, then discard it. Do not commit it.

```python
from discovery.browser import fetch_rendered
from bs4 import BeautifulSoup

html = fetch_rendered("URL_HERE", timeout=20000)
soup = BeautifulSoup(html, "lxml")
print(len(html), "bytes rendered")

# Look for job cards
links = [a['href'] for a in soup.find_all("a", href=True)
         if any(x in a['href'] for x in ['/job', '/position', '/offer', '/empleo', '/stelle'])]
print(f"Job-like links: {len(links)}")
print(links[:5])

# Look for structured data
import json
scripts = soup.find_all("script", type="application/ld+json")
for s in scripts:
    try: print(json.loads(s.string).get("@type"))
    except: pass
```

Decision after probe:

| Signal | Decision |
|---|---|
| Job cards visible in rendered HTML | Build plugin |
| `application/ld+json` with `JobPosting` type | Extract from structured data — preferred |
| Job data in a JS variable or `__NEXT_DATA__` after render | Extract from script tag |
| Login wall / CAPTCHA / 0 jobs after render | Record result in output tracker, skip source |
| Fewer than 5 job links after render | Probably gated or wrong URL — investigate once, then skip |

Record probe results in the output tracker before moving to Step 4.

---

## Per-source notes

Sources with a `query=` param in the URL accept a keyword filter — use it. Sources with a bare
base URL show all listings by default; no keyword injection needed unless the source's API
supports it.

| Source | URL | What to look for after render |
|---|---|---|
| wttj | https://www.welcometothejungle.com/en/jobs?query=product+manager | `li[data-testid='search-results-list-item']` (from E4 skeleton) |
| working_nomads | https://www.workingnomads.com/jobs | AngularJS — check if jobs load after render |
| dynamite_jobs | https://www.dynamitejobs.com/remote-jobs | SPA confirmed E4 — probe rendered HTML |
| germantechjobs_de | https://germantechjobs.de/jobs/product-manager | JS shell 4.7KB confirmed E4 — probe rendered |
| swissdevjobs_ch | https://swissdevjobs.ch/jobs | JS shell 4.7KB confirmed E4 — probe rendered |
| jobtic_ch | https://www.jobtic.ch | Explicit JS-required message confirmed E4 |
| manfred | https://www.getmanfred.com/ofertas-empleo | Next.js SPA, config-only `__NEXT_DATA__` confirmed E4 |
| shakers | https://www.shakers.com/en/jobs | No job links in server HTML confirmed E4 |
| fourday_week | https://4dayweek.io/remote-jobs | SPA nav-only server HTML confirmed E4 |
| joinup_ch | https://www.joinup.ch/jobs | Apollo GraphQL SPA confirmed E4 |

For joinup_ch specifically: after render, check for GraphQL responses in `window.__APOLLO_STATE__`
or similar — GraphQL data is sometimes embedded in the page after hydration.

---

## Step 4 — Build each working plugin

Each NEEDS_BROWSER plugin replaces its `requests.get()` call with `fetch_rendered()` from
`discovery.browser`. Everything else (normalize, dedup_hash, cache, keep-filter) stays identical
to standard plugins.

**Plugin skeleton for browser sources:**

```python
from discovery.base import BaseSource
from discovery.browser import fetch_rendered, BrowserNotAvailableError

SOURCE_NAME = "example"
SOURCE_TIER = "experimental"
NEEDS_BROWSER = True
MIN_EXPECTED_RESULTS = 5

class ExampleSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        cached = self._load_cache()
        if cached is not None:
            return cached

        try:
            html = fetch_rendered("https://example.com/jobs", wait_for="ul.jobs", timeout=20000)
        except BrowserNotAvailableError:
            self._log_warn("Playwright not installed — skipping")
            return []

        # parse html → records
        records = [...]

        self._save_cache(records)
        return records
```

Pagination with Playwright: fetch page 1, check for a "next" button or page param, fetch
subsequent pages in a loop up to `self.max_pages`. Use `fetch_rendered()` for each page.

---

## Output format

Browser plugins output the **same normalized schema** as all standard plugins — no new fields.
`fetch_rendered()` returns a plain HTML string (or raises `BrowserNotAvailableError`); the plugin
is responsible for parsing it into records matching the standard `normalize()` contract.

Every record must include at minimum:

```json
{
  "source": "wttj",
  "external_id": "abc123",
  "title": "Product Manager",
  "company_name": "Acme Corp",
  "company_domain": null,
  "url": "https://...",
  "location": "Barcelona, Spain",
  "remote": true,
  "salary_min": null,
  "salary_max": null,
  "salary_currency": null,
  "posting_language": "en",
  "date_posted": "2026-09-08",
  "date_found": "2026-09-09",
  "tags": [],
  "apply_url": null,
  "contact_email": null,
  "contact_name": null,
  "contact_phone": null,
  "dedup_hash": "sha256...",
  "raw_data": {}
}
```

`raw_data` must be the full parsed payload — never stripped.

---

## What NOT to build

- No pagination logic in `browser.py` — each plugin handles its own
- No async version of `fetch_rendered()` — sync Playwright only
- No authentication or login flows — if a source requires login, mark it blocked and skip
- No retry logic inside `fetch_rendered()` — soft-fail at the plugin level, not the helper

---

## Testing

```bash
# After each plugin is built:
python scripts/run_jobs.py --source wttj --refresh
# → Should print N jobs; check title, company, url fields

# After all plugins:
python scripts/run_jobs.py --include-experimental --refresh
# → Browser sources run; check total count vs previous runs
```

Spot-check rendered output:
- At least 5 jobs returned per source
- `title` and `url` non-empty on every record
- `remote` field correct (True for remote boards, location-based for others)
- `raw_data` present

---

## Output tracker

| Source | Probe result | Plugin built? | Jobs in test | Notes |
|---|---|---|---|---|
| wttj | ? | ? | ? | |
| working_nomads | ? | ? | ? | |
| dynamite_jobs | ? | ? | ? | |
| germantechjobs_de | ? | ? | ? | |
| swissdevjobs_ch | ? | ? | ? | |
| jobtic_ch | ? | ? | ? | |
| manfred | ? | ? | ? | |
| shakers | ? | ? | ? | |
| fourday_week | ? | ? | ? | |
| joinup_ch | ? | ? | ? | |

---

## Standing rules

1. After all sources: update `src/discovery/CLAUDE.md` P2 section with probe results
2. Update `~/.claude/projects/.../memory/project_plugin_progress.md` with E11 results
3. Update `docs/session-prompts/README.md` index with E11 entry
4. Commit and push to main when done

---

## How to run scout (reference)

```python
python scripts/run_jobs.py --source <name> --refresh
```
