# E9 Session Prompt — P6 Remaining Sources Investigation
Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

7 remaining P6 sources still have uninvestigated `NEEDS_BROWSER` skeletons. Before
committing to browser automation, check each for a public API or server-rendered HTML.
Same process as E8: API-first, probe HTML, decide, build or confirm NEEDS_BROWSER.

This session is **API-first** — never write a scraper when an API is available.

---

## Baseline — what already exists

| Plugin file | Current URL | Notes |
|---|---|---|
| indeed_es.py | https://es.indeed.com/jobs?q=product+manager | Anti-bot suspected, ToS risk |
| indeed_fr.py | https://fr.indeed.com/jobs?q=product+manager | Anti-bot suspected, ToS risk |
| glassdoor.py | https://www.glassdoor.com/Job/jobs.htm | Strong anti-bot, GraphQL API auth-walled |
| lennys_jobs.py | https://www.lennysjobs.com/ | Niche PM community board — may be simple HTML |
| jobup_ch.py | https://www.jobup.ch/en/jobs/ | Swiss board, sister to jobs.ch (JobCloud group) |
| talent_com_fr.py | https://fr.talent.com/jobs | Large French aggregator — may have API |
| remote_es_list.py | https://remote.es/ | Spanish remote board/list — may parse job links directly |

---

## Process — for each source

### Step 1 — API investigation

**indeed_es / indeed_fr**
- Check: https://ads.indeed.com/jobroll/xmlfeed (legacy publisher feed, requires affid)
- Check: https://opensource.indeedeng.io (dev docs, likely no public job search API)
- Also check `__NEXT_DATA__` on the search page — Indeed uses Next.js
- **Note:** Indeed aggressively blocks bots and has strict ToS. If no usable API →
  confirm NEEDS_BROWSER and add note "ToS risk — do not scrape". Both plugins treated together.

**glassdoor**
- Check: https://www.glassdoor.com/developer/index.htm (old partner API — likely dead)
- Their internal search uses a GraphQL API but requires CSRF tokens from an authenticated session
- **Note:** Glassdoor is now owned by Recruit Holdings (same as Indeed). Strong Cloudflare protection.
  If no public API → confirm NEEDS_BROWSER, add note "auth-walled GraphQL + Cloudflare".

**lennys_jobs**
- Lenny Rachitsky's job board for product people — https://www.lennysjobs.com/
- Check for: RSS feed at /feed or /rss, JSON API at /api/jobs, or `__NEXT_DATA__`
- This is a small community board — high chance of simple server-rendered HTML or RSS
- Also check the page source for job links (e.g. /jobs/{slug})

**jobup_ch**
- Swiss job board run by JobCloud — same parent company as jobs.ch
- jobs.ch was server-rendered with `data-cy="job-link"` and UUID hrefs → **check if jobup_ch uses the same structure**
- Check: https://www.jobup.ch/en/jobs/?term=product+manager&page=1
- Look for `data-cy="job-link"` or equivalent selector
- If same HTML structure as jobs.ch → reuse the same parsing logic

**talent_com_fr**
- Large global aggregator (talent.com) with French locale
- Check: https://fr.talent.com/api/ or https://api.talent.com/
- Also check `__NEXT_DATA__` on the search page — common for large aggregators
- If server-rendered with job links → scraper

**remote_es_list**
- Check https://remote.es/ — this may be:
  a) A direct job board with server-rendered listings (build scraper)
  b) A curated list/directory of other Spanish remote job boards (extract board links,
     treat each as a mini-source — complex, likely not worth building)
- Parse what's actually on the page before deciding
- If it's a directory of boards → confirm NEEDS_BROWSER, document the board list for future reference

---

### Step 2 — Probe the HTML

For each source, run this probe:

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
    print("__NEXT_DATA__ keys:", list(data.get("props", {}).get("pageProps", {}).keys()))

job_links = [a['href'] for a in soup.find_all("a", href=True)
             if any(x in a['href'] for x in ['/job', '/position', '/vacancy', '/offer', '/offre', '/empleo'])]
print(f"Job-like links: {len(job_links)}")
print(job_links[:5])
```

---

### Step 3 — Decision

| Signal | Decision |
|---|---|
| Public API (documented or XHR-intercepted) | Build API plugin |
| `__NEXT_DATA__` contains job listings (not just config) | Extract from `__NEXT_DATA__` — no browser |
| Server-rendered HTML with job links (≥ 3) | Build BeautifulSoup scraper |
| SPA / ROOT_QUERY only / anti-bot / auth required | Confirm `NEEDS_BROWSER = True`, document reason |
| ToS risk confirmed (Indeed, Glassdoor) | Confirm `NEEDS_BROWSER = True`, add "ToS risk — do not scrape" |

---

## Plugin pattern reference

Same as E8. See `src/discovery/sources/passive/jobs_ch.py` as a reference scraper
(server-rendered HTML, `data-cy` selector, card text parsing).

**normalize() must always include all 4 contact fields:**
```python
"apply_url": None,
"contact_email": None,
"contact_name": None,
"contact_phone": None,
"raw_data": raw,
```

---

## Per-source priority

| Source | Risk | Expected outcome | Why |
|---|---|---|---|
| lennys_jobs | Low | Likely scraper or RSS | Small community board, no anti-bot |
| jobup_ch | Low | Likely scraper (same as jobs.ch) | Same parent company, likely identical HTML structure |
| remote_es_list | Medium | Scraper or NEEDS_BROWSER | Depends on what's on the page |
| talent_com_fr | Medium | NEEDS_BROWSER or scraper | Large aggregator, may have anti-bot |
| indeed_es / indeed_fr | High | NEEDS_BROWSER (ToS) | Anti-bot + ToS risk |
| glassdoor | High | NEEDS_BROWSER (auth + anti-bot) | GraphQL auth-walled, Cloudflare |

Work in this order: lennys_jobs → jobup_ch → remote_es_list → talent_com_fr → indeed (both) → glassdoor.

---

## Output tracker

| Source | API found? | Result | Notes |
|---|---|---|---|
| lennys_jobs | ? | ? | |
| jobup_ch | ? | ? | |
| remote_es_list | ? | ? | |
| talent_com_fr | ? | ? | |
| indeed_es | ? | ? | |
| indeed_fr | ? | ? | |
| glassdoor | ? | ? | |

---

## Standing rules

1. **API-first** — always check for an API before writing a scraper
2. **Never scrape Indeed or Glassdoor without an API** — ToS risk, strong anti-bot
3. **Probe before writing** — confirm server-rendered HTML before any scraper
4. **Test before moving on** — `scout search --source <name> --test --refresh` after every build
5. **Wrong output → stop and discuss** — do not auto-fix
6. After all sources: update `src/discovery/CLAUDE.md` P6 section with results
7. Update `~/.claude/projects/.../memory/project_plugin_progress.md` with E9 results
8. Update `docs/session-prompts/README.md` index with E9 entry
9. Commit and push to main when done

---

## How to run scout

```python
python -c "import sys; sys.path.insert(0,'src'); from cli import main; main(['search','--source','<name>','--test','--refresh'])"
```
