# Fix one plugin issue

The user names one issue ID from `issues.md` (e.g. `P042`). Fix **only that issue**: one plugin, one
requirement. Do not fix anything else in the plugin, even if you see it. Keep the context small.

## Read only this

1. The issue's line in `order.md` (`grep -n "| P042 |" docs/session-prompts/fixes/order.md`): the bug in plain words, the proposed fix, how to check it.
2. The plugin's line in `plugins.md` (`grep -n "^| <plugin> |"`) — for the evidence.
3. The plugin file `src/discovery/sources/passive/<plugin>.py`, completely.
4. The plugin's audit note: `grep -n "<plugin>" docs/source-audit-report.md`, then read only the lines
   of its note in Appendix B that concern this requirement. Do not read the whole report.

Do not read other plugins, other docs or the agent files.

## Do

1. Present the proposal in plain words, in exactly this format, then **wait for the user's yes**:
   - **Rule:** the line's Rule column (what the plugin must do with the profile).
   - **Today:** what the plugin does not take from the profile, in one sentence.
   - **After:** what it will do with the profile's data (e.g. one search per profile keyword).
   - **What you'll see:** the test numbers before → after (from the Test data).
   - **Side effects:** anything visible that changes (e.g. fewer jobs, and why).
2. If the issue's `When` column in `issues.md` (`grep -n "^| P042 |"`) says "after S…" and that shared fix is not `Done` in `README.md`, stop
   and tell the user.
3. Change only what this issue needs.
4. **Test run — mandatory, every issue** (root `CLAUDE.md` rule one). Small, not a full run:
   - Use exactly the line's **Test data** column in `order.md` (profile, 3 keywords, locations, extra case):
     direct plugin call with a profile dict holding those keywords and locations, and `cache_dir` in a temp
     folder; database only as a copy (`SCOUT_DB_PATH`, rule 16). Never the real cache or `data/scout.db`.
   - Run it **before and after** the change, and check the line "How to check it worked" of `order.md`.
   - Open 2–3 saved jobs and compare them with the site.
   - Not proven = not done: if the test fails or cannot run, say so and leave the issue open.
5. `pytest tests/ -q` must still pass.
6. Update the plugin's docstring / its row in `src/discovery/CLAUDE.md` only if they describe what changed.
7. Write the proof file `docs/session-prompts/fixes/proofs/P042.md`: title `P042 — <plugin> — <requirement>`, then the command run, the keywords used, the result before →
   after (searches made, raw jobs, jobs kept), the 2–3 jobs compared with the site (title + URL), verdict.
8. Set the issue's Status to `Done` in `issues.md` (only with a proof written). When every issue of the plugin is `Done`, mark the
   plugin `Done` in `plugins.md`. Rebuild the view: `python docs/session-prompts/fixes/make_order_html.py`.
   No commit unless the user asks.

## Report (short)

What changed, the live result (before → after), anything left open.
