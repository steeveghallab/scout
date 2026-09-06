# src/pipeline — Pipeline Management

## Files

| File | Role |
|---|---|
| `passive.py` | CRUD + stage transitions for the passive track (`jobs` table) |
| `active.py` | CRUD + stage transitions for the active track (`active_targets` table) |
| `history.py` | Shared utility — write every stage change to `pipeline_history` |

## Stage values

**Passive (`jobs.status`):** Saved → Applied → Interview → Offer → Rejected
**Active (`active_targets.status`):** Target → Outreach sent → Reply received → Meeting → Opportunity

## history.py — rules

Every status change in either track calls `history.log(job_id=..., active_target_id=..., from_status=..., to_status=..., notes=...)`.

- Exactly one of `job_id` or `active_target_id` must be non-null (enforced by DB CHECK constraint).
- `changed_at` = UTC timestamp, set by `history.py`, not by the caller. Any date-only comparison
  downstream (reminders, TTLs) converts to the local calendar date first — see root CLAUDE.md.
- Never delete pipeline_history rows — permanent audit log.
- `notes` is optional but encouraged: why the stage changed.

## passive.py rules

- `scout promote <job_id>` → creates an `active_targets` entry for the job's company + logs to pipeline_history with `from_status=None, to_status=Target`.
- Stage transitions validate allowed values — raise error on invalid status.
- `scout update <id>` can change: `status, notes, cv_version_used, follow_up_date`.

## active.py rules

- `scout active move <id> <new_status>` → updates `active_targets.status` + `date_status_changed` + logs to pipeline_history.
- `scout active add <company_id>` → INSERT into `active_targets` with `status=Target` + log to pipeline_history.
- Stage transitions validate allowed values.
