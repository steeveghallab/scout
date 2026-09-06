# src/notifications — Run Alerts

## Files

| File | Role |
|---|---|
| `alerts.py` | Send email summary after every `scout search` run |

## alerts.py rules

- Triggered at the end of every `scout search` run (step 5 in data flow).
- Only sends if at least one of: new jobs found, new companies found, new contacts found.
- Recipient: `email.alert_recipient` from config.yaml.
- Uses Gmail SMTP (same credentials as outreach — `email.smtp_host`, `email.smtp_port`, `email.password`).
- Subject: `Scout — run summary: X new jobs · Y companies · Z contacts`
- Body: plain-text table — source name / count / errors.
- Never blocks the run — if email fails, log warning and continue.
- No HTML, no template — plain-text only. This is a system alert, not an outreach message.
- Not subject to the outreach send throttle — it is one system mail per run.
- Body includes the per-source status lines from the run (`OK` / `SUSPECT` / `FAIL` / `SKIPPED`).
