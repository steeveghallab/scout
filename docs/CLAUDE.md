# docs — Planning & research

Reference material. No Scout code reads this folder, except `scripts/check_sources.py`
(`source-research/sources.csv` in, `feasibility.csv` / `feasibility.md` / `_log_probe.md` out).
Load this file when defining the profile, choosing sources to build, or seeding the company list.

## Files

| File | What it is |
|---|---|
| `career-plan.md` | Role targeting (5 in-scope roles), skills gap, 12-month certification plan, draft `SG` profile values (keywords EN/FR/ES, salary bands, industries, outreach titles, company size); based on `config/cv_versions/Profile.pdf` |
| `source-research/MASTER.md` | ~130-source candidate catalogue, tiered by how usable each is (free API → RSS → ATS endpoint → scrape → manual) |
| `source-research/sources.csv` | Candidate list, input to `check_sources.py`: `name,kind,region,url,ease_hint,tos_flag,status,notes` |
| `source-research/feasibility.csv` · `feasibility.md` | Prober output, one row per source · human summary (its table is regenerated from the csv; "What's left to verify" is the open checklist) |
| `source-research/bcn-500-companies.md` | ~70 Barcelona-metro employers (500+) running Agile/SAFe: size band, likely ATS, priority — candidate input for the active track |
| `session-prompts/` | One prompt per open session — see its `README.md` |
| `api-registrations.md` | Registration steps for sources that need a key, with `config.yaml` snippets |
| `dead-sources.md` | Sources dead for job search — check before adding or reviving a plugin |
| `update-checklist.md` | Docs to update after a task |
| `source-audit-requirements.md` | What every passive plugin must satisfy (profile keywords, locations, all pages, no caps…), how to audit it, report format, failures already seen |
| `source-audit-report.md` | Audit of the passive track (30 Sept 2026): every plugin checked per profile, issues found, Adzuna/Apify budget proposal. Fix plan → `session-prompts/fixes/` |

`check_sources.py` does one lightweight request per source and classifies it on the ease scale —
feasibility only, it never collects listings (see `scripts/CLAUDE.md`).

## Other committed files

No Scout role — committed so they sync between the user's two laptops: `1766060520891.jpg`,
`Six Sigma_*.pdf` / `Six-Sigma-*.pdf` (6 study manuals), `Steeve Ghallab_AC.pdf`,
`Steeve Ghallab_POA.pdf` (personal documents).
