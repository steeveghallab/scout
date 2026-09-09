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

## Index

| File | What was built |
|---|---|
| [e4-session-prompt.md](e4-session-prompt.md) | HTML scraper plugins — passive sources requiring BeautifulSoup |
| [e5-session-prompt.md](e5-session-prompt.md) | Contact & apply fields surfaced from every passive source plugin |
| [e6-session-prompt.md](e6-session-prompt.md) | `scripts/consolidate_jobs.py` — merge daily JSON files into `jobs_master.json` |
| [e7-session-prompt.md](e7-session-prompt.md) | P5 community sources investigation — probe 8 skeletons, build real scrapers where server-rendered |
| [e8-session-prompt.md](e8-session-prompt.md) | P6 API investigation — jobs_ch, tietalent, wellfound: check for public APIs before browser |
| [e9-session-prompt.md](e9-session-prompt.md) | P6 remaining — 3 scrapers built (jobup_ch, remote_es_list API, talent_com_fr); 4 NEEDS_BROWSER confirmed (lennys_jobs, indeed_es, indeed_fr, glassdoor + ToS risk) |
| [e10-session-prompt.md](e10-session-prompt.md) | DB-free full run script — `scripts/run_jobs.py` fetches all working plugins → `data/jobs_YYYY-MM-DD.json` → compatible with consolidate_jobs.py |
| [e11-session-prompt.md](e11-session-prompt.md) | Playwright infrastructure + P2 NEEDS_BROWSER plugins — shared browser helper, probe + build 10 JS-only sources (wttj, working_nomads, dynamite_jobs, manfred, and 6 others) |
