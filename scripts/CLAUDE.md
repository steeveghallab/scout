# scripts — Standalone repo utilities (NOT part of the `scout` package)

**`data/analysis/` is gitignored; `data/raw_jobs/` is committed (temporary exception, 2026-09-12)**
so collected job data syncs between the user's two laptops via git until a real sync/DB solution
exists. See root `CLAUDE.md` rule 10.

## run_jobs.py — DB-free full run

**Purpose:** run every working passive plugin outside the DB/writer pipeline and dump results to
`data/raw_jobs/jobs_YYYY-MM-DD.json` (one file per day, overwritten on same-day reruns). Used to
build up raw job data ahead of `consolidate_jobs.py` without touching `scout.db`.

- Run: `python scripts/run_jobs.py [--profile SG] [--include-experimental] [--refresh] [--source <name>]`
- Respects the same cache TTL and per-source page cap as `scout search`

## consolidate_jobs.py — daily-file merger

**Purpose:** Scan `data/raw_jobs/jobs_YYYY-MM-DD.json` files, deduplicate on `source + external_id`
(earliest occurrence wins), and write `data/raw_jobs/jobs_master.json` sorted by `date_found` descending.

- No flags. Run: `python scripts/consolidate_jobs.py`
- Prints: files read, total records, duplicates removed, written count, top 5 sources by count
- Skips unparseable files with a warning; overwrites `jobs_master.json` silently
- Idempotent — same output on repeated runs

## export_jobs_xlsx.py — ad hoc jobs overview

**Purpose:** one-off manual-inspection export. Reads `data/raw_jobs/jobs_master.json`, writes
`data/analysis/jobs_master_overview.xlsx` with two sheets: `Jobs` (flattened records, autofilter)
and `Summary` (per-field completeness %, jobs by source, remote/on-site split, posting language,
salary currency counts).

- No flags. Run: `python scripts/export_jobs_xlsx.py`
- Depends on `openpyxl` (not in `requirements.txt` — install ad hoc, this script is not part of
  the `scout` package's runtime)
- Overwrites the xlsx silently; not meant to be scheduled, just re-run when you want a fresh look

---

Helper scripts run on their own (`python scripts/<name>.py`), depend only on `requests` +
`PyYAML` (+ stdlib unless noted per-script above), and are **never imported by `src/`**. If the
`scout` CLI later needs one, it can graduate into a subcommand.

---

## probe_e<N>*.py — session probe scripts

One-off scripts used to check source reachability before building plugins. Named `probe_e<N>.py`
where N is the session number (e.g. `probe_e12.py`, `probe_e12b.py`).

**Commit probe scripts** — they are reference material for future sessions and needed if working
across multiple machines. Do NOT delete them after a session.

`probe_results.txt` — the captured stdout from a probe run; also committed as audit trail.

---

## check_sources.py — source feasibility prober  *(built — verified against the actual file 2026-09-12, matches this spec)*

**Purpose:** for each candidate job source, do ONE lightweight request and classify how hard
it is to consume. **Feasibility only — it must never harvest job listings.**

### I/O
- **Input:** `docs/source-research/sources.csv` — one row per candidate source
  (`name,kind,region,url,ease_hint,tos_flag,status,notes`).
- **Outputs (written incrementally — one append per source, so a crash loses ≤ 1 row):**
  - `docs/source-research/feasibility.csv` — machine-readable result per source
  - `docs/source-research/_log_probe.md` — chronological: `timestamp · method · url · status · note`
  - `docs/source-research/feasibility.md` — the human summary table is regenerated from `feasibility.csv`
    (the prose sections above/below the table are kept by hand).

### Rules
- **One request per source.** `HEAD` first; if not allowed, `GET` with `Range: bytes=0-4095`.
  Timeout 15 s. Realistic `User-Agent`. 1–2 s delay between requests.
- Fetch and respect `robots.txt` for the host before probing; record its position.
- **Never** follow pagination. **Never** write returned job rows anywhere.
- Classify to the ease scale from: HTTP status · `Content-Type` · body sniff
  (JSON / XML / RSS / HTML) · anti-bot markers (`cf-ray`, `server: cloudflare`, 403 / 429 / 456,
  CAPTCHA / "Just a moment" HTML).
  - `E1` 200 + JSON, no auth · `E2` 401/403-with-"api key"/OAuth doc · `E3` 200 + `application/rss+xml`/`atom` ·
    `E4` 200 + server-rendered HTML, no anti-bot · `E5` 200 + JS-shell HTML (no data in body) ·
    `E6` 403/429/456 + anti-bot marker · `E7` docs say partner/paid · `X` DNS failure / 404 / "closed".
- **Distinguish "blocked from this machine's IP" from "blocked against any client"** — record the
  marker (Cloudflare challenge vs hard 456/paywall), never collapse the two.
- `tos_flag` stays a **manual** field — the script does not judge terms of service.
- **Resumable:** on start, read `feasibility.csv`; skip sources already recorded unless `--recheck`
  (all) or `--recheck <name>` (one).

### `--ats` mode
Given `company` + optional ATS guesses, probe the known endpoint patterns and report which token
resolves (200 + job array):
`greenhouse` `boards-api.greenhouse.io/v1/boards/{t}/jobs` · `lever` `api.lever.co/v0/postings/{t}?mode=json` ·
`ashby` `api.ashbyhq.com/posting-api/job-board/{t}` · `recruitee` `{t}.recruitee.com/api/offers/` ·
`personio` `{t}.jobs.personio.de/xml` · `workable` `apply.workable.com/api/v1/widget/accounts/{t}` ·
`smartrecruiters` `api.smartrecruiters.com/v1/companies/{t}/postings` · `teamtailor` `{t}.teamtailor.com/jobs.rss`.
Try the obvious slug + hyphen/no-hyphen/`hr` variants. Output → the company's row in `feasibility.csv`.

### Not this script's job
Discovering *new* sources via web search — that's the deferred `src/source_finder/` (post-v1).
This script only probes the *known* candidate list.
