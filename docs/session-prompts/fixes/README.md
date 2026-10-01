# Fix plan — from the audit (`docs/source-audit-report.md`)

One small fix per chat, to keep each chat's context small. Start a **new chat** for every line and
paste the prompt shown. Do the lines in order. Set a line's Status to `Done` in `order.md` when its fix has passed the live test.

**The list:** [order.md](order.md) — the only list of fixes: order, bug, proposed fix, check, command and **Status**, one line per fix (S4's 54 subtasks under it). Read it in the browser: [order.html](order.html), rebuilt with `python docs/session-prompts/fixes/make_order_html.py` after each fix.

**Proof:** every fix is tested (3 keywords, before and after) and its proof written in [proofs/](proofs/README.md), one file per issue.

## How to start a fix

- Shared fix: `run docs/session-prompts/fixes/shared.md item S1` (S2, S3 …)
- Plugin fix, one issue per chat: `run docs/session-prompts/fixes/plugin-fix.md for P001` (the ID from `order.md`)
- Limited source: `run docs/session-prompts/fixes/shared.md item L1` (L2)
