# API Registrations

Sources that need an account or key. Register once, paste the credentials into `config/config.yaml`.

---

## 1. Adzuna
**Register:** https://developer.adzuna.com
**What you get:** `app_id` (short ID) + `app_key` (long key)
```yaml
adzuna:
  app_id: "YOUR_APP_ID"
  app_key: "YOUR_APP_KEY"
```
**Quota:** 25/minute, 250/day, 1,000/week, 2,500/month (developer.adzuna.com/docs/terms_of_service)

---

## 2. InfoJobs official API  *(preferred route for `infojobs_api`)*
**Register:** https://developer.infojobs.net — log in with an InfoJobs account, register an
application, copy its **Client ID** and **Client secret**. Registration of new apps is currently
closed ("currently unavailable"); until it reopens `infojobs_api.py` uses the Apify actor (section 3)
when the profile's `use_apify` is on, or runs nothing.
```yaml
infojobs:
  client_id: "YOUR_CLIENT_ID"
  client_secret: "YOUR_CLIENT_SECRET"
```
**How it is used:** HTTP basic auth on every call; `GET https://api.infojobs.net/api/9/offer`
(search) and `GET https://api.infojobs.net/api/7/offer/{id}` (full description), role "public",
no user login. When both keys are set, Apify is never called.
**Terms of use** (developer.infojobs.net/legal/legal/terms-of-use.xhtml — read the page itself
before registering): §3.3 prohibits job-offer aggregators and apps that build another job portal
(§1.1); §3.5 requires the Partners program for apps that store/export InfoJobs data. Scout stores
offers from many boards, so ask gestiondatos@infojobs.net about personal use before relying on it.
Rate limits and whether registration is free are not stated on the pages read.
**Direct scraping:** infojobs.net answers a normal Playwright browser with HTTP 405 and a human
check — not usable.

---

## 3. Apify  *(InfoJobs fallback only)*
**Register:** https://apify.com — token under Settings → API & integrations.
```yaml
apify:
  api_key: "YOUR_APIFY_API_KEY"
```
A profile can use its own account: `apify_api_key` and `use_apify: true` in its `profiles:` block.
**Quota:** $5/month free credit — access blocked once used up, no rollover.
**Use:** actor `solidcode~infojobs-net-scraper`, $0.00108 per job on the free plan, no per-run fee;
runs synchronously, waiting up to 2 minutes.

---

## 4. Careerjet
**Register:** https://www.careerjet.com/partners/api — API key (v4 API, Basic auth).
```yaml
careerjet:
  api_key: "YOUR_API_KEY"
```
**IP whitelist (required):** in the Careerjet publisher dashboard add the outgoing IP of each
machine that runs Scout (up to 8 addresses); otherwise every call answers
`403 Unauthorized access from IP <ip>`. Use the IP named in that 403 message — it can differ from
what ipify shows. A home IP can change.
**Quota:** not published by Careerjet; third-party docs cite ~1,000 requests/hour.

---

## Not needed

| Source | Why no key |
|---|---|
| france_travail, reed, findwork, usajobs | Public website / internal endpoint |
| themuse, remoteok, remotive, himalayas, jobicy, arbeitnow | Open APIs |
| greenhouse, smartrecruiters, lever, ashby, recruitee, workable, personio, landing_jobs | ATS endpoints — company tokens only (workable also has a public cross-company search) |
| job_room_swiss | Public endpoint on the site |
