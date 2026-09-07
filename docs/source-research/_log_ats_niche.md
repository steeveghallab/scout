# Chronological fetch log — Tier 3 (ATS) + Tier 4 (niche) + Tier 5 (hard-access) feasibility

_One line per URL fetched/probed. ISO-8601 UTC · METHOD · URL · HTTP status/error · 1-line result._
_Session start ~2026-09-06T20:45Z. Timestamps back-filled for the first batch (probes run before this log existed), exact thereafter._

| Timestamp (UTC) | Method | URL | Status | Result |
|---|---|---|---|---|
| 2026-09-06T20:48Z | GET (WebFetch) | https://boards-api.greenhouse.io/v1/boards/stripe/jobs | 200 | JSON, top-level `jobs[]`, 300+ postings. Greenhouse public board pattern confirmed. |
| 2026-09-06T20:48Z | GET (WebFetch) | https://api.lever.co/v0/postings/netflix?mode=json | 404 | Not on Lever — wrong token, endpoint shape untested. |
| 2026-09-06T20:48Z | GET (WebFetch) | https://api.ashbyhq.com/posting-api/job-board/ramp | 200 | JSON, top-level `jobs[]`, 7 postings. Ashby posting-api pattern confirmed. |
| 2026-09-06T20:48Z | GET (WebFetch) | https://vercel.recruitee.com/api/offers/ | 404 | Not a Recruitee tenant — wrong slug. |
| 2026-09-06T20:51Z | GET (WebFetch) | https://api.lever.co/v0/postings/leverdemo?mode=json | 200 | JSON array, 16 items; fields incl. `text`,`categories`,`hostedUrl`,`applyUrl`,`workplaceType`. Lever pattern confirmed. |
| 2026-09-06T20:51Z | GET (WebFetch) | https://recruitee.recruitee.com/api/offers/ | 404 | Not a Recruitee tenant — wrong slug. |
| 2026-09-06T20:51Z | GET (WebFetch) | https://apply.workable.com/api/v1/widget/accounts/nexmo?details=true | 200 | JSON, keys `name`/`description`/`jobs`; `jobs[]` empty (0) for this account. Widget pattern confirmed (endpoint serves JSON unauthenticated). |
| 2026-09-06T20:51Z | GET (WebFetch) | https://api.smartrecruiters.com/v1/companies/Bosch/postings | 200 | JSON, keys `offset`/`limit`/`totalFound`/`content`; totalFound 0 (this company id not exposing postings). Endpoint shape confirmed. |
| 2026-09-06T20:52Z | SEARCH | recruitee.com/api/offers public example company slug | ok | Found live example: vandebron.recruitee.com. |
| 2026-09-06T20:52Z | SEARCH | Personio jobs.personio.de/xml example company | ok | Confirmed pattern `{co}.jobs.personio.de/xml?language=en`, no auth. |
| 2026-09-06T20:52Z | SEARCH | Teamtailor public jobs XML/RSS feed pattern | ok | Confirmed per-company `{tenant}.teamtailor.com/jobs.rss`, free, no token. |
| 2026-09-06T20:53Z | GET (WebFetch) | https://vandebron.recruitee.com/api/offers/ | 200 | JSON, top-level `offers[]`, 5 offers. Recruitee careers-site API confirmed. |
| 2026-09-06T20:53Z | GET (WebFetch) | https://personio.jobs.personio.de/xml?language=en | 200 | XML, root `<workzag-jobs>`, 1 `<position>`. Personio XML feed confirmed. |
| 2026-09-06T20:53Z | GET (WebFetch) | https://career.teamtailor.com/jobs.rss | 200 | RSS 2.0, 16 items, `tt:` namespace fields (locations/department/role/division, remoteStatus). Teamtailor per-company RSS confirmed. |
| 2026-09-06T20:53Z | GET (WebFetch) | https://api.smartrecruiters.com/v1/companies/Visa/postings | 200 | JSON, totalFound 0 — Visa not exposing public postings. Need a customer with the feed enabled. |
| 2026-09-06T20:55Z | SEARCH | SmartRecruiters public postings working example company | ok | jobspipe: Bosch/Visa/McDonald's/Square/Atlassian listed as public; "no list of which customers do". |
| 2026-09-06T20:55Z | SEARCH | apply.workable.com widget accounts example company | ok | Slugs: `huggingface`, `flosum`. Endpoint = same one the embed widget uses, no auth. |
| 2026-09-06T20:56Z | GET (WebFetch) | https://api.smartrecruiters.com/v1/companies/Wolt/postings | 200 | JSON, totalFound 0. |
| 2026-09-06T20:56Z | GET (WebFetch) | https://apply.workable.com/api/v1/widget/accounts/huggingface?details=true | 200 | JSON, keys `name`/`description`/`jobs`; `jobs[]` = 6. Workable widget confirmed serving published jobs unauthenticated. |
| 2026-09-06T20:57Z | GET (WebFetch) | https://jobspipe.dev/sources/smartrecruiters | 200 | Confirms Bosch/Visa/McDonald's/Square/Atlassian expose public postings; rate-limited per IP. |
| 2026-09-06T20:57Z | GET (WebFetch) | https://api.smartrecruiters.com/v1/companies/Square/postings?limit=5 | 200 | JSON, totalFound 0 again — 4/4 known customers return empty to the fetch-service IP; endpoint envelope valid. Likely IP-filtered (RemoteOK/NoDesk pattern). |
| 2026-09-06T20:58Z | GET (WebFetch) | https://raw.githubusercontent.com/remote-es/remotes/master/README.md | 200 | Raw markdown, ~400+ companies, each row links to a careers page. E4 parse. |
| 2026-09-06T20:58Z | GET (WebFetch) | https://jennywanger.com/job-board/ | 200 | Page reads "The Product Ops Job Board Has Closed." — newsletter only, no listings, no feed. DEAD (X). |
| 2026-09-06T20:58Z | GET (WebFetch) | https://jobs.mindtheproduct.com/ | 308 | Permanent redirect → https://www.mindtheproduct.com/jobs/ |
| 2026-09-06T20:58Z | GET (WebFetch) | https://lennys-jobs.pallet.com/jobs | DNS ENOTFOUND | Host gone. |
| 2026-09-06T20:59Z | GET (WebFetch) | https://www.mindtheproduct.com/jobs/ | 200 | JS-rendered custom platform, "Load more roles" button, Builder.io images. No RSS/feed/sitemap. E5. |
| 2026-09-06T20:59Z | SEARCH | Lenny's job board current URL / Pallet move | ok | Migrated to standalone lennysjobs.com. |
| 2026-09-06T20:59Z | SEARCH | Pallet job board shutdown 2024 | ok | Pallet shut its job-board + talent-collective product 2024-04-27, pivoted to a search firm. "Pallet backend pattern" as a general scrape strategy is DEAD. |
| 2026-09-06T21:01Z | GET (WebFetch) | https://www.lennysjobs.com/ | 403 | Bot-blocked. Search: now "Lenny x TrueUp" collab, powered by TrueUp; not Pallet. |
| 2026-09-06T21:01Z | GET (WebFetch) | https://www.scrum.org/careers/job-board | 200 (empty) | No job board — /careers is Scrum.org's own hiring, currently empty. No public agile job board exists on scrum.org. |
| 2026-09-06T21:01Z | GET (WebFetch) | https://jobs.scrumalliance.org/ | DNS ENOTFOUND | Failed from probe IP; search confirms board live, canonical host scrumalliance.careerwebsite.com (YM Careers). |
| 2026-09-06T21:01Z | GET (WebFetch) | https://careers.agilealliance.org/ | 200 | ColdFusion (.cfm), server-rendered HTML, no RSS visible. E4 scrape. |
| 2026-09-06T21:02Z | SEARCH | Scrum Alliance AgileCareers 2025 status | ok | Live; platform = scrumalliance.careerwebsite.com (YM Careers / careerwebsite.com). |
| 2026-09-06T21:02Z | SEARCH | scrum.org job board | ok | Scrum.org has no job board; agileeducation.org/scrum-careers-jobs is the nearest tiny alternative. |
| 2026-09-06T21:02Z | SEARCH | lennysjobs.com platform | ok | Powered by TrueUp (Lenny x TrueUp). |
| 2026-09-06T21:03Z | GET (WebFetch) | https://scrumalliance.careerwebsite.com/jobseeker/search/results/?rss=1 | 200 | Returned HTML not RSS; `?rss=1` is not the feed param. Server-rendered, scrapeable. Needs exact RSS URL from site. |
| 2026-09-06T21:03Z | GET (WebFetch) | https://careers.pmi.org/ | DNS ENOTFOUND | Failed from probe IP. Needs external check. |
| 2026-09-06T21:03Z | GET (WebFetch) | https://4dayweek.io/remote-jobs | 200 | Server-rendered HTML job cards, ~7,497 jobs, no API/RSS/sitemap, no anti-bot. E4 scrape. |
| 2026-09-06T21:03Z | GET (WebFetch) | https://jobgether.com/ | 200 | Astro, server-rendered marketing + client-side app; no API/RSS; freemium match-score product. E4/E5 scrape, no feed. |
| 2026-09-06T21:04Z | GET (WebFetch) | https://dailyremote.com/remote-product-jobs | 200 | Server-rendered HTML + JS filtering; no RSS/API; login to apply. E4 scrape. |
| 2026-09-06T21:04Z | GET (WebFetch) | https://www.usebraintrust.com/job-boards/agile | 200 | Next.js marketing site; jobs live on app.usebraintrust.com. Needs API check. |
| 2026-09-06T21:04Z | GET (WebFetch) | https://www.remoterocketship.com/?page=1&sort=DateAdded&locations=Europe | 403 | Bot-blocked. Known: Next.js SPA, no API, partial paywall. E6 for automation. |
| 2026-09-06T21:04Z | GET (WebFetch) | https://dynamitejobs.com/remote-jobs/project-management | 200 | Server-rendered, no feed/API, partial login wall. E4 scrape. |
