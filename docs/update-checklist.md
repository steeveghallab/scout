# Post-Task Update Checklist

Run through this after finishing any coding task. Check only the sections that apply.

`scripts/check_docs.py` runs on every commit (pre-commit hook) and catches stale plugin counts,
dangling `§`-heading references and status rows for deleted plugins. It cannot judge whether prose
is accurate — that is this checklist, or `/check-structure` for a deeper pass.

---

## After adding, changing, or deleting a plugin (`src/discovery/sources/passive/` or `active/`)

- [ ] `src/discovery/CLAUDE.md` — per-source table row (status, count, tokens, one-line notes);
      a deleted plugin's row is removed and the plugin added to `docs/dead-sources.md`'s RETIRED table
- [ ] Root `CLAUDE.md` "Data sources" section — plugin count
- [ ] `config/config.example.yaml` — new config keys added, keys of a deleted plugin removed
- [ ] `docs/api-registrations.md` — if the source needs a registration or key
- [ ] `python scripts/check_docs.py`

## After changing `base.py`, `browser.py` or the active-track `_base.py`

- [ ] `src/discovery/CLAUDE.md` — if the passive base interface changed (fetch/normalize, cache rules)
- [ ] `src/discovery/sources/active/CLAUDE.md` — if the active-track helpers changed
- [ ] Root `CLAUDE.md` — if commands, run flow or constraints changed

## After changing `dates.py`, `language.py` or `work_mode.py` (shared by many plugins)

- [ ] `src/discovery/CLAUDE.md` — the "normalized fields" rules (`date_posted`, `posting_language`, keep filter)
- [ ] Re-run one real job of each source that uses the changed helper (rule number one) — not only the tests

## After changing a script (`scripts/*.py`)

- [ ] `scripts/CLAUDE.md` — the script's description (I/O paths, flags, what it prints)
- [ ] Root `CLAUDE.md` "Current implementation status" and folder structure

## At the end of every session

- [ ] `python scripts/check_docs.py`
- [ ] Memory files that changed (`~/.claude/projects/.../memory/*.md`) and the `MEMORY.md` index
