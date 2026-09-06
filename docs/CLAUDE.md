# docs — Planning & research artefacts

Reference material. **No code reads this folder at runtime.** It's the human input that
later becomes config and source plugins. All files are committed (private repo).

## Files

| File | What it is | Feeds into |
|---|---|---|
| `Profile.pdf` | Steeve's LinkedIn profile export | The `SG` profile fields; the CV-analysis in `career-plan.md` |
| `career-plan.md` | Role targeting (5 in-scope roles), skills-gap analysis, 12-month certification plan, and **draft `SG` profile values** (keywords EN/FR/ES, salary bands, industries, outreach titles, company_size) | `config/config.yaml` → `profiles.SG` |
| `source-research/MASTER.md` | Consolidated ~130-source catalogue, tiered by how usable each is (free API → RSS → ATS endpoint → scrape → manual) | One plugin file per source in `src/discovery/sources/{passive,active}/` |
| `source-research/spain.md` · `france.md` · `global-remote.md` | The per-region research the MASTER list was built from. `global-remote` = worldwide remote boards + niche Agile/Product communities + ATS patterns, **not a country** | `MASTER.md` |
| `source-research/bcn-500-companies.md` | ~70 Barcelona-metro employers (500+) that run Agile/SAFe and hire Scrum Masters, with size band, likely ATS, priority | The active-track company watch list → `active_targets` + `outreach_targets` (phase 2) |

## Status of the numbers

Everything in `source-research/` is **provisional pending verification** — API limits,
ATS tokens, company headcounts. The open-questions sections in each file are the checklist.

## When to load this

Load `docs/CLAUDE.md` (this file) when defining the profile, choosing sources to build,
or seeding the company list. You do not need it to work on any `src/` module.
