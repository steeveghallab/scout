# E10 Session Prompt — DB-Free Full Run Script

Project: Scout — c:\Users\steeve.ghallab\ProjectPerso\scout

---

## Goal

Build `scripts/run_jobs.py` — a standalone script that runs all working passive plugins
with full results and writes to `data/jobs_YYYY-MM-DD.json`, compatible with the
existing `scripts/consolidate_jobs.py` → XLSX workflow.

**Why:** The DB layer is not built yet. This script gives real job results now without it.

**Full workflow this enables:**
```
python scripts/run_jobs.py           → data/jobs_2026-XX-XX.json
python scripts/consolidate_jobs.py  → data/jobs_master.json
→ open in Excel / convert to XLSX
```

---

## What the script must do

1. **Auto-discover** all plugin files in `src/discovery/sources/passive/`
2. **Skip** plugins where `NEEDS_BROWSER = True` (print a skipped count at the end)
3. **Skip** plugins where `SOURCE_TIER = "experimental"` unless `--include-experimental` flag is passed
4. **Load config** from `config/config.yaml` via `src/config.py`
5. **Resolve profile** — default profile from config, override with `--profile <name>`
6. **Run each plugin** sequentially:
   - Call `source.run(profile)` — this does fetch → normalize → keep-filter → dedup-hash internally
   - Soft fail: catch any exception per source → print warning → continue
   - Print per-source summary: `✓ jobfluent: 25 jobs` or `✗ jobfluent: timeout`
7. **Cross-source dedup** by `dedup_hash` — within this run only (consolidate handles cross-day dedup)
8. **Write** the full result to `data/jobs_YYYY-MM-DD.json` — overwrite if file already exists
   - Format: JSON array of normalized job dicts (same schema as `normalize()` output)
   - Encoding: UTF-8
9. **Print final summary:**
   ```
   ─────────────────────────────────────
   Sources run:     42
   Sources skipped: 44  (NEEDS_BROWSER or experimental)
   Sources failed:   2
   Jobs fetched:  1,284
   Duplicates removed: 87
   Jobs written:  1,197  →  data/jobs_2026-09-09.json
   ─────────────────────────────────────
   ```
10. **Respect `--refresh`** — pass through to the plugin cache layer (clears cache before fetch)

---

## CLI interface

```
python scripts/run_jobs.py [--profile SG] [--include-experimental] [--refresh] [--source <name>]
```

| Flag | Behaviour |
|---|---|
| `--profile <name>` | Use a named profile from config.yaml (default: `default_profile` from config) |
| `--include-experimental` | Also run `experimental` tier sources |
| `--refresh` | Bypass cache on all sources for this run |
| `--source <name>` | Run only one named source (any tier, any NEEDS_BROWSER — useful for targeted testing) |

---

## Output format

Each record in the JSON array is the normalized dict returned by `source.normalize()`.
Must include at minimum these fields (they are already guaranteed by every plugin):

```json
{
  "source": "jobfluent",
  "external_id": "abc123",
  "title": "Product Manager",
  "company_name": "Acme Corp",
  "company_domain": null,
  "url": "https://...",
  "location": "Barcelona, Spain",
  "remote": true,
  "salary_min": null,
  "salary_max": null,
  "salary_currency": null,
  "posting_language": "en",
  "date_posted": "2026-09-08",
  "date_found": "2026-09-09",
  "tags": [],
  "apply_url": null,
  "contact_email": null,
  "contact_name": null,
  "contact_phone": null,
  "dedup_hash": "sha256...",
  "raw_data": {}
}
```

`raw_data` must be present (it's part of the normalize contract). Do NOT strip it.

---

## Plugin auto-discovery

Same pattern used by the existing orchestrator:

```python
import importlib
from pathlib import Path

PASSIVE_DIR = Path("src/discovery/sources/passive")

def load_plugins():
    plugins = []
    for path in sorted(PASSIVE_DIR.glob("*.py")):
        if path.name.startswith("_"):
            continue
        mod_name = f"discovery.sources.passive.{path.stem}"
        mod = importlib.import_module(mod_name)
        cls_name = next(
            (name for name in dir(mod) if name.endswith("Source") and name != "BaseSource"),
            None
        )
        if not cls_name:
            continue
        plugins.append((mod, getattr(mod, cls_name)))
    return plugins
```

Filter after loading:
- `NEEDS_BROWSER=True` → skip (unless `--source` targets it explicitly)
- `SOURCE_TIER="experimental"` → skip unless `--include-experimental`

---

## Error handling

- **Per-source exception** (timeout, parse error, HTTP error, anything) → catch, log, continue
- **0 records from a source** → log as `SUSPECT` (same as the main orchestrator) but continue
- **Cache errors** → log warning, continue without cache
- **Config load failure** → exit immediately with clear message

---

## File location

`scripts/run_jobs.py` — standalone script, not part of the `scout` package.

It must set `sys.path` at the top to include `src/`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
```

---

## Testing

After building:

```bash
# 1. Single source test
python scripts/run_jobs.py --source remoteok --refresh
# → should print 1 source, N jobs, write to data/jobs_YYYY-MM-DD.json

# 2. Core + best_effort only (default)
python scripts/run_jobs.py --refresh
# → should run ~42 sources, skip ~44, print summary, write JSON

# 3. Including experimental
python scripts/run_jobs.py --include-experimental --refresh
# → should run all non-browser sources

# 4. Verify output works with consolidate
python scripts/consolidate_jobs.py
# → should read the new daily file and merge into jobs_master.json
```

Spot-check the output JSON:
- All records have `source`, `external_id`, `title`, `date_found`
- No records with empty `title`
- `raw_data` present on every record
- `dedup_hash` present on every record

---

## What NOT to build

- No DB writes — not even an attempted import of SQLAlchemy
- No contact lookup, signal computation, notifications — those require DB
- No parallel fetching — sequential is fine for this script
- No `--test` mode — this script always fetches full results
- No XLSX conversion — that's a separate step the user does manually

---

## Standing rules

1. After building: run `python scripts/run_jobs.py --source remoteok --refresh` first
2. Then run the full `python scripts/run_jobs.py --refresh` and check the summary
3. Then run `python scripts/consolidate_jobs.py` and verify the master file
4. Update `docs/session-prompts/README.md` with E10 entry
5. Update `~/.claude/projects/.../memory/project_plugin_progress.md`
6. Commit and push to main when done

---

## How to run scout (reference)

```python
# Direct module import (no CLI needed for this script)
import sys
sys.path.insert(0, 'src')
from config import load_config
```
