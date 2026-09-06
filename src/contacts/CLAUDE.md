# src/contacts — Contact Lookup & Email Verification

## What this module does

Finds contacts (name, role, email, LinkedIn) at companies. Verifies email deliverability. Stores everything in the `contacts` table with `raw_data`.

## files

Quotas for all of these → `config/CLAUDE.md` (single reference, provisional pending research).

| File | Role |
|---|---|
| `base.py` | Abstract base for contact *finders* — `lookup()` only |
| `apollo.py` | Apollo.io — High-signal auto-lookup |
| `quickenrich.py` | QuickEnrich — on-demand Medium/Low lookup |
| `hunter.py` | Hunter.io — email finder + verification |
| `zerobounce.py` | ZeroBounce — email verification only |
| `snov.py` | Snov.io — one-time trial, **verification only** — does NOT implement BaseContactFinder |
| `verifier.py` | Multi-layer email verification orchestrator — DNS, (opt-in SMTP), hunter, zerobounce, snov, country APIs |

## base.py interface

```python
class BaseContactFinder:
    def lookup(self, company_domain: str) -> list[dict]   # returns raw contact records
```

Implements: `apollo.py`, `quickenrich.py`, `hunter.py`.
Does NOT implement: `snov.py` (verification only), `zerobounce.py` (verification only).

Every finder saves the raw API response to `cache/contacts/<source>_<domain>_<YYYY-MM-DD>.json` before returning. Cache TTL: 30 days.

## Lookup triggers

| Signal | When | Tool |
|---|---|---|
| High | Auto at search time — if `companies.last_contact_lookup` is null or > 30 days | `apollo.py` |
| Medium / Low | On-demand only: `scout contact lookup <company_id>` | `quickenrich.py` |
| Any | Manual: `scout contact add` | User entry |

After every Apollo call: print "Apollo used: this run. Monitor remaining quota at apollo.io dashboard."
Never track Apollo quota in DB — user checks the dashboard.

## Email verification — verifier.py

Verification runs on all new contacts after lookup. Layered approach, no country restriction:

```
1. DNS/MX check (dnspython)     → eliminates dead domains. Free, unlimited, instant.
2. SMTP probe          [OPT-IN] → ask the mail server if the inbox exists.
3. Apollo built-in              → already part of Apollo lookup.
4. Hunter.io API                → 50/month free. Global.
5. ZeroBounce API               → 100/month free. Global.
6. Country-specific APIs        → Dropcontact (FR), Kaspr (EU) — keys under dropcontact:/kaspr:
7. Pattern gen + SMTP [OPT-IN]  → guess firstname.lastname@domain, verify via SMTP.
```

- **Layers 2 and 7 are off by default** (`verification.smtp_probe: false`). Live SMTP probes from a
  residential IP or your sending domain harm sender reputation and are unreliable against
  Google/Microsoft (they greylist or blanket-accept). Enable only from a throwaway IP.
- With `smtp_probe: false`, a contact can still be verified by layers 3–6; if none confirm, leave
  `email_verified = False` rather than probing.
- Layer 1 requires the `dnspython` package (see root CLAUDE.md Build notes).

Set `contacts.email_verified = True` only when a verification layer confirms deliverability.
Set `contacts.source` to the tool that found the contact (e.g. `apollo`, `hunter`, `pattern`).

## Storage rules

- Every contact record: `raw_data JSON` = complete API response for this contact.
- `contacts.last_lookup` = date this specific contact was last verified or updated.
- `companies.last_contact_lookup` = date we last ran any lookup for this company — used to skip the whole company before making any API call.
- A contact belongs to a company (`company_id`), optionally to a job (`job_id`). If the job is deleted, contact survives (ON DELETE SET NULL).
- Contacts are global — no `profile_id`.

## Quota rules

- Never call Apollo for Medium/Low-signal companies — QuickEnrich only.
- Always check `companies.last_contact_lookup` before any API call — skip the whole company if < 30 days.
- If Apollo quota appears exhausted (no results returned despite valid company): warn user, skip.
- Snov.io: 50 one-time credits only. Reserve for highest-value contacts. Do not use in bulk.
