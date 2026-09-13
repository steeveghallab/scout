# src/contacts — Contact Lookup & Email Verification

> **STATUS: NOT BUILT.** No files exist in this folder (`base.py`, `apollo.py`, `quickenrich.py`,
> `hunter.py`, `zerobounce.py`, `snov.py`, `verifier.py` are all spec only).
>
> ⚠️ **POLICY CONFLICT:** the archived design below assumes automatic Apollo/QuickEnrich lookups
> at High signal, gated only by a 30-day cooldown. Current instruction (2026-09-12, root
> `CLAUDE.md` "Current implementation status") is: only send where legal, prefer a contact
> already visible in the job posting's own description over any enrichment tool, and fall back
> to just the job URL when no contact exists — no forced enrichment. **Re-decide the approach
> before resuming this work**; do not silently merge the two.

Full verification chain, quota rules, lookup triggers, and storage rules → `docs/full-tool-spec.md`
§ "src/contacts — Contact Lookup & Email Verification".
