# src/reminders — Follow-up Checker

## Files

| File | Role |
|---|---|
| `checker.py` | Find overdue follow-ups across both pipeline tracks |

## checker.py rules

- "today" = the **local calendar date** (timestamps are stored UTC; convert before comparing).
- Checks both tracks:
  - Passive: `jobs` where `status = applied` AND `follow_up_date <= today`
  - Active: `active_targets` where `status = Outreach sent` AND `date_status_changed + followup_reminder_days <= today`
- `followup_reminder_days` comes from the active profile config.
- Output: printed table — job/company name, status, days overdue, contact name if any.
- `--profile <name>` filters to that profile's jobs and targets.
- No DB writes — read-only command.
- Called by `scout reminders [--profile <name>]`.
