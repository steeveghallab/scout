# Post-Task Update Checklist

Run through this after finishing any coding task. Check only the sections that apply.

**Automated backstop, 2026-09-13:** `scripts/check_docs.py` runs automatically on every commit
(via `.pre-commit-config.yaml` — `pip install pre-commit && pre-commit install` once per
clone/laptop) and catches the mechanically-checkable class of drift: stale plugin counts, dangling
`§`-heading cross-references, and leftover status-table rows for deleted plugins. It does **not**
replace this checklist — it can't judge whether prose is still accurate, only whether counts and
references resolve. Run `python scripts/check_docs.py` manually any time; `--strict` exits 1 on
any finding (that's what the hook uses). For a deeper, semantic pass (does a whole section still
make sense, not just does it reference real things), use `/check-structure`.

---

## After adding, changing, or deleting a plugin (`src/discovery/sources/passive/` or `active/`)

- [ ] `src/discovery/CLAUDE.md` — update per-source table (status, result count, tokens, notes);
      if deleting, remove the live status row entirely (not just mark it dead) and add it to
      `docs/dead-sources.md`'s RETIRED table instead
- [ ] Root `CLAUDE.md` "Data sources" section — plugin count (`scripts/check_docs.py` catches a
      wrong number, but won't remind you to check in the first place)
- [ ] `config/config.example.yaml` — add any new config keys (tokens, api keys); remove any that
      belonged only to a now-deleted plugin
- [ ] `docs/api-registrations.md` — if a new E2+ source requires registration
- [ ] Run `python scripts/check_docs.py` before committing

## After fixing a bug in `base.py`, `run.py`, `cli.py`, or the active-track `_base.py`

- [ ] `src/discovery/CLAUDE.md` — if the passive base interface changed (fetch/normalize
      signature, cache rules)
- [ ] `src/discovery/sources/active/CLAUDE.md` — if the active-track shared helpers changed
- [ ] Root `CLAUDE.md` — if CLI commands, orchestration flow, or constraints changed

## After any change to what actually runs today (`scripts/*.py`)

- [ ] `scripts/CLAUDE.md` — keep the per-script description accurate (I/O paths, flags, what it
      prints)
- [ ] Root `CLAUDE.md` "Current implementation status" section and folder-structure diagram

## At the end of every session

- [ ] Run `python scripts/check_docs.py` one more time
- [ ] Any memory file that changed (`~/.claude/projects/.../memory/*.md`)
- [ ] `MEMORY.md` index (in the same memory directory) — add a pointer if a new memory file was
      created
