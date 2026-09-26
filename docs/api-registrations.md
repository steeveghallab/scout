# API Registrations — Scout E2 Sources

Sources that need a free account. Register once, paste the credentials into `config/config.yaml`.

---

## 1. Adzuna
**Register:** https://developer.adzuna.com  
**What you get:** `app_id` (short ID) + `app_key` (long key)  
**Config keys:**
```yaml
adzuna:
  app_id: "YOUR_APP_ID"
  app_key: "YOUR_APP_KEY"
```
**Quota:** 25/minute, 250/day, 1,000/week, 2,500/month by default (developer.adzuna.com/docs/terms_of_service)  
**Note:** Primary source — most important one to register first.

---

## 2. France Travail — no longer needed (2026-09-14)
~~**Register:** https://francetravail.io/partenaires~~  
**No credentials needed.** `france_travail.py` now uses a public website scraper
(`candidat.francetravail.fr/offres/recherche`) instead of the OAuth2 API.
20 results per keyword query (JS-gated pagination); description fetched from detail pages.

---

## 3. Reed — no longer needed (2026-09-14)
~~**Register:** https://www.reed.co.uk/developers~~  
**No credentials needed.** `reed.py` now uses a `__NEXT_DATA__` scraper on
`www.reed.co.uk/jobs/<slug>?remote=true` instead of the Official API.
25 results per page; pagination works via `pageno=N`; 326 jobs in test run.

---

## 4. Findwork — no longer needed (2026-09-14)
~~**Register:** https://findwork.dev/developers~~  
**No credentials needed.** `findwork.py` now uses a public HTML scraper on `findwork.dev/?search=<kw>&page=N`
instead of the Token API. Django server-rendered pages; 242 jobs in test run.

---

## 5. USAJobs — no longer needed (2026-09-14)
~~**Register:** https://developer.usajobs.gov~~  
**No credentials needed.** `usajobs.py` now uses the internal `POST /Search/ExecuteSearch` endpoint
instead of the Official API. No API key or email header required; 125 jobs in test run (US federal remote jobs).

---

## 5b. InfoJobs official API  *(free route for infojobs_api — preferred over Apify)*
**Register:** https://developer.infojobs.net — log in with an InfoJobs account (create one on their
employment portal if you have none), register an application, copy its **Client ID** and **Client secret**.
**Config keys:**
```yaml
infojobs:
  client_id: "YOUR_CLIENT_ID"
  client_secret: "YOUR_CLIENT_SECRET"
```
**How it is used:** HTTP basic authentication with those two values on every call; operations
`GET https://api.infojobs.net/api/9/offer` (search) and `GET https://api.infojobs.net/api/7/offer/{id}`
(full description), both role "public", scope "none" (no user login).
**Direct scraping checked 2026-09-26:** one load of `infojobs.net/ofertas-trabajo?keyword=administrativo` in a
normal Playwright Chromium returned HTTP 405 and a "¿Eres humano o un robot?" page (no offers). Not
possible without disguising the browser or solving the check — not done. GitHub was searched the same day:
every working InfoJobs project uses this official API, an Apify actor, or a 2021 Selenium script.
**Terms of use (developer.infojobs.net/legal/legal/terms-of-use.xhtml, read 2026-09-26 through a page
summary — read the page itself before registering):** §3.3 prohibits apps that are "agregadores de ofertas" and
apps that use InfoJobs data to build another job portal (§1.1); §3.5 says apps that **store/export InfoJobs
data**, sell job postings, or make more than 250,000 calls a day must join the InfoJobs **Partners program** and
sign an agreement (contact gestiondatos@infojobs.net); caching is allowed to improve the candidate experience (§1.1),
user data may not be stored. Scout collects offers from many boards and stores them, so a personal-use
question to gestiondatos@infojobs.net is advisable before relying on the API. No public notice about the closed
registration was found (developer site home page, 2026-09-26).
**Status 2026-09-26:** InfoJobs shows "The registration of new apps is currently unavailable. We hope to
offer it again shortly" — no credentials can be created until it reopens. Until then `infojobs_api.py`
falls back to the Apify actor (if `apify.api_key` is set), or runs nothing.
**Not confirmed from the pages read (2026-09-25):** that registration is free, whether an approval
step exists, the rate limits, and the terms of use ("Condiciones de uso") — read them when you register.
When both keys are set, `infojobs_api.py` never calls Apify.

---

## 6. Apify  *(fallback for InfoJobs only — see note)*
**Register:** https://apify.com  
**What you get:** `api_key` (one string, under Settings → Integrations)  
**Config keys:**
```yaml
apify:
  api_key: "YOUR_APIFY_API_KEY"
```
**Quota:** $5/month free credit — access is blocked once it's used up, unused credit doesn't roll over  
**Note:** `job_room_swiss.py` no longer needs this key — rebuilt 2026-09-15 against a public,
unauthenticated endpoint discovered on the site itself (see `src/discovery/CLAUDE.md`). Only
`infojobs_api` still uses the Apify actor path (`solidcode~infojobs-net-scraper`, $0.00108 per job on
the free plan, no per-run fee), and it runs synchronously, waiting up to 2 minutes for results. Each
profile can use its own account: `apify_api_key` and `use_apify` in its `config.yaml` block. The token
is under Settings → API & integrations (menu names not re-checked).

---

## 7. Careerjet  *(runs in every full run when the key is set)*
**IP whitelist (needed):** in the Careerjet publisher dashboard add the outgoing IP of the machine that runs
Scout (a box for up to 8 addresses); otherwise every call answers `403 Unauthorized access from IP <ip>`.
Seen 2026-09-26 with IP 87.58.86.95. A home IP can change, and each laptop has its own — add both. (Source:
third-party write-ups; Careerjet's own API page does not mention it.)
**Register:** https://www.careerjet.com/partners/api  
**What you get:** an API key (v4 API, sent as Basic auth)  
**Config keys:**
```yaml
careerjet:
  api_key: "YOUR_API_KEY"
```
**Quota:** No number on Careerjet's own page; third-party docs cite ~1,000 requests/hour  
**Note:** Careerjet has listings across many countries including Spain and France.

---

## Not needed

| Source | Why no key |
|---|---|
| themuse | Public API — runs without any registration |
| remoteok, remotive, himalayas, jobicy, arbeitnow | E1 — open APIs |
| greenhouse, smartrecruiters, lever, ashby, recruitee, workable, personio, landing_jobs | ATS pattern — no key, just company tokens |
