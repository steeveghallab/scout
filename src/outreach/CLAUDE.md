# src/outreach — Sending Messages

> **STATUS: NOT BUILT, ON HOLD INDEFINITELY.** No files exist in this folder (`renderer.py`,
> `email.py`, `linkedin.py` are all spec only).
>
> ⚠️ **POLICY CONFLICT:** the archived design below assumes bulk, throttled Gmail SMTP sending
> (≤ `email.send_max_per_run` per invocation, random inter-send gap). Current instruction
> (2026-09-12, root `CLAUDE.md` "Current implementation status") is that outreach/email is on
> hold indefinitely, and if it ever resumes: only send where it's legal to do so, prefer a
> contact already present in the job posting's own description over enrichment tools, and treat
> the job URL alone as a sufficient record when no contact exists. **Re-decide the approach
> before resuming this work**; do not silently merge the two.

Full renderer/email/LinkedIn rules and outreach-log rules → `docs/full-tool-spec.md`
§ "src/outreach — Sending Messages".
