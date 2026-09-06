# src/export — CSV Export

## Files

| File | Role |
|---|---|
| `csv_export.py` | Export all tables to CSV files, filterable by profile |

## csv_export.py rules

- Called by `scout export [--profile <name>]`.
- Exports to `data/exports/YYYY-MM-DD/` (`YYYY-MM-DD` = local calendar date) — one CSV per table.
- Tables exported: `jobs`, `active_targets`, `companies`, `contacts`, `outreach_log`, `pipeline_history`.
- `--profile <name>`: filters `jobs` and `active_targets` by `profile_id`. Companies and contacts are global — always exported in full.
- `raw_data JSON` column excluded from CSV (too large, not human-readable). All other columns included.
- File names: `jobs.csv`, `active_targets.csv`, `companies.csv`, `contacts.csv`, `outreach_log.csv`, `pipeline_history.csv`.
- No DB writes — read-only command.
- Print path to output folder when done.
