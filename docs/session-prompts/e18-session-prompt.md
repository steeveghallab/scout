# E18 Session Prompt — Playwright Reduction: fourday_week + dynamite_jobs

Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

Two experimental sources (`fourday_week.py`, `dynamite_jobs.py`) have `NEEDS_BROWSER = True`
and use Playwright at runtime. Research (2026-09-18) suggests both sites may serve content via
plain HTTP — Apify's description of fourday_week says it "reads public feeds directly without
API key or login," implying no browser is needed.

This session probes each with plain `requests` + BeautifulSoup. If data is accessible without
Playwright → rewrite and set `NEEDS_BROWSER = False`. If blocked → keep Playwright.

**Not in scope:**
- Any source not listed above
- DB, outreach, or any other module

**Decision gate per source:** probe with plain HTTP first. No rewrite without a passing probe.
**If a probe fails, search online before concluding — see Rules.**

---

## Exact behaviour

### Source 1 — fourday_week.py

Current: Playwright, `div[data-testid='job-card']`, company from href slug, all `remote=True`,
~52 jobs/run. URL: `https://4dayweek.io/remote-jobs`

**Probe — test plain HTTP:**
```python
import requests, json
from bs4 import BeautifulSoup

H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36", "Accept-Language": "en-US,en;q=0.9"}

# Try 1 — server-rendered page
r = requests.get("https://4dayweek.io/remote-jobs", headers=H, timeout=15)
print(f"Page: {r.status_code}  len={len(r.text)}")
soup = BeautifulSoup(r.text, "lxml")

# Check for the same selector the Playwright plugin uses
cards = soup.select("[data-testid='job-card']")
print(f"Cards (data-testid='job-card'): {len(cards)}")
if cards:
    print(f"First: {cards[0].get_text(strip=True)[:200]}")

# Try 2 — embedded JSON
nd = soup.find("script", id="__NEXT_DATA__")
if nd:
    data = json.loads(nd.string)
    props = data.get("props", {}).get("pageProps", {})
    print(f"__NEXT_DATA__ pageProps keys: {list(props.keys())[:10]}")
    for k, v in props.items():
        if isinstance(v, list) and len(v) > 0:
            print(f"  list key '{k}': {len(v)} items — first keys: {list(v[0].keys())[:8] if isinstance(v[0], dict) else type(v[0])}")

# Try 3 — public JSON feed / API
for url in [
    "https://4dayweek.io/api/jobs",
    "https://4dayweek.io/jobs.json",
    "https://4dayweek.io/feed.json",
    "https://4dayweek.io/sitemap.xml",
]:
    try:
        r2 = requests.get(url, headers=H, timeout=8)
        ct = r2.headers.get("Content-Type", "")
        print(f"{url}: {r2.status_code}  type={ct[:40]}")
        if r2.status_code == 200:
            print(f"  first 300: {r2.text[:300]}")
    except Exception as e:
        print(f"  {url}: ERROR {e}")
```

**If none of the above return job data:** search online before giving up. Queries:
`4dayweek.io api`, `4dayweek.io jobs feed`, `4dayweek.io scraper github python`,
`site:4dayweek.io api`. Also check: does the site use a known job board platform
(Greenhouse, Lever, Ashby) under the hood?

**Verdict criteria:**
- `div[data-testid='job-card']` found server-side with real job data → rewrite with BS4, no browser
- Clean JSON in `__NEXT_DATA__` → rewrite using that
- Any public JSON/feed endpoint → rewrite using that
- Blocked / JS-rendered / no data → keep Playwright, document why

---

### Source 2 — dynamite_jobs.py

Current: Playwright, `li.result-item` cards, `h2[href]` for URL, all `remote=True`, ~80 jobs/run.
URL: `https://www.dynamitejobs.com/remote-jobs`

**Probe:**
```python
import requests, json
from bs4 import BeautifulSoup

H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36", "Accept-Language": "en-US,en;q=0.9"}

# Try 1 — server-rendered page (same selector as current Playwright plugin)
r = requests.get("https://www.dynamitejobs.com/remote-jobs", headers=H, timeout=15)
print(f"Page: {r.status_code}  len={len(r.text)}")
soup = BeautifulSoup(r.text, "lxml")

for sel in ["li.result-item", "li[class*='result']", "article", "h2[href]", "[data-job-id]"]:
    els = soup.select(sel)
    if els:
        print(f"  {sel!r}: {len(els)} — first: {els[0].get_text(strip=True)[:100]}")

# Try 2 — embedded JSON
nd = soup.find("script", id="__NEXT_DATA__")
if nd:
    data = json.loads(nd.string)
    props = data.get("props", {}).get("pageProps", {})
    print(f"__NEXT_DATA__ pageProps keys: {list(props.keys())[:10]}")

# Try 3 — API endpoints
for url in [
    "https://www.dynamitejobs.com/api/jobs",
    "https://dynamitejobs.com/jobs.json",
    "https://www.dynamitejobs.com/sitemap.xml",
]:
    try:
        r2 = requests.get(url, headers=H, timeout=8)
        ct = r2.headers.get("Content-Type", "")
        print(f"{url}: {r2.status_code}  type={ct[:40]}")
        if r2.status_code == 200:
            print(f"  first 200: {r2.text[:200]}")
    except Exception as e:
        print(f"  {url}: ERROR {e}")
```

**If probe blocked:** search online — `dynamitejobs.com cloudflare`, `dynamite jobs scraper`,
`dynamite jobs api 2026`, `site:github.com dynamitejobs scraper`.

---

## Rules

1. **Probe before changing anything**
2. **If a plain HTTP probe fails** — search online before concluding browser is required.
   Specifically: Apify actor descriptions often state the actual fetch method; GitHub repos that
   scrape a site often expose the working approach. Search `[sitename] scraper site:github.com`
   and `[sitename] api 2026`. Report what you found in results.
3. **If browser is still required** — keep `NEEDS_BROWSER = True`, document exactly why the
   probe failed (Cloudflare challenge, JS-rendered, empty server-side HTML, etc.)
4. **Do not add Playwright as a fallback within a plain-HTTP plugin** — if plain HTTP works,
   Playwright is gone; if it doesn't, the whole plugin stays Playwright
5. **Maintain current result counts** — the rewritten plugin should return comparable numbers
   to the Playwright version (~52 for fourday_week, ~80 for dynamite_jobs). A count dramatically
   lower than baseline suggests the server-side HTML is partial (above-the-fold only) and the
   full list loads via JS — document and keep Playwright.

---

## What NOT to build

- Proxy support
- Any other sources
- A hybrid plugin that uses Playwright as a fallback

---

## Test

```bash
python scripts/run_jobs.py --source fourday_week --refresh --include-experimental
python scripts/run_jobs.py --source dynamite_jobs --refresh --include-experimental
```

Minimum bar per successfully rewritten plugin:
- ≥ 10 records (both currently return 52 and 80 with Playwright — a much lower count means
  the HTML is partial; stop and report instead of accepting the low number)
- `title` and `url` non-empty
- `NEEDS_BROWSER = False` in the file
- No unhandled exceptions

**Wrong output, low count, or exceptions → stop, report, do not auto-fix.**

---

## Output tracker

| Source | Plain HTTP probe | Selector/endpoint found | Count vs baseline | Rewrite | NEEDS_BROWSER |
|---|---|---|---|---|---|
| fourday_week | | | ~52 baseline | | |
| dynamite_jobs | | | ~80 baseline | | |

---

## Standing rules

1. **Update `src/discovery/CLAUDE.md`** — add an "E18 results" section. One row per source:
   `| plugin.py | **OK (N records)** | plain HTTP, NEEDS_BROWSER=False |`
   or `| plugin.py | **KEPT — Playwright required** | reason |`
2. **Run `python scripts/check_docs.py --strict`** — must be clean before reporting done
3. **Update memory** — `~/.claude/projects/.../memory/project_plugin_progress.md`
4. **Commit:** `E18: test Playwright reduction for fourday_week + dynamite_jobs`

---

## Reference — how to run scout

```bash
python scripts/run_jobs.py --source fourday_week --refresh --include-experimental
python scripts/run_jobs.py --source dynamite_jobs --refresh --include-experimental
```

Scratchpad for probe scripts: see `Scratchpad directory` in the system prompt — put probe scripts
there, not in the project folder.
