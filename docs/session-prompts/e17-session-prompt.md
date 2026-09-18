# E17 Session Prompt — Lightweight API/Data Upgrades (3 sources + 1 deletion)

Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

Research (2026-09-18) identified 3 sources where the current implementation can be made lighter
and more reliable, plus 1 confirmed-dead source to delete:

1. **`jobup_ch.py`** — HTML scraper → replace with undocumented JSON API (no browser, lighter)
2. **`working_nomads.py`** — PAYWALL stub → test public API at `/api/exposed_jobs/` (may bypass
   the PM-category paywall that blocks the web UI)
3. **`remote_es_list.py`** — HTML scraper → read raw YAML/JSON directly from the source GitHub
   repo (`github.com/remote-es/remotes`, 2.7k ★), which is what the website renders
4. **`la_french_tech.py`** (passive) — delete (confirmed dead: site has no jobs section)

**Not in scope:**
- `src/discovery/sources/active/la_french_tech.py` — that is a different file; do NOT touch it
- Any other source
- DB, outreach, or any other module

**Decision gate per source:** probe first. If the new data path returns usable data → implement.
If blocked or empty → document and keep the current implementation unchanged. **If a probe
fails, search online before concluding** — see Rules.

---

## Exact behaviour

### Source 1 — jobup_ch (HTML scraper → JSON API)

Apify scrapers for JobUp.ch describe it as "lightweight JSON API, no browser needed, cheap and
fast." Find the actual API endpoint.

**Probe — discover the endpoint:**
```python
import requests, json
from bs4 import BeautifulSoup

H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}

# Candidate API endpoints
for url, params in [
    ("https://api.jobup.ch/jobs", {"query": "product manager", "remote": "true", "page": 1}),
    ("https://www.jobup.ch/api/v1/jobs", {"q": "product manager"}),
    ("https://www.jobup.ch/api/v2/jobs", {"q": "product manager"}),
]:
    try:
        r = requests.get(url, params=params, headers=H, timeout=10)
        ct = r.headers.get("Content-Type", "")
        print(f"{url}: {r.status_code} {ct[:40]}")
        if r.status_code == 200 and "json" in ct:
            data = r.json()
            print(f"  keys: {list(data.keys())[:8] if isinstance(data, dict) else 'list[' + str(len(data)) + ']'}")
    except Exception as e:
        print(f"  ERROR: {e}")

# Also check main search page for embedded JSON (__NEXT_DATA__ or window.__INITIAL_STATE__)
r = requests.get(
    "https://www.jobup.ch/en/jobs/",
    params={"term": "product manager", "onlyremote": "true"},
    headers=H, timeout=15
)
print(f"\nMain page: {r.status_code}  len={len(r.text)}")
soup = BeautifulSoup(r.text, "lxml")
nd = soup.find("script", id="__NEXT_DATA__")
if nd:
    data = json.loads(nd.string)
    print(f"__NEXT_DATA__ top keys: {list(data.keys())}")
    props = data.get("props", {}).get("pageProps", {})
    print(f"pageProps keys: {list(props.keys())[:10]}")
```

**If no endpoint found from the above:** search online before giving up.
Queries to try: `jobup.ch API endpoint`, `jobup.ch json api`, `apify jobup.ch scraper source`,
`site:github.com jobup.ch scraper`. Apify actor source code often reveals the exact URL.

**If building:** modify `jobup_ch.py` in place — replace HTML scraping in `fetch()` with direct
API call. Update `normalize()` to match the new JSON payload. Keep `SOURCE_NAME = "jobup_ch"`.

---

### Source 2 — working_nomads (PAYWALL stub → public API test)

The PM category is paywalled in the web UI. A public API endpoint exists at
`/api/exposed_jobs/`. Test whether it exposes PM-relevant jobs.

**Probe:**
```python
import requests

H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

# Base endpoint — returns all jobs
r = requests.get("https://www.workingnomads.com/api/exposed_jobs/", headers=H, timeout=15)
print(f"Base: {r.status_code}  type={r.headers.get('Content-Type','')[:40]}")
if r.status_code == 200:
    data = r.json()
    print(f"Total jobs: {len(data)}")
    if data:
        print(f"Keys: {list(data[0].keys())}")
        print(f"First item: {data[0]}")

# With category filter
for cat in ["product-management", "product_management", "pm", "management"]:
    r2 = requests.get(
        "https://www.workingnomads.com/api/exposed_jobs/",
        params={"category": cat},
        headers=H, timeout=15
    )
    print(f"  ?category={cat}: {r2.status_code}  len={len(r2.text)}")
    if r2.status_code == 200:
        d = r2.json()
        print(f"    count={len(d)}")
        if d:
            print(f"    sample title: {d[0].get('title','')}")

# Also try RSS
r3 = requests.get("https://www.workingnomads.com/jobboard.rss", headers=H, timeout=10)
print(f"\nRSS: {r3.status_code}  type={r3.headers.get('Content-Type','')[:40]}")
print(r3.text[:500])
```

**If probe fails:** search online — `workingnomads.com API 2026`, `working nomads exposed_jobs endpoint`,
`working nomads scraper github python`.

**Decision:**
- API returns PM jobs with no paywall → rewrite plugin using the API; update `SOURCE_TIER` from
  `"experimental"` to `"best_effort"`, set `NEEDS_BROWSER = False`
- API exists but PM category is still gated → document; keep PAYWALL stub unchanged
- API blocked / unreachable → keep PAYWALL stub unchanged

---

### Source 3 — remote_es_list (HTML scraper → GitHub raw data)

`remote.es` is a GitHub Pages site backed by the community repo `github.com/remote-es/remotes`.
Companies are stored as individual YAML files. Reading from GitHub is more stable than scraping HTML.

**Probe — inspect the repo structure:**
```python
import requests, yaml

H = {"User-Agent": "scout-job-tool/1.0", "Accept": "application/vnd.github+json"}

# List repo contents via GitHub API
r = requests.get(
    "https://api.github.com/repos/remote-es/remotes/git/trees/main?recursive=1",
    headers=H, timeout=15
)
print(f"GitHub API: {r.status_code}")
if r.status_code == 200:
    tree = r.json().get("tree", [])
    yaml_files = [f for f in tree if f["path"].endswith((".yml", ".yaml"))
                  and not f["path"].startswith(".")]
    print(f"YAML files: {len(yaml_files)}")
    print(f"Sample paths: {[f['path'] for f in yaml_files[:5]]}")

    # Fetch and inspect one file
    if yaml_files:
        sample_url = f"https://raw.githubusercontent.com/remote-es/remotes/main/{yaml_files[0]['path']}"
        r2 = requests.get(sample_url, timeout=10)
        print(f"\nSample ({yaml_files[0]['path']}): {r2.status_code}")
        print(r2.text[:600])
        try:
            parsed = yaml.safe_load(r2.text)
            print(f"Parsed keys: {list(parsed.keys()) if isinstance(parsed, dict) else type(parsed)}")
        except Exception as e:
            print(f"YAML parse error: {e}")
```

If the GitHub API probe fails: check if there's a JSON index file (e.g. `companies.json`,
`index.json`) at the repo root. Also search online: `remote-es/remotes yaml structure`,
`remote.es api`, `remote-es/remotes data format`.

**Expected data shape (from public README):** each YAML file is one company with fields like
`name`, `url`, `description`, `sede` (HQ location), `tecnologias`, `remote` flag. These are
companies, not individual job postings — so `remote_es_list.py` should treat each YAML entry
as a company-level "always remote" signal and generate one normalized job record per company
(as the current plugin does per scraped HTML card).

**If building:** rewrite `remote_es_list.py` — replace HTML fetch with GitHub API + raw YAML.
Keep `SOURCE_NAME = "remote_es_list"`. No browser, no `requests` HTML parsing.

---

### Source 4 — la_french_tech.py deletion (passive only)

Confirmed dead as of 2026-09-18: the site `lafrenchtech.com` has no jobs section. The passive
plugin `src/discovery/sources/passive/la_french_tech.py` scrapes a source that no longer exists.

**IMPORTANT:** `src/discovery/sources/active/la_french_tech.py` is a different file — a
different source used for company discovery. Do NOT delete it.

**Action:**
1. Delete `src/discovery/sources/passive/la_french_tech.py`
2. Add to `docs/dead-sources.md` RETIRED table:
   `la_french_tech | passive | la_french_tech.py | Algolia/WelcomeKit approach dead as of 2026-09-18; site has no jobs section | deleted 2026-09-18`
3. Update root `CLAUDE.md` — decrement passive plugin count by 1

---

## Rules

1. **Probe before changing anything** — never modify a plugin without a passing probe
2. **If a probe fails** — search online before concluding. Specifically: look for the current
   endpoint URL, recent API changes, Apify actor descriptions that reveal internal endpoints,
   GitHub issues on related scrapers. Include the search queries you tried and what you found
   in the run output when reporting results.
3. **Keep current working code** — if a probe fails and no alternative is found, the existing
   plugin stays unchanged
4. **la_french_tech passive vs active** — triple-check the path before deleting. Only
   `src/discovery/sources/passive/la_french_tech.py` is deleted. The active-track file at
   `src/discovery/sources/active/la_french_tech.py` must not be touched.
5. **GitHub API rate limits** — the unauthenticated GitHub API allows 60 requests/hour. The
   `remote_es_list` fetch will need one request for the tree + N requests for individual files.
   If the repo has hundreds of files, consider fetching only the tree and filtering client-side
   by keyword before fetching individual files, to stay within rate limits.

---

## What NOT to build

- Do not touch `src/discovery/sources/active/la_french_tech.py`
- Do not add GitHub authentication — use public API only
- Do not change any source not listed above
- Do not add new sources

---

## Test

```bash
python scripts/run_jobs.py --source jobup_ch --refresh                        # if rebuilt
python scripts/run_jobs.py --source working_nomads --refresh --include-experimental  # if rebuilt
python scripts/run_jobs.py --source remote_es_list --refresh --include-experimental  # if rebuilt
```

Minimum bar per rebuilt source:
- ≥ 5 records returned
- `title` and `url` non-empty
- No unhandled exceptions

---

## Output tracker

| Source | Probe result | Action taken | Test result |
|---|---|---|---|
| jobup_ch | | | |
| working_nomads | | | |
| remote_es_list | | | |
| la_french_tech (passive) | N/A | delete | N/A |

---

## Standing rules

1. **Update `src/discovery/CLAUDE.md`** — add an "E17 results" section after the E16 results.
   One row per source.
2. **Update `docs/dead-sources.md`** — add `la_french_tech.py` (passive) to the RETIRED table
3. **Update root `CLAUDE.md`** — adjust passive plugin count if la_french_tech is deleted
4. **Run `python scripts/check_docs.py --strict`** — must be clean before reporting done
5. **Update memory** — `~/.claude/projects/.../memory/project_plugin_progress.md`
6. **Commit:** `E17: lightweight API upgrades — jobup_ch, working_nomads, remote_es_list, delete la_french_tech passive`

---

## Reference — how to run scout

```bash
python scripts/run_jobs.py --source <name> --refresh
python scripts/run_jobs.py --source <name> --refresh --include-experimental
```

Scratchpad for probe scripts: see `Scratchpad directory` in the system prompt.
