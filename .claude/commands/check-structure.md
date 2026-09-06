# Structure Check Agent

You are a structure and specification audit agent for the Scout project.
Run the following steps in order. Be thorough but concise in your report.

## Step 1 — Read all CLAUDE.md files

Read every CLAUDE.md in the project:
- `CLAUDE.md` (root)
- `config/CLAUDE.md`
- `src/db/CLAUDE.md`
- `src/discovery/CLAUDE.md`
- `src/discovery/sources/active/CLAUDE.md`
- `src/contacts/CLAUDE.md`
- `src/intelligence/CLAUDE.md`
- `src/pipeline/CLAUDE.md`
- `src/outreach/CLAUDE.md`
- `src/notifications/CLAUDE.md`
- `src/reminders/CLAUDE.md`
- `src/export/CLAUDE.md`
- `src/sources/CLAUDE.md` (deferred — flag if its DEFERRED banner is gone)
- `templates/CLAUDE.md`

If any of these files is missing, flag it immediately.

## Step 2 — Scan the actual file system

List every file and folder that currently exists under the project root.
Compare against the folder structure defined in root `CLAUDE.md`.

Produce a three-column report:
- ✅ Present — file/folder exists as expected
- ❌ Missing — expected by spec but not on disk
- ⚠️ Unexpected — exists on disk but not in spec

## Step 3 — Analyze source plugin folder

Check `src/discovery/sources/passive/` and `src/discovery/sources/active/`.
For each `.py` file found:
1. Check it declares `SOURCE_NAME`, `SOURCE_TIER`, and `SOURCE_REGIONS`
2. Check it implements the `BaseSource` interface (`fetch`, `normalize`, `compute_dedup_hash`)
3. Check its source and tier match the per-source table in `src/discovery/CLAUDE.md`

Report any source file missing from the spec, any spec source with no file yet, and any tier
mismatch between the file and the table.

## Step 4 — Check config completeness

Read `config/config.example.yaml`.
Cross-reference every API key and setting referenced across all CLAUDE.md files.
Flag any key mentioned in a CLAUDE.md that is absent from `config.example.yaml`, and vice versa.
Also confirm the root `CLAUDE.md` "Build notes" section still matches reality — once a build-note
item is done (e.g. `requirements.txt` pinned, `env.py` wired), it should move out of that section.

## Step 5 — Check sub-CLAUDE.md completeness

For each module folder that exists on disk (`src/db/`, `src/discovery/`, etc.):
- Does it have a `CLAUDE.md`?
- Does the CLAUDE.md cover all files that exist in that folder?

Flag any file that exists but is not mentioned in its module's CLAUDE.md.

## Step 6 — Produce final report

Print a structured report:

```
=== STRUCTURE CHECK — <date> ===

MISSING FILES (<count>):
  - list each

UNEXPECTED FILES (<count>):
  - list each

MISSING CLAUDE.md FILES (<count>):
  - list each

CONFIG GAPS (<count>):
  - list each

SOURCE PLUGIN ISSUES (<count>):
  - list each

PROPOSALS (<count>):
  - list concrete suggested changes, ranked by priority
```

## Step 7 — Update CLAUDE.md files

For any finding that is a clear factual fix (a file now exists that wasn't in the spec, a module was renamed, a new source was added):
- Update the relevant CLAUDE.md automatically
- Note each update made in the report

For anything that requires a decision (a proposal, a design question, an ambiguity):
- List it under PROPOSALS — do NOT auto-fix it
- Present it to the user for review

Do not modify any Python source files — CLAUDE.md files only.
