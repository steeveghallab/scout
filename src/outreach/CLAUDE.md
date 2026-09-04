# src/outreach — Sending Messages

## Files

| File | Role |
|---|---|
| `renderer.py` | Load + render Jinja2 templates (StrictUndefined) |
| `email.py` | Gmail SMTP — compose, send, log |
| `linkedin.py` | Draft message, open browser, confirm, log |

## renderer.py rules

- Jinja2 environment: `StrictUndefined` — any missing variable raises an error **before** sending anything.
- Template path: `templates/<lang>/<template_name>.j2`
- Language selected by this priority: (1) explicit `--lang` flag, (2) `contact.posting_language` from the linked job, (3) profile `languages[0]` default. Never infer language from LinkedIn URL — a linkedin.com/in/ URL has no country signal.
- Renderer is always called before send — never send an unrendered template.
- `--test` flag: renderer runs, output printed to stdout, nothing sent, nothing logged.

## email.py rules

- Gmail SMTP only. Credentials from `config.yaml` (`email:` section — `smtp_host`, `smtp_port`, `password`).
- Compose = render template → show preview → ask "Send? [y/N]" → on Y: send + log.
- Always log to `outreach_log` after send: `channel=email, date_sent=now, message_used=<rendered body>`.
- `--test`: print rendered email to stdout, skip SMTP, skip log.

## linkedin.py rules

- No direct API. Flow: render message → print to terminal → open LinkedIn profile URL in browser → user pastes message manually → confirm sent? [y/N] → on Y: log.
- `--test`: print rendered message only, do not open browser, do not log.

## Log rules

- Every outreach attempt = one row in `outreach_log`.
- Multi-round follow-ups = new rows (do not update existing rows).
- `scout log-reply <outreach_log_id>` → sets `outreach_log.date_replied = today` and records reply notes.
- Log targets `outreach_log_id`, never `contact_id` — a contact can have multiple open outreach entries simultaneously.
- Never delete outreach_log rows.
