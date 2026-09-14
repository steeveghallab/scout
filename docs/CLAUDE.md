# docs — Planning & research artefacts

Reference material. **No code reads this folder at runtime.** It's the human input that
later becomes config and source plugins. All files are committed (private repo).

## When to load this

Load `docs/CLAUDE.md` when defining the profile, choosing sources to build, or seeding the
company list. You do not need it to work on any `src/` module.

## Files

| File | What it is | Feeds into |
|---|---|---|
| `config/cv_versions/Profile.pdf` | Steeve's LinkedIn profile export (moved from docs/ in commit fa80a2d) | The `SG` profile fields; the CV-analysis in `career-plan.md` |
| `career-plan.md` | Role targeting (5 in-scope roles), skills-gap analysis, 12-month certification plan, and **draft `SG` profile values** (keywords EN/FR/ES, salary bands, industries, outreach titles, company_size) | `config/config.yaml` → `profiles.SG` |
| `source-research/MASTER.md` | Consolidated ~130-source catalogue, tiered by how usable each is (free API → RSS → ATS endpoint → scrape → manual) | One plugin file per source in `src/discovery/sources/{passive,active}/` |
| `source-research/spain.md` · `france.md` · `global-remote.md` | The per-region research the MASTER list was built from. `global-remote` = worldwide remote boards + niche Agile/Product communities + ATS patterns, **not a country**. All three files have been fully mined into `sources.csv` | `MASTER.md` |
| `source-research/bcn-500-companies.md` | ~70 Barcelona-metro employers (500+) that run Agile/SAFe and hire Scrum Masters, with size band, likely ATS, priority | The active-track company watch list → `active_targets` + `outreach_targets` (phase 2) |
| `source-research/sources.csv` | Structured candidate list — **input** to `scripts/check_sources.py`. Columns: `name,kind,region,url,ease_hint,tos_flag,status,notes`. **163 rows** as of 2026-09-07 — fully mined from spain.md + france.md + global-remote.md + MASTER.md | the prober |
| `source-research/feasibility.md` | Human-readable feasibility summary (ease scale, per-source status ✅/⚠️/❌/⬜, what's left to verify). Table regenerable from `feasibility.csv` | which sources to build first |
| `source-research/feasibility.csv` | Machine-readable prober **output** — one result row per source | `feasibility.md` |
| `source-research/_log_*.md` · `_feasibility_*.md` | Raw fetch logs + partial agent outputs from the manual verification passes (kept as the audit trail) | superseded by `feasibility.md` |
| `session-prompts/` | One `.md` per coding session — the exact prompt pasted to start it. See `session-prompts/README.md` for naming convention and structure guide | Reference / how-to |
| `api-registrations.md` | Registration checklist for all E2 sources that need a free API key — URLs, what credentials you get, exact `config.yaml` snippets | `config/config.yaml` → paste credentials there |
| `dead-sources.md` | Authoritative record of confirmed-dead/blocked source plugins, including a "RETIRED — plugin file deleted" list that must not be rebuilt without a new reason to believe the site changed | Checked before adding or reviving any passive/active source plugin |
| `full-tool-spec.md` | Archive of Scout's full not-yet-built design (CLI reference, DB schema, data flow, active/contacts/outreach/pipeline/intelligence/notifications/reminders/export/templates) — moved out of root and module `CLAUDE.md` files 2026-09-12 so those stay short and reflect only what's built | Read when resuming work on any not-yet-built module; see root `CLAUDE.md` "Current implementation status" |
| `source-research/plugin-history-archive.md` | Full session-by-session narrative of passive-plugin building/fixing/dead-source-auditing, moved out of `src/discovery/CLAUDE.md` 2026-09-12 | Reference only — durable lessons are extracted into `src/discovery/CLAUDE.md`'s "Lessons learned" section |

## Other files committed for cross-laptop sync

These files have no Scout runtime role — committed so they sync between the user's two laptops
via git (same reason raw_jobs/ and raw_companies/ are committed, per root CLAUDE.md rule 10).

| File | What it is |
|---|---|
| `1766060520891.jpg` | Screenshot / reference image |
| `Six Sigma_*.pdf` (6 files) | External study materials — certification training manuals |
| `Steeve Ghallab_AC.pdf` | Personal document — address confirmation |
| `Steeve Ghallab_POA.pdf` | Personal document — proof of address |

---

## How verification works now

`scripts/check_sources.py` (see `scripts/CLAUDE.md`) probes each row of `sources.csv` with **one
lightweight request**, writes the result to `feasibility.csv` **and** `_log_probe.md` immediately
(append-per-row, resumable), and classifies each to the ease scale. **Feasibility only — it never
harvests listings.** LLM agents proved unreliable for this (rate limits + stream stalls); the
script replaces them.

## Status of the numbers

Everything in `source-research/` is **provisional pending verification** — API limits,
ATS tokens, company headcounts. `feasibility.md` §"What's left to verify" is the live checklist.

