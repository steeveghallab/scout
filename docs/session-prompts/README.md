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

| Section | Purpose |
|---|---|
| **Goal** | One paragraph — what is being built and why |
| **Exact behaviour** | Numbered steps — what the code must do, in order |
| **Rules** | Hard constraints (no external deps, file location, encoding, etc.) |
| **Output format** | Schema or example of what the script/command produces |
| **Test** | Exact commands to run + what to verify |
| **Standing rules** | Docs to update + commit/push instruction |

Keep it precise and literal. Claude follows the prompt exactly — ambiguity becomes bugs.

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
