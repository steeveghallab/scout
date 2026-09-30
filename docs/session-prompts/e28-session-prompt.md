# E28 — Audit of the whole passive track

## Goal

Audit how Scout is set up and every passive plugin, against
`docs/source-audit-requirements.md`, and hand back one report, `docs/source-audit-report.md`, that
proves every profile, every plugin and every part of the setup was checked. Known problem that
started this audit: many plugins do not build their search from the profile (fixed search terms
such as `"product manager"`, only the first N keywords, fixed locations or remote-only filters,
page and result caps). The audit finds every case like these, and every other gap against the
requirements.

The user is away during this session: run it to the end on your own. **Do not ask the user
questions.** Anything you cannot settle is written in the report as `UNKNOWN` or "Disputed".

Not in scope: fixing anything. The audit is read-only; fixes come in later sessions, one source at
a time.

## Setup steps

- Read, in full: `docs/source-audit-requirements.md` (the requirements — the reference for every
  verdict), root `CLAUDE.md`, `src/discovery/CLAUDE.md`, `config/CLAUDE.md`, `scripts/CLAUDE.md`.
- List the profiles in `config/config.yaml` and the files in `src/discovery/sources/passive/`.
  Compare the plugin files with the two agent lists in the requirements (section 7); a plugin in
  neither list is added to the agent with fewer plugins.
- Latest run records: `cache/passive/run_status_<date>_<profile>.json` and the raw caches
  `cache/passive/<source>_<profile>_<date>.json` (latest date per profile).
- Working folder for the agents' results: `data/analysis/audit/` (not committed).

## Exact behaviour

1. **Start agents 1 and 2 in the background** (the user authorizes these three agents for this
   session). Each gets a self-contained prompt with: the path of the requirements file and the
   instruction to read it in full; its plugin list; every profile's name and its settings as read
   from `config/config.yaml`; the paths of the run records and caches; the rules of section 7 of
   the requirements (read-only, evidence, method, live checks); its output file
   (`data/analysis/audit/agent1_plugins.md`, `agent2_plugins.md`) in the report format of section 7
   (one table per profile, R1–R13, severity, evidence, then its `UNKNOWN` list).
2. **While they run**, do Parts A, B, D, E, F, G yourself (requirements section 5). Write them to
   `data/analysis/audit/main_parts.md`.
3. **When agents 1 and 2 are done, start agent 3 (reviewer)** with the requirements file, both
   agents' output files, and the review rules of section 7 ("Review by agent 3"). It writes each
   round to `data/analysis/audit/review_round_<n>.md`.
4. **Review loop:** send each item agent 3 raises back to the agent that did the plugin (continue
   that agent with its context), with the exact list. The agent checks again and updates its file.
   Agent 3 reviews again. At most 3 rounds; what is still disputed goes to the report's "Disputed"
   section with both positions.
5. **Write `docs/source-audit-report.md`** in the order of section 7 "The report": coverage, parts,
   plugin tables per profile, `UNKNOWN`s, review, sources with a limit (section 8 proposal).
6. **Tell the user**, in the final message, in plain words:
   - the issues, grouped by severity (High first), one line each: which plugin, what jobs are
     missed or wrongly kept;
   - the setup issues (Parts A, B, D–G);
   - the sources with a limit and the proposal (section 8), with its numbers;
   - what could not be settled (`UNKNOWN`, "Disputed").

## Rules

- **Read-only:** no change to any plugin, script, config, database or doc, except writing
  `docs/source-audit-report.md` and the files in `data/analysis/audit/`.
- **No call to Adzuna, InfoJobs or Apify** — they use a quota or paid credit. Other sites may be
  checked live: one request at a time, `network.scraper_delay_seconds` between requests to the
  same site, legitimate routes only (no captcha or anti-bot bypass, no login).
- **Database:** for Part F, read a copy of `data/scout.db` (root `CLAUDE.md` rule 16), never the
  file itself.
- **Every file read completely** — the agents too. Evidence and method on every verdict
  (requirements section 7).
- **Suspect the code first** (root `CLAUDE.md` rule 0). A docstring or a doc line is not evidence.
- No skill loaded; no agent other than the three above.

## Reference data

- Requirements: `docs/source-audit-requirements.md` — sections 1–4 (how Scout must work, the
  profile, what is dropped, special sources), 5 (Parts A–G), 6 (R1–R13), 7 (how the audit is run,
  agents, review, report), 8 (limited sources).
- Adzuna limits: 250 calls/day, 1,000/week, 2,500/month (`config/CLAUDE.md`). Current code: 5
  keywords × `adzuna.countries` × 2 pages per run. Usage: `api_quota_usage` table,
  `python scripts/quota_status.py`.
- Apify: free account, $5 credit/month; spend per run in `spend_log`.

## Output format

`docs/source-audit-report.md`, structure of requirements section 7 "The report". The Adzuna and
Apify proposal (section 8) shows, for each share of the daily quota proposed (starting with the
user's figure of about 1%): calls per day, keywords per day, days to cover every keyword of each
profile, week and month totals against the limits.

## What NOT to build

- No fix, no new helper, no config change, no new plugin — findings only.
- No rotation or budget code for Adzuna / Apify — a proposal only.

## Test

Before the final message:
- The coverage section lists every profile and every plugin file by name (count equals the files
  in `src/discovery/sources/passive/`, `__init__.py` excluded).
- Every plugin row has a verdict for every requirement and profile.
- `git status` shows no change other than `docs/source-audit-report.md` (and whatever was already
  uncommitted at the start — note it at the start and compare).

## Output tracker

| Step | Status |
|---|---|
| Agents 1 and 2 started | |
| Parts A, B, D, E, F, G | |
| Agent 1 done / Agent 2 done | |
| Review rounds (1–3) | |
| Report written | |
| Final message to the user | |

## Standing rules

- Do not commit, do not push. The user reads the report first.
- No doc other than the report is updated in this session.

## Reference

```
python scripts/quota_status.py
ls src/discovery/sources/passive/
```
