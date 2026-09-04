# src/contacts — Contact Lookup & Email Verification

## What this module does

Finds contacts (name, role, email, LinkedIn) at companies. Verifies email deliverability. Stores everything in the `contacts` table with `raw_data`.

## files

| File | Role |
|---|---|
| `base.py` | Abstract base all contact finders implement |
| `apollo.py` | Apollo.io — 100 credits/month (High-signal auto-lookup) |
| `quickenrich.py` | QuickEnrich — 300/month (on-demand Medium/Low) |
| `snov.py` | Snov.io — 50-credit one-time trial (verification only) |
| `verifier.py` | Multi-layer email verification orchestrator |

## base.py interface

```python
class BaseContactFinder:
    def lookup(self, company_domain: str) -> list[dict]   # returns raw contact records
```

Every finder saves the raw API response to `cache/contacts/<source>_<domain>_<YYYY-MM-DD>.json` before returning. Cache TTL: 30 days.

## Lookup triggers

| Signal | When | Tool |
|---|---|---|
| High | Auto at search time — if `companies.last_lookup` is null or > 30 days | `apollo.py` |
| Medium / Low | On-demand only: `scout contact lookup <company_id>` | `quickenrich.py` |
| Any | Manual: `scout contact add` | User entry |

After every Apollo call: print "Apollo used: this run. Monitor remaining quota at apollo.io dashboard."
Never track Apollo quota in DB — user checks the dashboard.

## Email verification — verifier.py

Verification runs on all new contacts after lookup. Layered approach, no country restriction:

```
1. DNS/MX check (dns.resolver)  → eliminates dead domains. Free, unlimited, instant.
2. SMTP probe                   → ask mail server if inbox exists. Free, ~70% of servers allow it.
3. Apollo built-in              → already part of Apollo lookup.
4. Hunter.io API                → 50/month free. Global.
5. ZeroBounce API               → 100/month free. Global.
6. Country-specific APIs        → from config (Dropcontact for FR, Kaspr for EU, etc.)
7. Pattern generation + SMTP    → guess firstname.lastname@domain, verify via SMTP.
                                   Fallback for any country with no database coverage.
```

Set `contacts.email_verified = True` only when a verification layer confirms deliverability.
Set `contacts.source` to the tool that found the contact (e.g. `apollo`, `hunter`, `pattern`).

## Storage rules

- Every contact record: `raw_data JSON` = complete API response for this contact.
- `contacts.last_lookup` = date of most recent lookup for this company. Used to skip re-lookup.
- A contact belongs to a company (`company_id`), optionally to a job (`job_id`). If the job is deleted, contact survives (ON DELETE SET NULL).
- Contacts are global — no `profile_id`.

## Quota rules

- Never call Apollo for Medium/Low-signal companies — QuickEnrich only.
- Always check `companies.last_lookup` before any API call — skip if < 30 days.
- If Apollo quota appears exhausted (no results returned despite valid company): warn user, skip.
- Snov.io: 50 one-time credits only. Reserve for highest-value contacts. Do not use in bulk.
