# Fix one plugin issue

The user names one issue ID from `issues.md` (e.g. `P042`). Fix **only that issue**: one plugin, one
requirement. Do not fix anything else in the plugin, even if you see it. Keep the context small.

## Read only this

1. The issue's row: `grep -n "^| P042 |" docs/session-prompts/fixes/issues.md` → plugin + requirement.
2. The plugin's line in `plugins.md` (`grep -n "^| <plugin> |"`) — for the evidence.
3. The plugin file `src/discovery/sources/passive/<plugin>.py`, completely.
4. The plugin's audit note: `grep -n "<plugin>" docs/source-audit-report.md`, then read only the lines
   of its note in Appendix B that concern this requirement. Do not read the whole report.

Do not read other plugins, other docs or the agent files.

## Do

1. Say in 2–3 lines what you will change for this one issue. **Wait for the user's yes.**
2. If the issue's `When` column says "after S…" and that shared fix is not `Done` in `README.md`, stop
   and tell the user.
3. Change only what this issue needs.
4. Live test (root `CLAUDE.md` rule one): one keyword, 1–2 pages, direct plugin call or
   `python scripts/run_jobs.py --profile SGTest --source <plugin>` on a DB copy (`SCOUT_DB_PATH`, rule 16).
   Compare 2–3 saved jobs with the site.
5. `pytest tests/ -q` must still pass.
6. Update the plugin's docstring / its row in `src/discovery/CLAUDE.md` only if they describe what changed.
7. Set the issue's Status to `Done` in `issues.md`. When every issue of the plugin is `Done`, mark the
   plugin `Done` in `plugins.md`. No commit unless the user asks.

## Report (short)

What changed, the live result (before → after), anything left open.
