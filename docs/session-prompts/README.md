# Session Prompts

One file per open coding session: the prompt pasted to start it. A finished session's file is
deleted — its output lives in the code and the other docs.

## Naming

`e<number>-session-prompt.md` — the same number is used in commit messages.

## What a prompt contains, in this order

| # | Section | Purpose |
|---|---|---|
| 1 | **Goal** | One paragraph — what is built and why; "Not in scope" if the boundary is not obvious |
| 2 | **Setup steps** | Install or environment prep (only if needed) |
| 3 | **Exact behaviour** | Numbered steps — what the code must do, in order |
| 4 | **Rules** | Hard constraints — before implementation details, so they are read first |
| 5 | **Reference data** | Per-source tables, URL lists, decision tables |
| 6 | **Output format** | Schema or example; say so if it reuses an existing schema |
| 7 | **What NOT to build** | Scope guard |
| 8 | **Test** | Exact commands + what to verify; no command repeated from Rules |
| 9 | **Output tracker** | Progress table (multi-source or multi-step sessions only) |
| 10 | **Standing rules** | Docs to update + commit instruction |
| 11 | **Reference** | How to run the tool, paths |

Keep it precise and literal — ambiguity becomes bugs. If a probe script is expected, say where it
goes, whether it is committed and who runs it. Every skipped source needs a place where the result
is recorded.

## Open prompts

| File | Session | Status |
|---|---|---|
| [e20-session-prompt.md](e20-session-prompt.md) | Make every source return jobs | In progress — see its "Left to do" |
| [e21-session-prompt.md](e21-session-prompt.md) | Search every keyword on every searchable source | Planned |
| [e22-session-prompt.md](e22-session-prompt.md) | LinkedIn, Google Jobs, Glassdoor + every other JobSpy board | Planned |
| [e23-session-prompt.md](e23-session-prompt.md) | First/last seen + "still posted" flag | Planned |
| [e24-session-prompt.md](e24-session-prompt.md) | Only load detail pages for new jobs | Planned; `BaseSource._fetch_description` already reuses saved descriptions and `run()` loads detail pages only for kept jobs |
| [e25-session-prompt.md](e25-session-prompt.md) | A second profile: another job, Spanish sources only | Mechanics built (per-profile sources, cache, folders, job keys); running each Spanish source with the profile's keywords is open |
| [e26-session-prompt.md](e26-session-prompt.md) | Run Scout twice a day on a schedule | Planned |
| [e27-session-prompt.md](e27-session-prompt.md) | Run sources in parallel, one process each, with a time limit that kills | Planned |
