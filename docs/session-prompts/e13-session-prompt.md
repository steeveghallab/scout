# E13 Session Prompt — Dead Source Revival

Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

7 sources previously marked SKIP have fixable paths discovered in E12 audit (2026-09-10):
correct URLs, a new domain, or a working alternative API. 4 more are unconfirmed dead
(connection errors that may have been transient). This session revives as many as possible.

Priority 1 (HIGH ROI — do first):
- `wttj` — Algolia API, no browser, ~30–50K jobs
- `hellowork` — URL fix + Playwright rebuild (also absorbs `regionsjob`)
- `working_nomads` — new clean URL, may bypass paywall
- `la_french_tech` — new public domain (welcomekit.co)

Priority 2 (MEDIUM ROI — do after P1 if time allows):
- `robert_walters_fr` — URL fix
- `meteojob` — cookie consent dismissal
- `pagepersonnel_fr` — URL fix

Re-probe only (quick requests.get, 2 min each):
- `licorne_society`, `urban_linker`, `hibyrd`, `getpro` — were connection errors in E4; check if now reachable

**Not in scope:**
- Confirmed dead plugins (shakers, joinup_ch, agile_france, reforge_jobs, etc.) — leave as SKIP
- ToS-risk plugins (indeed_es, indeed_fr, glassdoor, wellfound, tietalent) — do not touch
- Low-ROI/difficult plugins (cadremploi, frenchproduit, jobrapido_fr, chooseyourboss, jobijoba_fr)
- Any new sources not already in `sources/passive/`
- E2 API-key sources

---

## Rules

1. **Probe before building** — for P1/P2 sources, confirm the URL/approach returns job data before writing plugin logic.
2. **Decision table for probe results:**

   | Signal | Decision |
   |---|---|
   | Job cards visible / API returns ≥5 records | Build plugin |
   | Paywall / login wall / 0 results after wait | Update SKIP stub with new message; mark in output tracker |
   | 404 / DNS / connection error | Update SKIP stub; mark dead in tracker |

   **SKIP stub** = `src/discovery/sources/passive/<name>.py` — update the `print()` message inside `fetch()` to reflect the new confirmed reason and date. Do not delete the file.

3. **WTTJ Algolia key is external — store in config**, not hardcoded. Key: add `wttj.algolia_key` to `config.example.yaml` and load from there. If the key returns 403, update it from WTTJ's JS bundle (browser DevTools → Network → `*.algolia.net` request headers).
4. **NEEDS_BROWSER stays True on every browser plugin** — even after rebuilding.
5. **Soft fail** — catch all exceptions, return `[]` with a warning; never crash the run.
6. **Cache required on every plugin** — `_load_cache()` at start, `_save_cache(records)` before return.
7. **Test each built plugin before moving to the next** — exact command in Testing section.
8. **Wrong output → stop and discuss.** Do not auto-fix unexpected results.
9. **Re-probe sources** (connection errors) use `requests.get(url, timeout=15)` only — no Playwright needed to check reachability.

---

## Step 1 — Priority 1: WTTJ Algolia API rewrite

**Approach**: WTTJ removed public job search from the browser UI but their Algolia search API
remains accessible with a public read-only key embedded in their frontend JS.

API details (verified 2026-09-10; key may change on WTTJ deploys):
- Endpoint: `POST https://csekhvms53-dsn.algolia.net/1/indexes/*/queries`
- App ID header: `X-Algolia-Application-Id: CSEKHVMS53`
- API key header: `X-Algolia-Api-Key: <wttj.algolia_key from config>`
- Content-Type: `application/x-www-form-urlencoded`
- Index: `wk_cms_jobs_production`

Request body (JSON):
```json
{
  "requests": [{
    "indexName": "wk_cms_jobs_production",
    "params": "query=product+manager&hitsPerPage=100&page=0&filters=contract_type%3AFULL_TIME"
  }]
}
```

Response: `{"results": [{"hits": [...], "nbHits": N, "page": 0, "nbPages": M}]}`

Key hit fields to normalize:
- `name` → title
- `organization.name` → company_name
- `organization.website` → company_domain
- `slug` → `https://www.welcometothejungle.com/jobs/<slug>` → url
- `contract_type` → ignore; set `remote=True` when `remote.type == "fullRemote"` or `"hybrid"`
- `published_at` → date_posted (ISO format)
- `language` or locale → posting_language
- `salary_min_annual` / `salary_max_annual` → salary_min/max; `salary_currency`
- Pagination: iterate `page` 0 → `nbPages-1`, cap at `max_pages` from config

**No browser needed** — set `NEEDS_BROWSER = False` on the rebuilt plugin.

Add to `config.example.yaml`:
```yaml
wttj:
  algolia_key: "YOUR_WTTJ_ALGOLIA_KEY"   # public read-only key — get from WTTJ JS bundle (DevTools → Network → *.algolia.net); update if 403
```

The actual key value goes in `config/config.yaml` (not committed). Never put real keys in `config.example.yaml`.

---

## Step 2 — Priority 1: HelloWork URL fix + rebuild

**Current SKIP reason**: URL `/fr-fr/emplois/recherche.html?k=product+manager&c=8` returns 404.

**Correct URL** (confirmed live 2026-09-03, 650+ jobs):
```
https://www.hellowork.com/fr-fr/emploi/metier_product-manager.html
```

Also try alternate keyword variants for pagination:
- `?page=2`, `?page=3` etc. (check page parameter format from the live URL)

Build as Playwright plugin (JS-rendered). Probe first:
```python
# scripts/probe_e13_hellowork.py  (temporary — do not commit)
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

URL = "https://www.hellowork.com/fr-fr/emploi/metier_product-manager.html"
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
    page.goto(URL, wait_until="networkidle", timeout=25000)
    page.wait_for_timeout(4000)
    soup = BeautifulSoup(page.content(), "lxml")
    links = [a["href"] for a in soup.find_all("a", href=True) if "/emploi/" in a["href"]]
    print(f"Job links found: {len(links)}")
    print(links[:5])
    browser.close()
```

If ≥5 job links → build full plugin. Map cards → standard schema; `posting_language="fr"`.

Note: `regionsjob` is already dead (redirects to HelloWork). No separate regionsjob plugin needed.

---

## Step 3 — Priority 1: Working Nomads new URL

**Current SKIP reason**: old URL `?category=product-management` is behind premium paywall.

**New URLs to probe** (login-free claim not yet verified — must confirm):
```
https://www.workingnomads.com/remote-product-management-jobs
https://www.workingnomads.com/remote-product-manager-jobs
https://www.workingnomads.com/remote-product-owner-jobs
```

Probe with plain `requests.get` first (site may be server-rendered):
```python
import requests
for url in [
    "https://www.workingnomads.com/remote-product-management-jobs",
    "https://www.workingnomads.com/remote-product-manager-jobs",
]:
    r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"})
    print(url, r.status_code, len(r.content))
```

If server-rendered HTML with job links → build as HTML scraper (no browser).
If JS-rendered → build as Playwright plugin.
If paywalled / login-required → update SKIP stub: "paywall on all known URL patterns as of E13".

Fetch all three URL categories, deduplicate by `dedup_hash`.

---

## Step 4 — Priority 1: La French Tech — new domain

**Current SKIP reason**: `jobs.lafrenchtech.com` DNS dead.

**New domain** (confirmed live Sep 2026):
```
https://la-french-tech.welcomekit.co/
```

This is a WelcomeKit-powered job board showing jobs from La French Tech member companies
(Back Market, Blablacar, Brevo, Ecovadis, Vestiaire Collective, etc.).

Probe with `requests.get` first — WelcomeKit boards are sometimes server-rendered:
```python
r = requests.get("https://la-french-tech.welcomekit.co/", timeout=15, headers={...})
print(r.status_code, len(r.content))
```

If server HTML contains job cards → build HTML scraper.
If JS-required → build Playwright plugin.

There is no need for an API key — the job board is publicly browsable.
The WelcomeKit employer API at `developers.welcomekit.co` is employer-facing (requires OAuth) —
do NOT use it; scrape the public board page instead.

---

## Step 5 — Priority 2: Robert Walters URL fix

**Current SKIP reason**: used homepage URL `/` which has no job listings.

**Correct URL** (confirmed live Sep 2026):
```
https://www.robertwalters.fr/expertise/marketing-et-commercial/offres-d-emploi-chef-de-produit.html
```

Also try: `https://www.robertwalters.fr/offres-d-emploi.html` (general list) for broader reach.

Probe with `requests.get` — may be server-rendered (Robert Walters uses a traditional CMS).
If server HTML has job links → build HTML scraper.
If JS-rendered → Playwright.

---

## Step 6 — Priority 2: Meteojob cookie dismissal

**Current SKIP reason**: Playwright renders the page but cookie consent dialog blocks everything.

The cookie wall on meteojob.com is a standard Didomi/OneTrust banner — dismissable via click.

Approach in Playwright:
```python
page.goto(url, wait_until="domcontentloaded", timeout=20000)
# Try standard consent button selectors
for sel in [
    "#didomi-notice-agree-button",
    "#onetrust-accept-btn-handler",
    ".onetrust-accept-btn-handler",
    "button[id*='accept']",
    "button[class*='accept']",
]:
    try:
        page.wait_for_selector(sel, timeout=3000)
        page.locator(sel).click(force=True)
        page.wait_for_timeout(2000)
        break
    except:
        continue
# Now wait for job cards
page.wait_for_selector("<job-card-selector>", timeout=15000)
```

Probe with this approach first. If job cards appear after consent dismissal → build full plugin.

**Search URL**:
```
https://www.meteojob.com/jobsearch/offres?q=product+manager&l=teletravail
```

---

## Step 7 — Priority 2: PagePersonnel URL fix

**Current SKIP reason**: URL `/offre-emploi/` returns 200 but 0 job links (JS-rendered with wrong path).

**Correct URL** (confirmed pattern Sep 2026):
```
https://www.pagepersonnel.fr/jobs/chef-de-produit/france
```

Known JS-rendered (previous probe returned 200 but 0 job links in server HTML) — probe directly with Playwright, not `requests.get`. If job cards render → build plugin. `posting_language="fr"`.

---

## Step 8 — Re-probe connection-error sources

Quick check — use `requests.get(url, timeout=15)` only.

| Source | URL |
|---|---|
| licorne_society | https://jobs.licornesociety.com/ |
| urban_linker | https://www.urban-linker.com/offres-emploi |
| hibyrd | https://www.hibyrd.com/jobs |
| getpro | https://www.getpro.com/candidats/jobs |

For each:
- **200 with content** → note status; if job cards visible, add to probe queue for Playwright
- **404 / DNS / timeout** → update SKIP stub with confirmed-dead message and today's date
- **Login wall** → update SKIP stub

Script:
```python
# scripts/probe_e13_reprobe.py  (temporary — do not commit)
import requests
SOURCES = {
    "licorne_society": "https://jobs.licornesociety.com/",
    "urban_linker": "https://www.urban-linker.com/offres-emploi",
    "hibyrd": "https://www.hibyrd.com/jobs",
    "getpro": "https://www.getpro.com/candidats/jobs",
}
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
for name, url in SOURCES.items():
    try:
        r = requests.get(url, headers=headers, timeout=15)
        print(f"[{name}] {r.status_code} — {len(r.content)} bytes")
    except Exception as e:
        print(f"[{name}] ERROR: {e}")
```

---

## Output format

Same normalized schema as all plugins — no new fields:

```json
{
  "source": "wttj",
  "external_id": "abc123",
  "title": "Product Manager",
  "company_name": "Acme Corp",
  "company_domain": "acme.com",
  "url": "https://www.welcometothejungle.com/jobs/abc123",
  "location": "Paris, France",
  "remote": true,
  "salary_min": 60000,
  "salary_max": 80000,
  "salary_currency": "EUR",
  "posting_language": "fr",
  "date_posted": "2026-09-01",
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

## What NOT to build

- No login flows — login-walled → mark DEAD and move on
- No CAPTCHA bypass logic — CAPTCHA → mark DEAD and move on
- No new fields in the schema
- No changes to `browser.py` — it is already built and working
- Do NOT attempt cadremploi, frenchproduit, jobrapido_fr, chooseyourboss, jobijoba_fr — explicitly low ROI

---

## Testing

`scripts/run_jobs.py` is the DB-free test runner — it writes to `data/jobs_YYYY-MM-DD.json` instead of the SQLite DB. Use it for all plugin testing in this session. It accepts the same flags as `scout search`.

```bash
# After each plugin rebuilt:
python scripts/run_jobs.py --source <name> --refresh

# Verify in output: ≥5 records, title + url + remote non-empty on first results

# After all done:
python scripts/run_jobs.py --include-experimental --refresh
# → Compare total job count to baseline (~1,400+ jobs)
```

Spot-check: verify `title`, `url`, `remote` are correct for first 5 records per source.

---

## Output tracker

### Priority 1

| Source | Probe result | Plugin built? | Jobs in test | Notes |
|---|---|---|---|---|
| wttj | ? | ? | ? | Algolia API key may need refresh if 403 |
| hellowork | ? | ? | ? | Correct URL: /fr-fr/emploi/metier_product-manager.html |
| working_nomads | ? | ? | ? | Verify new URL is login-free before building |
| la_french_tech | ? | ? | ? | welcomekit.co — public board |

### Priority 2

| Source | Probe result | Plugin built? | Jobs in test | Notes |
|---|---|---|---|---|
| robert_walters_fr | ? | ? | ? | Chef de produit URL |
| meteojob | ? | ? | ? | Cookie dismissal approach |
| pagepersonnel_fr | ? | ? | ? | /jobs/chef-de-produit/france |

### Re-probe

| Source | HTTP status | Action taken |
|---|---|---|
| licorne_society | ? | ? |
| urban_linker | ? | ? |
| hibyrd | ? | ? |
| getpro | ? | ? |

---

## Standing rules

1. Update `docs/dead-sources.md` — move fixed sources out of their section into a "Fixed in E13" note
2. Update `src/discovery/CLAUDE.md` — mark each source with final E13 status
3. Update `config/config.example.yaml` — add `wttj.algolia_key`
4. Update `~/.claude/projects/.../memory/project_plugin_progress.md` with E13 results
5. Update `docs/session-prompts/README.md` index with E13 entry
6. Commit and push to main when done

---

## How to run scout (reference)

```bash
python scripts/run_jobs.py --source <name> --refresh
python scripts/run_jobs.py --include-experimental --refresh
```

Baseline before this session: **~29 sources, ~1,400+ jobs/run (with experimental).**
