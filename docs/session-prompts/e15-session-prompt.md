# E15 Session Prompt — Credential-Free Source Plugins

Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

Five existing plugins are currently UNVERIFIED or SKIPPED because they require API credentials
no one has registered for yet. This session probes the public websites of each source and
replaces the credential-gated fetch with a credential-free scraper wherever possible.

**Sources in scope (5 total):**

| Plugin file | Current blocker | Target |
|---|---|---|
| `themuse.py` | API returns 0 results — wrong category names | Fix category names via live probe |
| `france_travail.py` | Requires OAuth2 client_id + client_secret | Replace fetch with public website scraper |
| `infojobs_api.py` | Requires `apify.api_key` | Replace with direct infojobs.net scraper |
| `job_room_swiss.py` | Requires `apify.api_key` | Replace with direct job-room.ch REST API |
| `reed.py` | Requires `reed.api_key` | Replace fetch with `__NEXT_DATA__` scraper |

**Not in scope:**
- `adzuna.py` — free key available but requires registration; skip this session
- `findwork.py` — requires Token auth, no public alternative found; skip
- `usajobs.py` — free key issued by email in minutes; skip (user can register manually)
- Any changes to plugins not listed above
- The active track, DB, outreach, or any other module

**Decision gate for each source:** probe live first. If the public endpoint returns usable data →
build. If blocked (CAPTCHA, login wall, empty results) → document and skip that source.
**Never build without a passing probe.**

---

## Context — what currently exists

All 5 plugin files are already on disk with working normalize() logic. This session changes
only the **fetch()** method and the docstring/credentials check. The normalize() is kept as-is
where possible (or adapted to match the new raw payload shape).

```
src/discovery/sources/passive/
  themuse.py           # public API, no key — but category names are wrong
  france_travail.py    # OAuth2 plugin — UNVERIFIED, replace fetch with scraper
  infojobs_api.py      # Apify actor — UNVERIFIED, replace with direct scraper
  job_room_swiss.py    # Apify actor — UNVERIFIED, try calling site's own REST API
  reed.py              # Official API — UNVERIFIED, replace with __NEXT_DATA__ scraper
```

All probe scripts go in the scratchpad directory listed in the system prompt's
`Scratchpad directory` field — not in the project folder.

---

## Source 1 — themuse (fix only)

The existing plugin sends `?category=Product Management` etc. but returns 0 results.
The Muse API probably uses different category strings.

**Probe — find valid categories:**
```python
import requests, urllib3
urllib3.disable_warnings()

# First: get all available categories from the API
r = requests.get("https://www.themuse.com/api/public/jobs", params={"page": 1}, timeout=10, verify=False)
data = r.json()
print("Sample job categories:", data["results"][0]["categories"] if data["results"] else "NO RESULTS")

# Also try fetching with no category filter to see what comes back
print(f"Total results no filter: {data.get('total')}")
print(f"Page count: {data.get('page_count')}")
```

Then try each of these category guesses and print result counts:
```python
for cat in ["Product", "Product Management", "Project Management", "Operations",
            "Business Operations", "Management", "Engineering", "Design"]:
    r = requests.get("https://www.themuse.com/api/public/jobs",
                     params={"category": cat, "page": 1}, timeout=10, verify=False)
    data = r.json()
    print(f"  {cat!r}: total={data.get('total')} results={len(data.get('results', []))}")
```

**Action:** Update `_CATEGORIES` in `themuse.py` with the working category names.
Keep the existing fetch() and normalize() logic — this is a one-line fix.

---

## Source 2 — france_travail (replace fetch with public scraper)

The official website `https://candidat.francetravail.fr/offres/recherche` lists jobs
publicly with no login. It uses server-rendered HTML or an embedded API.

**Probe — find the data source:**
```python
import requests, urllib3, re, json
urllib3.disable_warnings()
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "fr-FR,fr;q=0.9",
}

# Try 1 — public search page
r = requests.get(
    "https://candidat.francetravail.fr/offres/recherche",
    params={"motsCles": "product manager", "typeContrat": "CDI"},
    headers=HEADERS, timeout=15, verify=False
)
print(f"Status: {r.status_code}  len: {len(r.text)}")
soup = BeautifulSoup(r.text, "lxml")

# Look for job cards
for sel in ["article.result", "li.result", "[data-id-offre]", "div.media-body",
            "div[class*='result']", "div[id*='result']"]:
    els = soup.select(sel)
    if els:
        print(f"  {sel!r}: {len(els)} elements")
        print(f"  First: {str(els[0])[:400]}")

# Look for embedded JSON (Next.js / React)
scripts = soup.find_all("script", type="application/json")
print(f"JSON scripts: {len(scripts)}")
for s in scripts[:2]:
    print((s.string or "")[:500])

# Try 2 — the API the website calls internally (XHR)
r2 = requests.get(
    "https://candidat.francetravail.fr/offres/recherche/appel/details",
    params={"motsCles": "product manager", "debut": 0, "fin": 20},
    headers={**HEADERS, "Accept": "application/json"},
    timeout=15, verify=False
)
print(f"\nInternal API status: {r2.status_code}  type: {r2.headers.get('Content-Type')}")
print(r2.text[:500])
```

**Decision:**
- If the website has scrapeable job cards → build a BeautifulSoup scraper
- If there's an internal XHR JSON endpoint → use that directly
- If neither works (JS-rendered, CAPTCHA) → document and skip

**If building:** modify `france_travail.py` in place:
- Remove the `_get_token()` method and all OAuth2 code
- Replace `fetch()` with the credential-free approach
- Add a note in the docstring: "Replaced OAuth2 with public website scraper — 2026-09-14"
- Update `normalize()` only if the new raw payload shape differs from what it currently handles
- Keep `SOURCE_TIER = "core"` if the scraper is stable; downgrade to `"best_effort"` if fragile

---

## Source 3 — infojobs_api (replace Apify actor with direct scraper)

InfoJobs (infojobs.net) is Spain's largest job board. The website is public — no login
required to view search results. Research confirms no API key needed for scraping.

**Probe — find the data endpoint:**
```python
import requests, urllib3, json
urllib3.disable_warnings()
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "es-ES,es;q=0.9",
}

# Try 1 — main search page
r = requests.get(
    "https://www.infojobs.net/jobsearch/search-results/list.xhtml",
    params={"keyword": "product manager", "teleworking": "FULL_TIME"},
    headers=HEADERS, timeout=15, verify=False
)
print(f"Status: {r.status_code}  len: {len(r.text)}")
soup = BeautifulSoup(r.text, "lxml")
for sel in ["li.ij-OfferList-item", "article[data-id]", "div[data-offer-id]",
            "[class*='offer']", "section.offer"]:
    els = soup.select(sel)
    if els:
        print(f"  {sel!r}: {len(els)} elements")
        print(f"  First: {str(els[0])[:500]}")

# Try 2 — internal REST API (InfoJobs uses Angular, may call /api/9/)
r2 = requests.get(
    "https://www.infojobs.net/api/7/offer",
    params={"q": "product manager", "teleworking": "FULL_TIME", "page": 1, "maxResults": 20},
    headers={**HEADERS, "Accept": "application/json"},
    timeout=15, verify=False
)
print(f"\nInternal API status: {r2.status_code}  type: {r2.headers.get('Content-Type')}")
print(r2.text[:500])

# Try 3 — different API version
r3 = requests.get(
    "https://www.infojobs.net/api/9/offer",
    params={"q": "product manager", "teleworking": "FULL_TIME", "page": 1},
    headers={**HEADERS, "Accept": "application/json"},
    timeout=15, verify=False
)
print(f"\nAPI v9 status: {r3.status_code}")
print(r3.text[:500])
```

**Decision:**
- If a REST API endpoint returns JSON job data without auth → use it directly
- If only server-rendered HTML → build a BeautifulSoup scraper
- If blocked → document and skip

**If building:** modify `infojobs_api.py` in place:
- Remove the Apify API call and `api_key` check
- Replace `fetch()` with the credential-free approach
- Keep `SOURCE_NAME = "infojobs_api"` unchanged — changing it would break the `--source` flag and cache filenames
- Update `normalize()` to match the new raw payload shape

---

## Source 4 — job_room_swiss (call site's own public REST API directly)

The Apify actor for job-room.ch is described as calling the site's own public REST API
directly (no browser needed). This means the REST API is public — we can call it without
Apify. The goal is to find that API endpoint and call it directly.

**Probe — find the public REST API:**
```python
import requests, urllib3
urllib3.disable_warnings()

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Accept-Language": "de-CH,de;q=0.9",
}

# Try the known REST API endpoints for Swiss job portal
candidates = [
    "https://www.job-room.ch/api/v1/job-advertisements",
    "https://www.arbeit.swiss/api/v1/job-advertisements",
    "https://api.job-room.ch/api/v1/job-advertisements",
    "https://www.job-room.ch/jobsearch/api/v1/jobads",
    "https://www.arbeit.swiss/jobradar/api/v2/jobs",
]
params = {"query": "product manager", "page": 0, "size": 20}
for url in candidates:
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=10, verify=False)
        print(f"{url}")
        print(f"  status={r.status_code}  type={r.headers.get('Content-Type','?')[:40]}")
        if r.status_code == 200:
            print(f"  body: {r.text[:300]}")
    except Exception as e:
        print(f"  ERROR: {e}")

# Also probe the main website HTML
from bs4 import BeautifulSoup
r = requests.get(
    "https://www.job-room.ch/home/jobsearch",
    params={"language": "en", "query": "product manager"},
    headers={**HEADERS, "Accept": "text/html"},
    timeout=15, verify=False
)
print(f"\nMain site: {r.status_code}  len: {len(r.text)}")
soup = BeautifulSoup(r.text, "lxml")
# Look for any data in the page
for sel in ["job-ad-item", "li.job", "[class*='job']", "[data-job-id]"]:
    els = soup.select(sel)
    if els:
        print(f"  {sel!r}: {len(els)}")
```

**Decision:**
- If a public REST API responds with JSON job data → call it directly
- If only rendered by Angular/JS → document and skip (Playwright escalation for later)

**If building:** modify `job_room_swiss.py` in place — remove the Apify call, call the API directly.

---

## Source 5 — reed (replace API key with `__NEXT_DATA__` scraper)

Reed.co.uk is a Next.js site. Search result pages embed full job data in a
`<script id="__NEXT_DATA__">` tag (confirmed by prior research). This means structured JSON
job data is available without any API key.

**Probe — verify `__NEXT_DATA__` contains job listings:**
```python
import requests, urllib3, json
urllib3.disable_warnings()
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "en-GB,en;q=0.9",
}

r = requests.get(
    "https://www.reed.co.uk/jobs/product-manager-jobs",
    params={"remote": "true"},
    headers=HEADERS, timeout=15, verify=False
)
print(f"Status: {r.status_code}  len: {len(r.text)}")

soup = BeautifulSoup(r.text, "lxml")
nd = soup.find("script", id="__NEXT_DATA__")
if nd:
    data = json.loads(nd.string)
    print(f"__NEXT_DATA__ found. Keys: {list(data.keys())}")
    # Try common paths in Next.js pageProps
    props = data.get("props", {}).get("pageProps", {})
    print(f"pageProps keys: {list(props.keys())}")
    for key in props:
        val = props[key]
        if isinstance(val, list) and len(val) > 0:
            print(f"  List key '{key}': {len(val)} items, first item keys: {list(val[0].keys()) if isinstance(val[0], dict) else type(val[0])}")
        elif isinstance(val, dict):
            print(f"  Dict key '{key}': {list(val.keys())[:8]}")
else:
    print("NO __NEXT_DATA__ found")
    # Fall back — look for JSON in other script tags
    for s in soup.find_all("script", type="application/json"):
        print(f"JSON script (len={len(s.string or '')}): {(s.string or '')[:200]}")
```

If `__NEXT_DATA__` contains job data, drill into it:
```python
# Navigate the data tree to find jobs
def find_jobs(obj, depth=0, path=""):
    if depth > 6:
        return
    if isinstance(obj, list) and len(obj) > 0 and isinstance(obj[0], dict):
        keys = list(obj[0].keys())
        if any(k in keys for k in ["jobId", "title", "jobTitle", "salary", "employerName"]):
            print(f"JOBS FOUND at {path}: {len(obj)} items, keys={keys[:10]}")
            print(f"First: {obj[0]}")
            return
    if isinstance(obj, dict):
        for k, v in obj.items():
            find_jobs(v, depth+1, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:3]):
            find_jobs(v, depth+1, f"{path}[{i}]")

find_jobs(data)
```

**Also test pagination** — does adding `?pageno=2` give a different `__NEXT_DATA__`?:
```python
r2 = requests.get(
    "https://www.reed.co.uk/jobs/product-manager-jobs",
    params={"remote": "true", "pageno": "2"},
    headers=HEADERS, timeout=15, verify=False
)
soup2 = BeautifulSoup(r2.text, "lxml")
nd2 = soup2.find("script", id="__NEXT_DATA__")
if nd2:
    data2 = json.loads(nd2.string)
    props2 = data2.get("props", {}).get("pageProps", {})
    print(f"Page 2 pageProps keys: {list(props2.keys())}")
```

**If building:** modify `reed.py` in place:
- Remove the `api_key` check and `HTTPBasicAuth`
- Replace `fetch()` with `__NEXT_DATA__` extraction
- Update `normalize()` to match the new field names from `__NEXT_DATA__`
- Keep `SOURCE_TIER = "best_effort"` (scraper, can break on redeploy)

---

## What NOT to build

- Do not touch `adzuna.py`, `findwork.py`, `usajobs.py`
- Do not change `base.py`, `browser.py`, `run_jobs.py`, `consolidate_jobs.py`
- Do not build Playwright-based scrapers for any source in this session — if a source needs
  a browser, document it and skip
- Do not add new config keys (the whole point is credential-free)

---

## Test for each built plugin

```bash
python scripts/run_jobs.py --source <name> --refresh
```

Minimum bar per source:
- ≥ 5 records returned
- `title` and `url` non-empty on all records
- No unhandled exceptions

**Wrong output → stop and report. Do not auto-fix.**

---

## Standing rules (apply at end of session)

1. **Update `src/discovery/CLAUDE.md`** — add an "E15 results" section after the E14 table.
   Use format: `| plugin.py | **OK (N records)** | method; selectors/fields used; N records |`
   For each skipped source: `| plugin.py | **SKIPPED** | reason (e.g. CAPTCHA, JS-rendered) |`
2. **Update `CLAUDE.md` (root)** — adjust "56 passive source plugins" count only if a file
   was added or deleted (none expected — we're modifying existing files in place)
3. **Update `config/config.example.yaml`** — remove the credential keys for every plugin
   successfully converted to credential-free:
   - `france_travail.client_id` + `france_travail.client_secret` (if france_travail converted)
   - `reed.api_key` (if reed converted)
   - `apify.api_key` block (if BOTH infojobs_api and job_room_swiss converted; keep if either
     still uses Apify)
4. **Update `docs/api-registrations.md`** — remove or mark "no longer needed" the registration
   entries for any source that no longer requires credentials
5. **Run `docs/update-checklist.md`** manually — check every applicable section before done
6. **Run `python scripts/check_docs.py --strict`** — must be clean before reporting done
7. **Update memory** — `~/.claude/projects/.../memory/project_plugin_progress.md` with new
   plugin statuses (E2 sources that moved from UNVERIFIED to OK or SKIPPED)

---

## How to run scout (reference)

```bash
python scripts/run_jobs.py --source themuse --refresh
python scripts/run_jobs.py --source france_travail --refresh
python scripts/run_jobs.py --source infojobs_api --refresh
python scripts/run_jobs.py --source job_room_swiss --refresh
python scripts/run_jobs.py --source reed --refresh
```

Output: `data/raw_jobs/jobs_YYYY-MM-DD.json`
