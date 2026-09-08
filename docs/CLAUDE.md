# docs — Planning & research artefacts

Reference material. **No code reads this folder at runtime.** It's the human input that
later becomes config and source plugins. All files are committed (private repo).

## Files

| File | What it is | Feeds into |
|---|---|---|
| `Profile.pdf` | Steeve's LinkedIn profile export | The `SG` profile fields; the CV-analysis in `career-plan.md` |
| `career-plan.md` | Role targeting (5 in-scope roles), skills-gap analysis, 12-month certification plan, and **draft `SG` profile values** (keywords EN/FR/ES, salary bands, industries, outreach titles, company_size) | `config/config.yaml` → `profiles.SG` |
| `source-research/MASTER.md` | Consolidated ~130-source catalogue, tiered by how usable each is (free API → RSS → ATS endpoint → scrape → manual) | One plugin file per source in `src/discovery/sources/{passive,active}/` |
| `source-research/spain.md` · `france.md` · `global-remote.md` | The per-region research the MASTER list was built from. `global-remote` = worldwide remote boards + niche Agile/Product communities + ATS patterns, **not a country**. All three files have been fully mined into `sources.csv` | `MASTER.md` |
| `source-research/bcn-500-companies.md` | ~70 Barcelona-metro employers (500+) that run Agile/SAFe and hire Scrum Masters, with size band, likely ATS, priority | The active-track company watch list → `active_targets` + `outreach_targets` (phase 2) |
| `source-research/sources.csv` | Structured candidate list — **input** to `scripts/check_sources.py`. Columns: `name,kind,region,url,ease_hint,tos_flag,status,notes`. **163 rows** as of 2026-09-07 — fully mined from spain.md + france.md + global-remote.md + MASTER.md | the prober |
| `source-research/feasibility.md` | Human-readable feasibility summary (ease scale, per-source status ✅/⚠️/❌/⬜, what's left to verify). Table regenerable from `feasibility.csv` | which sources to build first |
| `source-research/feasibility.csv` | Machine-readable prober **output** — one result row per source | `feasibility.md` |
| `source-research/_log_*.md` · `_feasibility_*.md` | Raw fetch logs + partial agent outputs from the manual verification passes (kept as the audit trail) | superseded by `feasibility.md` |
| `e6-session-prompt.md` | Session prompt for E6 — consolidation script build (`scripts/consolidate_jobs.py`); merge daily JSON files into `jobs_master.json` | `scripts/consolidate_jobs.py` |
| `api-registrations.md` | Registration checklist for all E2 sources that need a free API key — URLs, what credentials you get, exact `config.yaml` snippets | `config/config.yaml` → paste credentials there |
| `e4-session-prompt.md` | Session prompt for E4 — ~60 HTML scraper sources from `feasibility.csv`, organized into 6 priority groups; paste as opening message to start an E4 coding session | `src/discovery/sources/passive/` |

## How verification works now

`scripts/check_sources.py` (see `scripts/CLAUDE.md`) probes each row of `sources.csv` with **one
lightweight request**, writes the result to `feasibility.csv` **and** `_log_probe.md` immediately
(append-per-row, resumable), and classifies each to the ease scale. **Feasibility only — it never
harvests listings.** LLM agents proved unreliable for this (rate limits + stream stalls); the
script replaces them.

## Status of the numbers

Everything in `source-research/` is **provisional pending verification** — API limits,
ATS tokens, company headcounts. `feasibility.md` §"What's left to verify" is the live checklist.

## When to load this

Load `docs/CLAUDE.md` (this file) when defining the profile, choosing sources to build,
or seeding the company list. You do not need it to work on any `src/` module.
