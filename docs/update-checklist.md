# Post-Task Update Checklist

Run through this after finishing any coding task. Check only the sections that apply.

---

## After adding or changing a plugin (`src/discovery/sources/passive/` or `active/`)

- [ ] `src/discovery/CLAUDE.md` — update per-source table (status, result count, tokens, notes)
- [ ] `~/.claude/projects/.../memory/project_plugin_progress.md` — update plugin status table
- [ ] `config/config.example.yaml` — add any new config keys (tokens, api keys)
- [ ] `docs/api-registrations.md` — if new E2+ source requiring registration

## After fixing a bug in base.py, run.py, or cli.py

- [ ] `src/discovery/CLAUDE.md` — if base interface changed (fetch/normalize signature, cache rules)
- [ ] Root `CLAUDE.md` — if CLI commands, orchestration flow, or constraints changed
- [ ] Relevant sub-CLAUDE.md (e.g. `src/pipeline/CLAUDE.md`, `src/contacts/CLAUDE.md`)

## After any DB or schema change

- [ ] `src/db/CLAUDE.md` — table definitions, constraints
- [ ] Root `CLAUDE.md` — 6-table summary if a table was added/removed
- [ ] `migrations/versions/` — Alembic migration created (never `create_all()`)

## After any CLI command change

- [ ] Root `CLAUDE.md` — CLI reference block
- [ ] `README.md` — copy-paste command reference

## At the end of every session

- [ ] `~/.claude/projects/.../memory/project_plugin_progress.md` — current state of all plugins
- [ ] Any other memory file that changed (`user_profile`, `feedback_*`, `project_*`)
- [ ] `MEMORY.md` index — add pointer if a new memory file was created
