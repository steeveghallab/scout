# Session Prompts

One file per coding session. Each file is a self-contained prompt that was pasted as the
opening message to start a Claude Code session. Kept as a reference for what was built and
how the request was structured.

---

## Naming convention

```
E<number>-session-prompt.md
```

`E` = episode / session number. Same numbering used in git commit messages and plugin tags.

---

## What a good session prompt contains

Sections must appear in this order:

| # | Section | Purpose |
|---|---|---|
| 1 | **Goal** | One paragraph — what is being built and why; include explicit "Not in scope" if the boundary is non-obvious |
| 2 | **Setup steps** | Any install or environment prep needed before coding (only if applicable) |
| 3 | **Exact behaviour** | Numbered steps or sub-sections — what the code must do, in order |
| 4 | **Rules** | Hard constraints — place these **before** implementation details so Claude reads them first |
| 5 | **Reference data** | Per-source tables, URL lists, decision tables — supporting detail for Step 3/4 |
| 6 | **Output format** | Schema or example of what the script/command produces; state explicitly if it inherits an existing schema |
| 7 | **What NOT to build** | Scope guard — prevents Claude from adding unrequested features or abstractions |
| 8 | **Test** | Exact commands to run + what to verify; do not duplicate commands already in Rules |
| 9 | **Output tracker** | Progress table (only for multi-source or multi-step sessions) |
| 10 | **Standing rules** | Docs to update + commit/push instruction |
| 11 | **Reference** | How to run the tool, path reminders, etc. |

Keep it precise and literal. Claude follows the prompt exactly — ambiguity becomes bugs.

**General rules for writing prompts:**

- **Rules before implementation.** Constraints must appear before the plugin skeleton or code
  section they govern — Claude reads top to bottom and may write code before hitting a late rule.
- **No duplicate commands.** If a command appears in Rules it should not reappear verbatim in
  Testing. Pick one place.
- **Clarify how to run probe scripts.** If Claude is expected to run a one-off investigation
  script, say where to put it (`scripts/probe_x.py`), whether to commit it, and whether Claude
  runs it or you do.
- **State inherited schemas explicitly.** If the output format is identical to an existing
  contract, say so ("same schema as `normalize()` — no new fields"). Do not leave Claude to infer.
- **Every skipped source needs a destination.** If a probe reveals a source is ungated, the
  decision table must say where to record that result (output tracker, a comment, etc.).
- **"Not in scope" belongs in Goal.** Do not scatter exclusions through multiple sections.

---

## Where detailed information lives

| What you need | Where to look |
|---|---|
| Full per-source status (tier, selector, notes) | `src/discovery/CLAUDE.md` |
| Plugin build state, job counts, next priorities | `~/.claude/projects/.../memory/project_plugin_progress.md` |
| Session arc + outcomes (this file) | below |

---

## Index

| File | What was built | Key outcomes |
|---|---|---|
| [e4-session-prompt.md](e4-session-prompt.md) | HTML scraper plugins — BeautifulSoup passive sources | 10 scrapers built and verified: jobspresso (20), nodesk (49), tecnoempleo (57), dailyremote (150), remotefr (22), jobfluent (25), jobgether (107), kairosds (10), paradigma_digital (14), jobteaser (22/page). 42 NEEDS_BROWSER stubs created for P2–P6. P3–P5 server-side probed (all confirmed JS-required). |
| [e5-session-prompt.md](e5-session-prompt.md) | Contact & apply fields surfaced from every passive plugin | `apply_url`, `contact_email`, `contact_name`, `contact_phone` added to all normalize() outputs. lever → `applyUrl`; recruitee → `careers_apply_url` + `mailbox_email`. All other sources return null. |
| [e6-session-prompt.md](e6-session-prompt.md) | `scripts/consolidate_jobs.py` — merge daily JSON files | Script built; cross-source dedup by dedup_hash; merges all `data/jobs_YYYY-MM-DD.json` → `data/jobs_master.json`. Verified: 2 days merged → 1,467 unique jobs. |
| [e7-session-prompt.md](e7-session-prompt.md) | P5 community sources — probe 8 skeletons | 3 NEEDS_BROWSER confirmed: scrum_league (AWS WAF), frenchproduit (SPA), women_in_product (React SPA, likely gated). 5 SKIPPED as dead/not a board: agile_france (domain for sale), la_french_tech (DNS dead), product_led_alliance (404), reforge_jobs (404), talroo (B2B only). |
| [e8-session-prompt.md](e8-session-prompt.md) | P6 high-risk — jobs_ch, tietalent, wellfound | jobs_ch: OK — server-rendered scraper built (`data-cy="job-link"`). tietalent: NEEDS_BROWSER + login-gated, ToS risk. wellfound: NEEDS_BROWSER + Cloudflare, ToS risk. **Superseded:** wellfound was built in E14 and runs in every full run; tietalent needs a login — revival is in E20. |
| [e9-session-prompt.md](e9-session-prompt.md) | P6 remaining — 6 sources resolved | 3 built: jobup_ch OK (107), remote_es_list OK (JSON API, ~12/page), talent_com_fr OK (20 cards). 3 NEEDS_BROWSER confirmed + ToS risk: indeed_es, indeed_fr, glassdoor. **Superseded:** all three were built later (E14, E16) and run in every full run. lennys_jobs NEEDS_BROWSER (SPA, no jobs in `__NEXT_DATA__`). |
| [e10-session-prompt.md](e10-session-prompt.md) | `scripts/run_jobs.py` — DB-free full run script | Auto-discovers all passive plugins; skips NEEDS_BROWSER and experimental unless flagged. Writes `data/jobs_YYYY-MM-DD.json`. Verified live: 29 sources, 1,255 jobs. Compatible with consolidate_jobs.py. |
| [e11-session-prompt.md](e11-session-prompt.md) | Playwright infra + P2 NEEDS_BROWSER plugins | `src/discovery/browser.py` built (fetch_rendered + BrowserNotAvailableError). 3 working: fourday_week (52), dynamite_jobs (80), manfred (9). 2 fetched but filtered: germantechjobs_de (26 raw), swissdevjobs_ch (28 raw). 5 DEAD/PAYWALL: wttj, working_nomads, shakers, joinup_ch, jobtic_ch — all converted to SKIP stubs. Baseline after: ~29 sources, ~1,400+ jobs/run. |
| [e12-session-prompt.md](e12-session-prompt.md) | Resolve all 37 NEEDS_BROWSER stubs — kill confirmed-dead, probe 15 viable, build working plugins | **Built**: apec_fr (Playwright, 4 remote jobs; uses APEC-specific keywords not profile keywords), collective_work (Playwright, 2 remote jobs; "Télétravail" in card text → remote=True). **SKIP**: ageelink (fetch works but all French in-person/hybrid; no remote filter on listing page). **Killed (SKIP)**: 34 stubs (hellowork wrong URL, lesjeudis login wall, meteojob cookie wall, regionsjob redirect, chooseyourboss, jobijoba_fr, jobrapido_fr onClick, lennys_jobs DNS, scrum_league CAPTCHA, frenchproduit SPA, women_in_product parked, cadremploi Cloudflare, + 22 pre-confirmed dead from prior sessions). run_jobs.py fixed: ✓/✗/─ chars → ASCII-safe. |
| [e13-session-prompt.md](e13-session-prompt.md) | Dead source revival — WTTJ Algolia API, HelloWork URL fix, Working Nomads new URL, La French Tech new domain + 3 medium-ROI fixes | **4 revived**: wttj (500 jobs, Algolia API), hellowork (25 jobs, Playwright), la_french_tech (277 jobs, WelcomeKit Algolia), pagepersonnel_fr (55 jobs, Playwright). **3 confirmed dead**: working_nomads (paywall), robert_walters_fr (Cloudflare 403), meteojob (CAPTCHA). **4 re-probed dead**: licorne_society, urban_linker, hibyrd, getpro (DNS/SSL/timeout). Full run: 2,066 jobs. |
| [e14-session-prompt.md](e14-session-prompt.md) | LinkedIn guest API plugin + 4 NEEDS_BROWSER Playwright scrapers | linkedin.py OK (60 records) — guest scraper, server-rendered, description from `/jobs/view/{id}/`. indeed_es, indeed_fr, glassdoor, wellfound all built as NEEDS_BROWSER Playwright scrapers (15, 12, 30, 40 records). |
| [e15-session-prompt.md](e15-session-prompt.md) | Credential-free conversion — 5 sources | themuse OK (15, category fix), france_travail OK (12, website scraper replaces OAuth2), reed OK (326, `__NEXT_DATA__` replaces API key). infojobs_api SKIPPED (JS-rendered, Apify actor kept as fallback — later fixed in separate session). job_room_swiss OK (5, undocumented public REST API via Playwright network interception to find endpoint). |
| [e16-session-prompt.md](e16-session-prompt.md) *(planned)* | JobSpy: replace Playwright scrapers for Indeed/Glassdoor | Goal: replace indeed_fr, indeed_es, glassdoor with python-jobspy (4.3k ★). Eliminates NEEDS_BROWSER dependency for 3 sources. |
| [e17-session-prompt.md](e17-session-prompt.md) *(planned)* | Lightweight API/data upgrades (4 sources + 1 deletion) | jobup_ch → JSON API, working_nomads → public API test, remote_es_list → GitHub raw data (remote-es/remotes repo), la_french_tech passive → delete (confirmed dead). |
| [e18-session-prompt.md](e18-session-prompt.md) *(planned)* | Playwright reduction test — fourday_week + dynamite_jobs | Test if both sources work with plain HTTP. If yes, set NEEDS_BROWSER=False and eliminate Playwright dependency. |
| [e19-session-prompt.md](e19-session-prompt.md) | Relevance score on title + description, ranked viewer | `src/relevance.py`; `jobs.relevance_score` + `matched_keywords`, recomputed by `build_jobs_db.py`; `query_jobs.py --min-score`, sorted by score; `SCOUT_DB_PATH` test-database override. 405 of 4,111 jobs score ≥1, 166 score ≥3. Viewer on `dev/job-viewer`: default score ≥1 sorted by score, "Minimum relevance" control, Score column, matched-keyword labels. |
| [e20-session-prompt.md](e20-session-prompt.md) *(planned)* | Make every source return jobs | Full run, then fix each source that fails or returns nothing — incl. LinkedIn, Wellfound, Indeed, Careerjet, InfoJobs, TieTalent revival. |
| [e21-session-prompt.md](e21-session-prompt.md) *(planned)* | Search every keyword on every searchable source | Per-keyword loops, Adzuna/InfoJobs rotation. |
| [e22-session-prompt.md](e22-session-prompt.md) *(planned)* | LinkedIn, Google Jobs, Glassdoor + every other JobSpy board | Probe first; remote jobs from any country's board. |
| [e23-session-prompt.md](e23-session-prompt.md) *(planned)* | First/last seen + "still posted" flag | Data-derived last_seen; viewer hides not-recently-seen jobs by default. |
| [e24-session-prompt.md](e24-session-prompt.md) *(planned)* | Only load detail pages for new jobs | ~33 plugins; may need two sessions. |
| [e25-session-prompt.md](e25-session-prompt.md) *(planned, optional)* | Meaning-based matching, local model | Only if E19 ranking misses relevant jobs; install check first. |
