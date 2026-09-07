# Chronological fetch log — BCN 500+ companies ATS feasibility check

Format: ISO timestamp · METHOD · URL · HTTP status / error · 1-line result

2026-09-06T20:50Z · GET · https://boards-api.greenhouse.io/v1/boards/glovo/jobs?content=true · 404 · not a Greenhouse board under token `glovo`
2026-09-06T20:50Z · GET · https://boards-api.greenhouse.io/v1/boards/travelperk/jobs · 404 · not `travelperk`
2026-09-06T20:50Z · GET · https://boards-api.greenhouse.io/v1/boards/typeform/jobs · 200 · valid Greenhouse board, meta.total=11 — token `typeform` CONFIRMED
2026-09-06T20:50Z · GET · https://boards-api.greenhouse.io/v1/boards/factorialhr/jobs · 404 · not `factorialhr`
2026-09-06T20:50Z · GET · https://boards-api.greenhouse.io/v1/boards/preply/jobs · 404 · not `preply`
2026-09-06T20:52Z · GET · https://boards-api.greenhouse.io/v1/boards/travelperk/jobs?content=true · 404 · repeated 404
2026-09-06T20:52Z · WEBFETCH · https://jobs.glovoapp.com/ · 302 -> careers.glovoapp.com · WordPress careers site, ATS not in HTML
2026-09-06T20:52Z · WEBFETCH · https://www.factorialhr.com/careers · 404 · wrong path
2026-09-06T20:52Z · WEBFETCH · https://preply.com/en/careers · 200 · careers portal, "no jobs match" empty state, ATS not in HTML
2026-09-06T20:54Z · WEBFETCH · https://careers.glovoapp.com/ · 200 · WordPress; no ATS signature in served HTML
2026-09-06T20:54Z · GET · https://boards.greenhouse.io/travelperk · 301 -> job-boards.greenhouse.io/travelperk
2026-09-06T20:54Z · GET · https://boards-api.greenhouse.io/v1/boards/wallapop/jobs · 200 · valid GH, meta.total=8, all Barcelona — token `wallapop` CONFIRMED (E1)
2026-09-06T20:54Z · GET · https://api.lever.co/v0/postings/newrelic?mode=json · 404 · not Lever `newrelic`
2026-09-06T20:55Z · GET · https://job-boards.greenhouse.io/travelperk · 404 · board gone (migrated)
2026-09-06T20:55Z · GET · https://boards-api.greenhouse.io/v1/boards/glovo/jobs · 404 · not GH `glovo` (migrated)
2026-09-06T20:55Z · SEARCH · "glovo jobs greenhouse.io board" · old boards.greenhouse.io/glovo deep link seen but stale
2026-09-06T20:55Z · SEARCH · "New Relic careers greenhouse myworkdayjobs" · job-boards.greenhouse.io/newrelic confirmed
2026-09-06T20:57Z · GET · https://boards-api.greenhouse.io/v1/boards/newrelic/jobs?content=true · 200 · valid GH, meta.total=10 — token `newrelic` CONFIRMED (E1)
2026-09-06T20:57Z · GET · https://boards-api.greenhouse.io/v1/boards/glovo/jobs?content=true · 404 · confirmed not GH
2026-09-06T20:58Z · GET · https://api.smartrecruiters.com/v1/companies/glovo/postings · 200 · valid SR JSON but totalFound=0 (wrong slug)
2026-09-06T20:58Z · WEBFETCH · https://careers.glovoapp.com/jobs/ · 200 · ATS not exposed in static HTML
2026-09-06T20:58Z · SEARCH · "Glovo jobs smartrecruiters" · Glovo roles live at jobs.smartrecruiters.com/DeliveryHero/... (Barcelona roles present)
2026-09-06T20:59Z · GET · https://api.smartrecruiters.com/v1/companies/DeliveryHero/postings?limit=10 · 200 · valid SR JSON, totalFound=983 — slug `DeliveryHero` CONFIRMED (E1, Glovo folded into Delivery Hero)
2026-09-06T21:00Z · GET · https://job-boards.greenhouse.io/travelperk/ · 404
2026-09-06T21:00Z · WEBFETCH · https://www.travelperk.com/careers/ · 301 -> www.perk.com/careers/ (rebrand)
2026-09-06T21:01Z · WEBFETCH · https://www.perk.com/careers/ · 200 · Ashby (ashby_jid params), "136 open roles"
2026-09-06T21:01Z · GET · https://api.ashbyhq.com/posting-api/job-board/travelperk · 404
2026-09-06T21:01Z · GET · https://api.ashbyhq.com/posting-api/job-board/perk · 200 · valid Ashby JSON, 5 jobs (Barcelona roles present) — slug `perk` CONFIRMED (E1); count lower than site
2026-09-06T21:03Z · GET · https://api.ashbyhq.com/posting-api/job-board/factorial · 404
2026-09-06T21:03Z · GET · https://boards-api.greenhouse.io/v1/boards/factorial/jobs · 404
2026-09-06T21:03Z · GET · https://api.smartrecruiters.com/v1/companies/Criteo/postings · 200 · totalFound=0 (wrong slug/case)
2026-09-06T21:03Z · GET · https://boards-api.greenhouse.io/v1/boards/preply/jobs · 404
2026-09-06T21:03Z · GET · https://boards-api.greenhouse.io/v1/boards/docplanner/jobs · 404
