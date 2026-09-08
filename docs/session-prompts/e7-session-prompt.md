# E7 Session Prompt — P5 Community Sources Investigation
Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

8 community job boards were marked `NEEDS_BROWSER` during E4 without thorough investigation —
they were given skeleton files and moved on. This session probes each one properly, builds a
real scraper for any that turn out to be server-rendered, and confirms or corrects the
`NEEDS_BROWSER` status for each.

---

## Baseline — what already exists

All 8 sources have skeleton files in `src/discovery/sources/passive/` with `NEEDS_BROWSER = True`
and a `raise NotImplementedError` in `fetch()`. The goal is to either replace that with a real
scraper, or confirm the skeleton is correct and document why.

| Plugin file | URL to probe |
|---|---|
| scrum_league.py | https://www.scrum.org/resources/job-board |
| frenchproduit.py | https://www.frenchproduit.com/jobs |
| agile_france.py | https://www.agilefrance.fr/ |
| la_french_tech.py | https://jobs.lafrenchtech.com/ |
| product_led_alliance.py | https://productled.com/jobs |
| women_in_product.py | https://www.womeninproduct.com/jobs |
| reforge_jobs.py | https://www.reforge.com/jobs |
| talroo.py | https://www.talroo.com/ |

---

## Process — for each source

### Step 1 — Probe the URL

```python
import requests
import urllib3
from bs4 import BeautifulSoup

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

resp = requests.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=15, verify=False)
print(resp.status_code, len(resp.content))
soup = BeautifulSoup(resp.content, "lxml")

# Count job-like links
job_links = soup.find_all("a", href=True)
print(f"Total links: {len(job_links)}")

# Check for Next.js / React SPA
next_data = soup.find("script", id="__NEXT_DATA__")
print(f"Next.js: {next_data is not None}")

# Check for job-like text
text = soup.get_text(" ", strip=True)
print(text[:500])
```

### Step 2 — Decide

| Signal | Decision |
|---|---|
| Job links visible in server HTML (≥ 3 job titles/hrefs) | Build a real BeautifulSoup scraper |
| `__NEXT_DATA__` with job listings in JSON | Extract from `__NEXT_DATA__` (no Playwright needed) |
| `__NEXT_DATA__` config-only / ROOT_QUERY only | Confirm `NEEDS_BROWSER = True` |
| SPA shell (< 5KB, no content) | Confirm `NEEDS_BROWSER = True` |
| Not a job board / no jobs listed | Mark SKIPPED — set `SOURCE_TIER = "experimental"` **and** keep `NEEDS_BROWSER = True` (both gates), add docstring note, keep skeleton |
| HTTP error / connection failure | Note in docstring, keep skeleton |

### Step 3 — Build or confirm

**If building a real scraper:**
- Follow the E4 plugin pattern exactly (see any working E4 plugin for reference)
- Set `NEEDS_BROWSER = False`
- Include all 4 contact fields: `apply_url`, `contact_email`, `contact_name`, `contact_phone` (null unless source provides them)
- Test: `scout search --source <name> --test --refresh`
- Must return ≥ 3 results to be considered working

**If confirming NEEDS_BROWSER:**
- Update the docstring with the specific reason (e.g. "Next.js SPA, ROOT_QUERY only in __NEXT_DATA__, probe 2026-09-08")
- No other changes needed

**If SKIPPED:**
- Update the docstring: "Not a job board — [reason]. Probe date: 2026-09-08."
- Keep the file, keep `SOURCE_TIER = "experimental"` and `NEEDS_BROWSER = True` (both gates prevent auto-loading)

---

## Plugin pattern (reference)

Every working scraper must have:

```python
from datetime import date

SOURCE_NAME = "source_name"
SOURCE_TIER = "experimental"       # or best_effort if reliable
MIN_EXPECTED_RESULTS = 3
NEEDS_BROWSER = False

# In normalize() return dict — mandatory fields including contact fields:
{
    "source": SOURCE_NAME,
    "external_id": ...,
    "title": ...,
    "company_name": ...,
    "company_domain": None,
    "url": ...,
    "location": ...,
    "remote": ...,
    "salary_min": None,
    "salary_max": None,
    "salary_currency": None,
    "posting_language": ...,
    "date_posted": None,
    "date_found": date.today().isoformat(),
    "tags": [],
    "apply_url": None,        # populate if source provides a direct apply URL
    "contact_email": None,    # populate if source provides an email
    "contact_name": None,
    "contact_phone": None,
    "raw_data": raw,
}
```

`_load_cache()` / `_save_cache()` / `_matches_profile()` / `_detect_language()` come from
`BaseSource` — never reimplement them.

---

## Output tracker

Fill this in as you go — paste it in your summary at the end:

| Source | Result | Notes |
|---|---|---|
| scrum_league | ? | |
| frenchproduit | ? | |
| agile_france | ? | |
| la_french_tech | ? | |
| product_led_alliance | ? | |
| women_in_product | ? | |
| reforge_jobs | ? | |
| talroo | ? | |

---

## Standing rules

1. **Probe before writing** — never write a scraper without confirming server-rendered HTML first
2. **Test before moving on** — `scout search --source <name> --test --refresh` after every build
3. **Wrong output → stop and discuss** — do not auto-fix unexpected results
4. After all 8 sources: update `src/discovery/CLAUDE.md` P5 section with results
5. Update `~/.claude/projects/.../memory/project_plugin_progress.md` with E7 results
6. Commit and push to main when done
