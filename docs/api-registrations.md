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
**Quota:** 1,000 calls/month on free tier  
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

## 4. Findwork
**Register:** https://findwork.dev/developers  
**What you get:** `api_key` (one string)  
**Config keys:**
```yaml
findwork:
  api_key: "YOUR_API_KEY"
```
**Quota:** Free tier  
**Note:** Remote-focused global tech board.

---

## 5. USAJobs
**Register:** https://developer.usajobs.gov  
**What you get:** `api_key` (one string)  
**Config keys:**
```yaml
usajobs:
  api_key: "YOUR_API_KEY"
  user_agent: "your.email@example.com"   # <-- use YOUR actual email
```
**Quota:** Free, no stated cap  
**Note:** US federal government jobs only. The `user_agent` field must be your real email — USAJobs requires it in every request header.

---

## 6. Apify  *(used by both InfoJobs and Swiss Job Room)*
**Register:** https://apify.com  
**What you get:** `api_key` (one string, under Settings → Integrations)  
**Config keys:**
```yaml
apify:
  api_key: "YOUR_APIFY_API_KEY"
```
**Quota:** Free tier includes actor run credits (~$5/month equivalent)  
**Note:** One key covers both `infojobs_api` and `job_room_swiss`. Both plugins run the actor synchronously and wait up to 2 minutes for results.

---

## 7. Careerjet  *(E1 source, currently SKIPPED)*
**Register:** https://www.careerjet.com/partners/  
**What you get:** `affid` (affiliate ID)  
**Config keys:**
```yaml
careerjet:
  affid: "YOUR_AFFID"
```
**Quota:** Unlimited  
**Note:** Careerjet has listings across many countries including Spain and France.

---

## Not needed

| Source | Why no key |
|---|---|
| themuse | Public API — runs without any registration |
| remoteok, remotive, himalayas, jobicy, arbeitnow | E1 — open APIs |
| greenhouse, smartrecruiters, lever, ashby, recruitee, workable, personio, landing_jobs | ATS pattern — no key, just company tokens |
