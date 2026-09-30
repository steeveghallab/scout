# Fix plan — from the audit (`docs/source-audit-report.md`)

One small fix per chat, to keep each chat's context small. Start a **new chat** for every line and
paste the prompt shown. Do the lines in order. Mark a line `Done` when its fix has passed the live test.

**Fix order:** [order.md](order.md) — easier to read in the browser: open [order.html](order.html) (rebuild it with `python docs/session-prompts/fixes/make_order_html.py` after a fix).

**Fix order (Markdown):** [order.md](order.md) — one chat per line, colombiana first.

**Proof:** every fix is tested (3 keywords, before and after) and its proof written in [proofs/](proofs/README.md), one file per issue.

**Progress:** [issues.md](issues.md) lists every issue found (310) with a Status column.

## How to start a fix

- Shared fix: `run docs/session-prompts/fixes/shared.md item S1` (S2, S3 …)
- Plugin fix, one issue per chat: `run docs/session-prompts/fixes/plugin-fix.md for P001` (the ID from `issues.md`)
- Limited source: `run docs/session-prompts/fixes/shared.md item L1` (L2)

## Order and status

| Step | What | Prompt | Status |
|---|---|---|---|
| 1 | S1 Work-mode setting in the profile + hybrid kept only in the profile's places | shared.md S1 | |
| 2 | S2 Language keep rule | shared.md S2 | |
| 3 | S3 Remote jobs limited to other countries are dropped | shared.md S3 | |
| 4 | S4 Shared "since last run" date helper (first run: one month) | shared.md S4 | |
| 5 | S5 Shared page loop that reports "page limit reached" | shared.md S5 | |
| 6 | S6 SUSPECT = 0 raw records; raw count in the run status | shared.md S6 | |
| 7 | S7 Timeouts read from the real config key | shared.md S7 | |
| 7b | S8 One shared list of site rate limits (done at the end, see order.md) | shared.md S8 | |
| 8 | High plugins, one chat per issue (list in `plugins.md`, group High) | plugin-fix.md | |
| 9 | Medium plugins, one chat per issue (group Medium) | plugin-fix.md | |
| 10 | L1 Adzuna keyword rotation + daily budget | shared.md L1 | |
| 11 | L2 Apify budget | shared.md L2 | |
| 12 | Low plugins, one chat per issue (group Low) | plugin-fix.md | |

Steps 1–5 come first because many plugin failures (work setup, language, dates, pages) disappear
once the shared code exists; the plugin chats then only change what is specific to the site.
Overlaps: `e21` (every keyword) and `e22` (JobSpy boards) cover parts of steps 8–9.
