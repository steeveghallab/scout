# scripts — Standalone repo utilities (NOT part of the `scout` package)

## consolidate_jobs.py — daily-file merger

**Purpose:** Scan `data/jobs_YYYY-MM-DD.json` files, deduplicate on `source + external_id`
(earliest occurrence wins), and write `data/jobs_master.json` sorted by `date_found` descending.

- No flags. Run: `python scripts/consolidate_jobs.py`
- Prints: files read, total records, duplicates removed, written count, top 5 sources by count
- Skips unparseable files with a warning; overwrites `jobs_master.json` silently
- Idempotent — same output on repeated runs

---

Helper scripts run on their own (`python scripts/<name>.py`), depend only on `requests` +
`PyYAML` (+ stdlib), and are **never imported by `src/`**. If the `scout` CLI later needs one,
it can graduate into a subcommand.

---

## probe_e<N>*.py — session probe scripts

One-off scripts used to check source reachability before building plugins. Named `probe_e<N>.py`
where N is the session number (e.g. `probe_e12.py`, `probe_e12b.py`).

**Commit probe scripts** — they are reference material for future sessions and needed if working
across multiple machines. Do NOT delete them after a session.

`probe_results.txt` — the captured stdout from a probe run; also committed as audit trail.

---

## check_sources.py — source feasibility prober  *(to build)*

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
