# E12 Session Prompt — NEEDS_BROWSER Skeletons: Probe, Build, or Kill

Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

37 passive source plugins have `NEEDS_BROWSER = True` but no real `fetch_rendered()` call — they
are stubs that get **skipped every run**. This session resolves all 37:

- **Kill** (mark DEAD/SKIP) the ones already confirmed dead in previous probes
- **Do not touch** the ToS-risk sources
- **Probe** the viable ones with Playwright to check if jobs actually render
- **Build** full plugins for those that do return job data

After this session, the only stubs remaining should be ToS-risk sources (do not touch them).

**Not in scope:**
- E2 API-key sources (adzuna, france_travail, etc.) — separate session
- Active track sources
- Any new source not already in `sources/passive/`

---

## Rules

1. **Rules before probing.** Read the output tracker (Section 5) — sources already marked DEAD
   skip directly to Step 1 (update the plugin). Do not re-probe them.
2. **Do not touch ToS-risk sources.** indeed_es, indeed_fr, glassdoor, wellfound, tietalent —
   leave their files exactly as they are.
3. **Probe before building.** For every VIABLE source not yet probed, render with Playwright and
   confirm jobs are visible before writing plugin logic.
4. **Decision table for probe results:**

   | Signal | Decision |
   |---|---|
   | Job cards visible in rendered HTML | Build plugin |
   | Login wall / CAPTCHA / 0 jobs after render | Mark DEAD in plugin, add to output tracker |
   | Connection error / DNS failure / 404 | Mark DEAD in plugin, add to output tracker |
   | Member-gated (requires signup) | Mark DEAD in plugin, add to output tracker |

5. **BrowserNotAvailableError must be caught** — every browser plugin returns `[]` cleanly if
   Playwright not installed.
6. **Cache still required** — same rules as all plugins (`_load_cache` / `_save_cache`, TTL 24h).
7. **`NEEDS_BROWSER = True` stays on every plugin** — even dead ones, even after building.
8. **Soft fail** — render timeout or CAPTCHA → return `[]` with a warning; never crash.
9. **Test each built plugin before moving to the next** — exact command in the Testing section.
10. **Wrong output → stop and discuss.** Do not auto-fix unexpected results.

---

## Step 1 — Kill confirmed-dead stubs

For each source listed under **"Confirmed dead — update only"** in the output tracker (Section 5),
replace the plugin body with a SKIP stub:

```python
class XxxSource(BaseSource):

    def fetch(self, profile: dict) -> list[dict]:
        print(f"  SKIP [{SOURCE_NAME}]: <reason from probe>")
        return []

    def normalize(self, raw: dict) -> dict:
        return {"source": SOURCE_NAME, "raw_data": raw, ...}  # minimal — never called
```

Preserve the docstring, `SOURCE_NAME`, `SOURCE_TIER`, `NEEDS_BROWSER = True`. No other changes.

---

## Step 2 — Probe viable sources

For each source listed under **"Probe required"** in the output tracker, run a probe script:

```python
# scripts/probe_e12.py  (temporary — do not commit)
import sys; sys.path.insert(0, "src")
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

SOURCES = {
    "apec_fr":        "https://www.apec.fr/candidat/recherche-emploi.html/emploi?motsCles=product+manager&typeContrat=102888",
    "cadremploi":     "https://www.cadremploi.fr/emploi/liste_offres?intitule=product+manager&teletr=true",
    "hellowork":      "https://www.hellowork.com/fr-fr/emplois/recherche.html?k=product+manager&c=8",
    "lesjeudis":      "https://www.lesjeudis.com/emplois?query=product+manager",
    "meteojob":       "https://www.meteojob.com/jobsearch/offres?q=product+manager&l=teletravail",
    "regionsjob":     "https://www.regionsjob.com/toutes-les-offres-emploi/product+manager.html",
    "chooseyourboss": "https://www.chooseyourboss.com/offres/recherche?q=product+manager",
    "jobijoba_fr":    "https://www.jobijoba.com/fr/jobs/?q=product+manager&remote=true",
    "jobrapido_fr":   "https://fr.jobrapido.com/jobsearch?q=product+manager&w=France",
    "lennys_jobs":    "https://jobs.lennysnewsletter.com/jobs",
    "collective_work":"https://www.collective.work/jobs",
    "scrum_league":   "https://scrum.org/resources/jobs",
    "frenchproduit":  "https://www.frenchproduit.com/jobs",
    "women_in_product":"https://www.womenin.co/product-management-jobs",
    "ageelink":        "https://www.ageelink.com/offres-emploi/",
}

CONSENT_SELS = [
    "#didomi-notice-agree-button", "#onetrust-accept-btn-handler",
    ".onetrust-accept-btn-handler", "#CybotCookiebotDialogBodyButtonAccept",
    "button[id*='accept']", "button[class*='accept']",
]

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
        viewport={"width": 1280, "height": 900}
    )
    page = ctx.new_page()

    for name, url in SOURCES.items():
        try:
            page.goto(url, wait_until="networkidle", timeout=25000)
            for sel in CONSENT_SELS:
                try:
                    page.wait_for_selector(sel, timeout=2000)
                    page.locator(sel).click(force=True)
                    page.wait_for_timeout(2000)
                    break
                except: continue
            page.wait_for_timeout(4000)

            soup = BeautifulSoup(page.content(), "lxml")
            job_links = [a.get("href","") for a in soup.find_all("a", href=True)
                         if any(x in a.get("href","").lower() for x in
                                ["/job","/offre","/empleo","/emploi","/offer","/position"])]
            articles = soup.find_all("article")
            body = soup.get_text(" ", strip=True)[:300]
            print(f"\n[{name}]")
            print(f"  URL: {page.url}")
            print(f"  Job links: {len(job_links)}, articles: {len(articles)}")
            print(f"  Sample links: {job_links[:3]}")
            print(f"  Body: {body[:200]!r}")
        except Exception as e:
            print(f"\n[{name}] ERROR: {e}")

    browser.close()
```

Run with: `python scripts/probe_e12.py`

Record results in the output tracker before building anything.

---

## Step 3 — Build working plugins

For each source that passes the probe (job links > 5 after render), write a full plugin using
`fetch_rendered()` from `discovery.browser`. Follow the same pattern as `fourday_week.py` or
`dynamite_jobs.py`.

**Key rules for browser plugins:**
- `fetch_rendered(url, wait_for=<selector>, timeout=20000)`
- Catch `BrowserNotAvailableError` → return `[]`
- `_load_cache()` at start, `_save_cache(records)` before return
- Normalize to the standard schema (same as all other plugins)
- `remote=True` only if the posting explicitly says remote
- `posting_language` detected from title (`_detect_language(title)`) or hardcoded `"fr"` for French-only boards

---

## Output format

Same normalized schema as all plugins — no new fields. Minimum required fields:

```json
{
  "source": "apec_fr",
  "external_id": "...",
  "title": "Product Manager",
  "company_name": "...",
  "company_domain": null,
  "url": "https://...",
  "location": "Paris, France",
  "remote": false,
  "salary_min": null,
  "salary_max": null,
  "salary_currency": null,
  "posting_language": "fr",
  "date_posted": "2026-09-10",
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

---

## Testing

```bash
# After each plugin built:
python scripts/run_jobs.py --source <name> --refresh

# After all done:
python scripts/run_jobs.py --include-experimental --refresh
# → Compare total job count to today's baseline (1,298 jobs)
```

Spot-check output: `title`, `url`, `remote` non-empty and correct on first 5 records per source.

---

## Output tracker

### Do NOT touch (ToS risk)

| Source | Reason |
|---|---|
| indeed_es | ToS prohibits automation; Publisher API returns 403 |
| indeed_fr | Same as indeed_es |
| glassdoor | Developer API dead; internal GraphQL auth-gated; ToS prohibits scraping |
| wellfound | No public API; Cloudflare anti-bot; ToS risk |
| tietalent | Requires account login; pivoted to B2B |

### Confirmed dead — update only (no probing needed)

| Source | Reason (from prior probes) | Action |
|---|---|---|
| agile_france | Domain for sale (Dovendi) | SKIP stub |
| la_french_tech | jobs.lafrenchtech.com DNS dead | SKIP stub |
| product_led_alliance | /jobs returns HTTP 404 | SKIP stub |
| reforge_jobs | /jobs redirects to /not-found | SKIP stub |
| talroo | B2B employer ad platform — not browsable | SKIP stub |
| licorne_society | Connection error (E4 probe) | SKIP stub |
| wefiit | 404 (E4 probe) | SKIP stub |
| urban_linker | Connection error (E4 probe) | SKIP stub |
| aravati | 404 (E4 probe) | SKIP stub |
| millenials_io | 404 (E4 probe) | SKIP stub |
| hibyrd | Connection error (E4 probe) | SKIP stub |
| robert_walters_fr | 404 on listing URL (E4 probe) | SKIP stub |
| pagepersonnel_fr | 200 but 0 job links in server HTML (E4 probe) | SKIP stub |
| getpro | Connection error (E4 probe) | SKIP stub |
| comet | Job page 404 (E4 probe) | SKIP stub |
| lehibou | 404 (E4 probe) | SKIP stub |
| cremedelacreme | 404 (E4 probe) | SKIP stub |

### Probe required (15 sources)

| Source | URL to probe | Probe result | Plugin built? | Jobs in test | Notes |
|---|---|---|---|---|---|
| apec_fr | apec.fr/candidat/recherche-emploi... | ? | ? | ? | |
| cadremploi | cadremploi.fr/emploi/liste_offres... | ? | ? | ? | |
| hellowork | hellowork.com/fr-fr/emplois/recherche... | ? | ? | ? | |
| lesjeudis | lesjeudis.com/emplois?query=... | ? | ? | ? | |
| meteojob | meteojob.com/jobsearch/offres... | ? | ? | ? | |
| regionsjob | regionsjob.com/toutes-les-offres... | ? | ? | ? | |
| chooseyourboss | chooseyourboss.com/offres/recherche... | ? | ? | ? | |
| jobijoba_fr | jobijoba.com/fr/jobs/?q=... | ? | ? | ? | |
| jobrapido_fr | fr.jobrapido.com/jobsearch?q=... | ? | ? | ? | |
| lennys_jobs | jobs.lennysnewsletter.com/jobs | ? | ? | ? | SPA — NEXT_DATA config-only (E9); may need JS trigger |
| collective_work | collective.work/jobs | ? | ? | ? | Next.js SPA 793KB (E4) |
| scrum_league | scrum.org/resources/jobs | ? | ? | ? | AWS WAF bot-challenge (E7) |
| frenchproduit | frenchproduit.com/jobs | ? | ? | ? | SPA, /jobs HTTP 404 server-side (E7) |
| women_in_product | womenin.co/product-management-jobs | ? | ? | ? | React SPA shell, likely member-gated (E7) |
| ageelink | ageelink.com/offres-emploi/ | ? | ? | ? | JS-rendered listings confirmed (E4); not dead |

---

## Standing rules

1. After all sources: update `src/discovery/CLAUDE.md` — mark each source with final status
2. Update `~/.claude/projects/.../memory/project_plugin_progress.md` with E12 results
3. Update `docs/session-prompts/README.md` index with E12 entry
4. Commit and push to main when done

---

## How to run scout (reference)

```bash
python scripts/run_jobs.py --source <name> --refresh
python scripts/run_jobs.py --include-experimental --refresh
```

Baseline before this session: **39 sources, 1,298 jobs.**
