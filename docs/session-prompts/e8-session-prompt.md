# E8 Session Prompt — P6 API Investigation (jobs_ch, tietalent, wellfound)
Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

3 sources from P6 (high-risk / anti-bot) were given `NEEDS_BROWSER` skeletons without
investigating whether they expose a public API. Before resorting to browser automation,
check if each has a usable API endpoint. If yes, build a real plugin. If no API exists
and the HTML is server-rendered, build a scraper. If it's a true SPA, confirm
`NEEDS_BROWSER = True`.

This session is **API-first** — never write a scraper when an API is available.

---

## Baseline — what already exists

| Plugin file | Current URL | Current status |
|---|---|---|
| jobs_ch.py | https://www.jobs.ch/en/vacancies/?term=product+manager | NEEDS_BROWSER skeleton |
| tietalent.py | https://tietalent.com/jobs | NEEDS_BROWSER skeleton |
| wellfound.py | https://wellfound.com/jobs | NEEDS_BROWSER skeleton |

---

## Process — for each source

### Step 1 — API investigation

Check for a public or undocumented API before touching the HTML.

**jobs.ch**
- Check their official API: https://www.jobs.ch/en/api/ or developer docs if any
- Intercept the XHR: open DevTools → Network → filter XHR/Fetch on the jobs page
- Common pattern: `api.jobs.ch/...` or `/api/v1/jobs?...`
- Also check: https://www.jobs.ch/robots.txt for any API hints

**tietalent**
- Check: https://tietalent.com/api or any developer/partner page
- Their platform is a Swiss tech board — may have a partnership API
- Check XHR requests on https://tietalent.com/jobs in DevTools

**wellfound (formerly AngelList Talent)**
- Wellfound closed their public API in 2023 — verify this is still the case
- Check: https://wellfound.com/api (likely redirects or 404)
- Check: https://angel.co/api (legacy)
- Note: Wellfound has strong anti-bot. If no API → confirm NEEDS_BROWSER, do NOT scrape.

### Step 2 — Probe the HTML anyway

Even if no API is found, probe the page to understand what's server-rendered vs. JS-loaded:

```python
import requests, urllib3
from bs4 import BeautifulSoup
urllib3.disable_warnings()

resp = requests.get(URL, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}, timeout=15, verify=False)
print(resp.status_code, len(resp.content))
soup = BeautifulSoup(resp.content, "lxml")

next_data = soup.find("script", id="__NEXT_DATA__")
if next_data:
    import json
    data = json.loads(next_data.string)
    print("__NEXT_DATA__ keys:", list(data.keys()))
    # If 'props' -> 'pageProps' -> job listings: extractable without browser

job_links = [a['href'] for a in soup.find_all("a", href=True) if any(x in a['href'] for x in ['/job', '/position', '/vacancy', '/offer'])]
print(f"Job-like links: {len(job_links)}")
print(job_links[:5])
```

### Step 3 — Decision

| Signal | Decision |
|---|---|
| Public API exists (documented or XHR-intercepted) | Build API plugin — standard fetch() with requests |
| `__NEXT_DATA__` contains job listings (not just config) | Extract from `__NEXT_DATA__` — no browser needed |
| Server-rendered HTML with job links (≥ 3) | Build BeautifulSoup scraper |
| SPA / ROOT_QUERY only / anti-bot protection | Confirm `NEEDS_BROWSER = True`, document reason |
| API confirmed dead / rate-limited / auth-walled | Confirm `NEEDS_BROWSER = True`, document reason |

---

## Plugin pattern (reference)

**API plugin fetch() skeleton:**
```python
def fetch(self, profile: dict) -> list[dict]:
    cached = self._load_cache()
    if cached is not None:
        return cached

    records = []
    page = 1
    while page <= self.max_pages:
        resp = requests.get(
            API_URL,
            params={...},
            headers={...},
            timeout=self.timeout_api,
            verify=False,
        )
        resp.raise_for_status()
        data = resp.json()
        jobs = data.get("jobs") or data.get("results") or data.get("data") or []
        if not jobs:
            break
        for job in jobs:
            records.append(job)
        if not data.get("next"):
            break
        page += 1

    self._save_cache(records)
    return records
```

**normalize() must include all 4 contact fields:**
```python
"apply_url": raw.get("apply_url"),     # or None
"contact_email": None,
"contact_name": None,
"contact_phone": None,
"raw_data": raw,
```

---

## Per-source notes

### jobs.ch
- Swiss job board — significant for the Swiss market in the profile
- May have an official API for partners; worth checking thoroughly
- If scraping: pagination likely `?page=N` or `?offset=N`
- `posting_language`: Swiss board posts in en/de/fr — detect from title

### tietalent
- Swiss tech-focused board — niche, high quality
- Smaller site, less anti-bot risk than wellfound
- May have a simple JSON API endpoint

### wellfound
- **High ToS risk** — do not scrape without an API
- If no API: confirm NEEDS_BROWSER, add note "anti-bot + ToS risk — do not scrape"
- They have a talent search product; API access may require account/auth

---

## Output tracker

| Source | API found? | Result | Notes |
|---|---|---|---|
| jobs_ch | ? | ? | |
| tietalent | ? | ? | |
| wellfound | ? | ? | |

---

## Standing rules

1. **API-first** — always check for an API before writing a scraper
2. **Never scrape wellfound without an API** — ToS risk, strong anti-bot
3. **Probe before writing** — confirm server-rendered HTML before any scraper
4. **Test before moving on** — `scout search --source <name> --test --refresh` after every build
5. **Wrong output → stop and discuss** — do not auto-fix
6. After all 3 sources: update `src/discovery/CLAUDE.md` P6 section with results
7. Update `~/.claude/projects/.../memory/project_plugin_progress.md` with E8 results
8. Commit and push to main when done
