# E28b — Finish the passive-track audit (review loop, report)

## Goal

Finish the audit started in E28 (`docs/session-prompts/e28-session-prompt.md`, requirements in
`docs/source-audit-requirements.md`). The first pass and the first review are done. What is left:
the answers to the reviewer's 24 round-1 items, review rounds 2–3, the report
`docs/source-audit-report.md`, and the final message to the user.

The user is away during this session: run it to the end on your own. **Do not ask the user
questions.** Anything you cannot settle goes in the report as `UNKNOWN` or "Disputed".

Not in scope: fixing anything. Read-only, as in E28.

## Where things stand

All working files are in `data/analysis/audit/` (git-ignored):

| File | What it holds | Status |
|---|---|---|
| `agent_common.md` | Brief given to the plugin agents: profiles, rules, output format | Done, reuse as is |
| `main_parts.md` | Parts A, B, D, E, F, G + section 8 inputs (Adzuna/Apify usage, budget numbers) | Done |
| `agent1_plugins.md` | First pass, 27 plugins (adzuna … jobup_ch), 5 profile tables, notes, UNKNOWN list | Done, round-1 answers **missing** |
| `agent2_plugins.md` | First pass, 27 plugins (kairosds … working_nomads), same format | Done, round-1 answers **missing** |
| `review_round_1.md` | Reviewer's round 1: items A1-1…A1-9 (agent 1), A2-1…A2-15 (agent 2), cross-agent consistency (14 points), accepted as is | Done |

The E28 agents were stopped and cannot be resumed. New agents start with no memory: their
knowledge is the files above plus the code.

`git status` at the start of E28 (compare at the end — nothing else may change except
`docs/source-audit-report.md` and this prompt file):

```
 M data/raw_jobs/SG/jobs_master.json
 M docs/CLAUDE.md
?? .claude/settings.json
?? data/raw_jobs/SG/jobs_2026-09-29.json
?? docs/session-prompts/e28-session-prompt.md
?? docs/source-audit-requirements.md
```

## Exact behaviour

1. **Setup:** read in full `docs/source-audit-requirements.md`, `data/analysis/audit/agent_common.md`,
   `data/analysis/audit/review_round_1.md`. Read `main_parts.md` (you will merge it into the report).
   Do not read `agent1_plugins.md` / `agent2_plugins.md` in full yourself — the agents do; you read
   only what you need for the report.
2. **Round-1 answers — start two agents in the background** (the user authorizes these three agents
   for this session: two answerers, one reviewer):
   - **Agent 1b** — owns `agent1_plugins.md`. **Agent 2b** — owns `agent2_plugins.md`.
   - Each prompt says: read in full `docs/source-audit-requirements.md`, `agent_common.md`, its own
     plugin file (its first pass), and `review_round_1.md` (its "Items for agent N" section and every
     "Cross-agent consistency" point about its plugins). For each item: re-check (read the plugin
     completely again; live check when the item asks for one), then **change** the verdict or **keep**
     it with the reason. Update its file in place (tables, notes, UNKNOWN list) and add a section
     "Review round 1 answers": one line per item — id, changed/kept, why, evidence.
   - **Write the answers section first** (every item listed as "pending") and fill it in item by
     item, so partial work survives if the agent is stopped.
   - Rules from `agent_common.md` apply (read-only, evidence + method, live checks one at a time with
     2 s between requests to the same site, never Adzuna/InfoJobs/Apify, no skills, no sub-agents).
   - Scratch files only in the agent's own folder: `<scratchpad>\agent1b\` or `<scratchpad>\agent2b\`.
     Never delete or overwrite anything else in the scratchpad (in E28 one agent deleted another's
     file).
3. **When both are done, start agent 3b (reviewer)** with: the requirements file, `agent_common.md`,
   `review_round_1.md`, both plugin files. It checks each round-1 item against the answer (resolved /
   still open, with reason), re-checks the cross-agent consistency points, and writes
   `data/analysis/audit/review_round_2.md` (open items per agent, same format as round 1). Own scratch
   folder `<scratchpad>\agent3b\`.
4. **Round 3 (only if round 2 leaves items open):** send the open items to agents 1b/2b (continue
   them with `SendMessage`; they keep their context this time), then agent 3b writes
   `review_round_3.md`. After round 3, stop: every item still open goes to the report's "Disputed"
   section with both positions.
5. **If an agent stops before finishing** (limit, error): check its file. If its answers section is
   partly filled, start one new agent for the "pending" items only. If it happens twice for the same
   step, stop that step and record the unanswered items as "Not re-checked" in the report.
6. **Write `docs/source-audit-report.md`** in the order of requirements section 7/8 "The report":
   1. Coverage — every profile with its four settings as found; every plugin by name (54, count =
      files in `src/discovery/sources/passive/` without `__init__.py`) with read completely yes/no,
      profiles checked, live checks done; every part A–G with the files read.
   2. Parts A, B, D, E, F, G — from `main_parts.md`.
   3. Plugins — one table per profile (SG, colombiana, colombiana_test, SGManager, SGTest), one row per
      plugin, sorted by severity, merged from both agent files after the review.
   4. Every `UNKNOWN`, with the live check that settles it.
   5. Review — per round: what was sent back, what changed, what is still disputed (both positions).
   6. Sources with a limit — the section 8 proposal. Numbers are in `main_parts.md` "Section 8
      inputs"; present, for each share of the daily quota (1%, 2%, 5%, 10%, 20%, 30%) and each
      calls-per-keyword option (5 countries × 2 pages = 10; 1 country × 2 pages = 2; 1 country × 1
      page = 1): calls/day, keywords/day, days to cover SG (17) / colombiana (12) / both (29), week
      and month totals vs 1,000 / 2,500. Note that the month limit caps a daily run at ~80 calls
      (32% of 250), and that the Adzuna key is shared by every profile that runs it. Apify: per
      account, list price $0.00108/job; the colombiana 29 Sept "measured" $0.000008 for 60 jobs is not
      credible; shares of 1%/2%/3% of the $5 monthly credit per day with 20 or 60 jobs per keyword.
7. **Final message to the user**, plain words, short:
   - issues grouped by severity (High first), one line each: plugin, which jobs are missed or wrongly
     kept;
   - setup issues (Parts A, B, D–G);
   - sources with a limit and the proposal, with its numbers;
   - what could not be settled (`UNKNOWN`, "Disputed", "Not re-checked").

## Rules

- **Read-only:** no change to any plugin, script, config, database or doc, except writing
  `docs/source-audit-report.md` and files in `data/analysis/audit/`.
- **No call to Adzuna, InfoJobs or Apify.**
- **Database:** read only a copy of `data/scout.db` (root `CLAUDE.md` rule 16), never the file itself.
- **Suspect the code first** (root `CLAUDE.md` rule 0). A docstring or a doc line is not evidence.
- No skill loaded; no agent other than agents 1b, 2b, 3b.
- Do not commit, do not push. The user reads the report first.
- Report progress to the user precisely: "review written" and "answers written" are different steps.

## Test

Before the final message:
- The report's coverage section lists every profile and all 54 plugin files by name.
- Every plugin row has a verdict for every requirement and profile.
- Every round-1 item appears in the review section as resolved, disputed or not re-checked.
- `git status` shows no change other than `docs/source-audit-report.md` and this prompt file, compared
  with the list above.

## Output tracker

| Step | Status |
|---|---|
| Agents 1b and 2b started | Done (2026-09-30) |
| Round-1 answers: agent 1b (9 items) / agent 2b (15 items) | 1b answers written (9 + 14 cross-agent) / 2b answers written (15 + 14 cross-agent) |
| Review round 2 | Written: round 1 all resolved, disputes accepted; 5 new items agent 1, 6 new items agent 2 |
| Round 3 (if needed) | Skipped by the user (token budget); agent 2b stopped by the user, its last item A2-R2-6 done by the main session; round-2 answers not reviewed |
| Report written | Done: docs/source-audit-report.md (54 plugins, 5 profiles, round-2 answers not re-checked) |
| Final message to the user | Done |
