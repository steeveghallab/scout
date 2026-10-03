# Backlog — bugs and features

One line per bug or feature, every line with the same fields:

| Field | Content |
|---|---|
| **Requirement** | The `requirements.md` section (`R<n>` or `§<n>`) or `architecture.md` it comes from, then how it must work |
| **Today** | What it does now (bug) or what is missing (feature) |
| **Proposed fix** | The change; adapted to the site and shown to the user before any change |
| **Expected behavior** | What the user sees when it works |
| **Test live** | Keyword or case, the test data it needs (keywords, places, languages, settings), expected result |
| **Unit test** | The pytest test that proves it, only when needed (`—` when none) |
| **Depends on** | Lines that must be `Done` first |
| **Status** | Open / Done |

Fix one line: `/fix-item <Issue>` (e.g. `/fix-item P042`). A new bug or feature: add a line with
every field filled.

Order: phase 1 (shared code) first; phase 5 (rate limits, limited sources) last.

## Phase 1 — shared fixes, in this order

Shared code first; S4's subtasks and S9 also change plugins. Each line can rely on the Done lines above it.

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 1 | S10 | shared (no plugin), `config/`: One personal file, `config/config.yaml`, holds profiles, keys and technical settings; 4 of its 5 technical settings (`timeouts.*`, `cache.*`) are read by nothing; each laptop has its own copy | Done |  |
| 2 | S7 | shared (no plugin): The timeouts in config.yaml (`timeouts.api_seconds`) are read by nothing; the code reads another key name | Done | S10 |
| 3 | S5 | shared (no plugin): Plugins stop at the page limit without saying so |  |  |
| 4 | S4 | shared (no plugin): Only one plugin asks for jobs since the last run; there is no one-month default for a first run |  |  |

### S4 subtasks — R7 dates since last run, one per plugin (54)

Each plugin reads the date from the S4 helper, uses it as its group allows, and marks its fetch complete only when it read every page. A date never throws away jobs already downloaded. They need S5: it tells a plugin when the page limit stopped it. adzuna, infojobs_api and remotive last (quota or cost). S4.0 (the shared code) comes first; S4 is `Done` only when S4.0 and the 54 plugin subtasks are `Done`.

- **A** exact date: send it. **B** any number of days: send the days. **C** fixed choices: the smallest that reaches the date.
- **D** no filter, list sortable newest first: stop paging at the first older job. **E** whole list / one page / one call per company: only mark complete.
- Evidence in brackets: live = checked on the site by the audit, docs = official docs, code = the plugin, to check = not verified (check live first).

<details>
<summary><b>0. Shared code, do first</b> (1)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.0 | S4.0 | shared (no plugin): No shared helper: `since_date` is a bare attribute, no first-run default, no way to turn the date into days or the site's fixed choices | Done |  |

</details>

<details>
<summary><b>A. Exact date</b> (2)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.A1 | P222 | smartrecruiters: Does not use the profile's last-run date |  | S5 |
| S4.A2 | P276 | working_nomads: Does not use the profile's last-run date |  | S5 |

</details>

<details>
<summary><b>B. Any number of days</b> (7)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.B1 | P003 | adzuna: Does not use the profile's last-run date |  | S5; do last (quota or cost) |
| S4.B2 | P112 | job_room_swiss: Does not use the profile's last-run date |  | S5 |
| S4.B3 | P095 | indeed_es: Does not use the profile's last-run date |  | S5 |
| S4.B4 | P102 | indeed_fr: Does not use the profile's last-run date |  | S5 |
| S4.B5 | P256 | usajobs: Does not use the profile's last-run date |  | S5 |
| S4.B6 | P166 | linkedin: Does not use the profile's last-run date |  | S5 |
| S4.B7 | P069 | glassdoor: Does not use the profile's last-run date |  | S5 |

</details>

<details>
<summary><b>C. Fixed choices only</b> (13)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.C1 | P289 | infojobs_api: Reads the last-run date its own way |  | S5; do last (quota or cost) |
| S4.C2 | P081 | hellowork: Does not use the profile's last-run date |  | S5 |
| S4.C3 | P043 | findwork: Does not use the profile's last-run date |  | S5 |
| S4.C4 | P149 | landing_jobs: Does not use the profile's last-run date |  | S5 |
| S4.C5 | P268 | weworkremotely: Does not use the profile's last-run date |  | S5 |
| S4.C6 | P196 | reed: Does not use the profile's last-run date |  | S5 |
| S4.C7 | P243 | tecnoempleo: Does not use the profile's last-run date |  | S5 |
| S4.C8 | P232 | talent_com_fr: Does not use the profile's last-run date |  | S5 |
| S4.C9 | P013 | apec_fr: Does not use the profile's last-run date |  | S5 |
| S4.C10 | P055 | france_travail: Does not use the profile's last-run date |  | S5 |
| S4.C11 | P270 | workable: Does not use the profile's last-run date |  | S5 |
| S4.C12 | P129 | jobs_ch: Does not use the profile's last-run date |  | S5 |
| S4.C13 | P139 | jobup_ch: Does not use the profile's last-run date |  | S5 |

</details>

<details>
<summary><b>D. No filter, list sortable newest first: stop paging at the date</b> (14)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.D1 | P279 | arbeitnow: Does not use the profile's last-run date |  | S5 |
| S4.D2 | P281 | careerjet: Does not use the profile's last-run date |  | S5 |
| S4.D3 | P285 | fourday_week: Does not use the profile's last-run date |  | S5 |
| S4.D4 | P309 | themuse: Does not use the profile's last-run date |  | S5 |
| S4.D5 | P288 | himalayas: Does not use the profile's last-run date |  | S5 |
| S4.D6 | P283 | dailyremote: Does not use the profile's last-run date |  | S5 |
| S4.D7 | P299 | pagepersonnel_fr: Does not use the profile's last-run date |  | S5 |
| S4.D8 | P290 | jobfluent: Does not use the profile's last-run date |  | S5 |
| S4.D9 | P286 | germantechjobs_de: Does not use the profile's last-run date |  | S5 |
| S4.D10 | P284 | dynamite_jobs: Does not use the profile's last-run date |  | S5 |
| S4.D11 | P295 | lennys_jobs: Does not use the profile's last-run date |  | S5 |
| S4.D12 | P303 | remote_es_list: Does not use the profile's last-run date |  | S5 |
| S4.D13 | P278 | ageelink: Does not use the profile's last-run date |  | S5 |
| S4.D14 | P310 | wellfound: Does not use the profile's last-run date |  | S5 |

</details>

<details>
<summary><b>E. Whole list, one page or one call per company: mark complete only</b> (18)</summary>

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| S4.E1 | P280 | ashby: Never marks its fetch complete |  | S5 |
| S4.E2 | P287 | greenhouse: Never marks its fetch complete |  | S5 |
| S4.E3 | P296 | lever: Never marks its fetch complete |  | S5 |
| S4.E4 | P301 | personio: Never marks its fetch complete |  | S5 |
| S4.E5 | P302 | recruitee: Never marks its fetch complete |  | S5 |
| S4.E6 | P308 | teamtailor: Never marks its fetch complete |  | S5 |
| S4.E7 | P297 | manfred: Never marks its fetch complete |  | S5 |
| S4.E8 | P306 | remotive: Never marks its fetch complete |  | S5; do last (quota or cost) |
| S4.E9 | P292 | jobicy: Never marks its fetch complete |  | S5 |
| S4.E10 | P305 | remoteok: Never marks its fetch complete |  | S5 |
| S4.E11 | P307 | swissdevjobs_ch: Never marks its fetch complete |  | S5 |
| S4.E12 | P294 | kairosds: Never marks its fetch complete |  | S5 |
| S4.E13 | P300 | paradigma_digital: Never marks its fetch complete |  | S5 |
| S4.E14 | P298 | nodesk: Never marks its fetch complete |  | S5 |
| S4.E15 | P304 | remotefr: Never marks its fetch complete |  | S5 |
| S4.E16 | P293 | jobspresso: Never marks its fetch complete |  | S5 |
| S4.E17 | P291 | jobgether: Never marks its fetch complete |  | S5 |
| S4.E18 | P282 | collective_work: Never marks its fetch complete |  | S5 |

</details>

### Then the other shared fixes

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| F5 | F5 | base.py (keep filter), profile: Places near a city are a list typed by hand (`nearby_locations`); a town not on the list is dropped |  |  |
| 5 | S1 | shared (no plugin): Hybrid jobs are kept anywhere for a profile without `nearby_locations` (e.g. Swiss hybrid jobs for SG) |  | F5 |
| 6 | S3 | shared (no plugin): Remote jobs limited to other countries are kept: ~2,000 for SG ("US only", "Canada"…) |  | F5 |
| 7 | S2 | shared (no plugin): The profile's languages are never used: SG keeps 231 German ads, colombiana 433 English ads |  |  |
| 8 | S6 | shared (no plugin): SUSPECT means "0 jobs kept", not "0 jobs received"; the "may be broken" counter described in the docs does not exist |  | S4 |
| 9 | S9 | shared + plugins: Some waits are written in the code, so `config/settings.yaml` never changes them: `browser.py` (page 15 s `fetch_rendered` default, 8 s network idle in `fetch_rendered`, 5 s consent `_CONSENT_WAIT_MS`); 15 s in `manfred.py` `fetch`; `infojobs_api.py` 15 s (`_apify_usage`) and 90 s Apify run `_ACTOR_TIMEOUT`; 25 s in the `fetch` of `collective_work.py`, `wellfound.py`, `lennys_jobs.py`, `germantechjobs_de.py`, `pagepersonnel_fr.py` (+ 2 s pause) and `swissdevjobs_ch.py`; 30 s in `dynamite_jobs.py` `_search_credentials` | Open | S10 |
| 10 | S11 | shared (no plugin): The keep filter keeps every remote job without looking at the profile (`BaseSource._matches_profile`: a remote job is kept first) | Done | D76 |

## Phase 2 — colombiana: plugin-only fixes

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 10 | P241 | tecnoempleo: Does not use the profile's keywords | To be retested |  |
| 11 | P201 | remote_es_list: Does not use the profile's keywords | To be retested |  |
| 12 | P092 | indeed_es: Does not use the profile's keywords | To be retested |  |
| 13 | P093 | indeed_es: Does not use the profile's places | To be retested |  |
| 14 | P024 | careerjet: Does not use the profile's places |  | S3 |
| 15 | P117 | jobfluent: Does not use the profile's places | Done |  |
| 16 | P094 | indeed_es: Caps the results of the profile's searches |  |  |
| 17 | P242 | tecnoempleo: Does not read every page of the profile's searches |  |  |
| 18 | P202 | remote_es_list: Does not read every page of the profile's searches |  |  |
| 19 | P245 | tecnoempleo: Hides errors: the profile gets fewer jobs without being told |  |  |
| 20 | P203 | remote_es_list: Hides errors: the profile gets fewer jobs without being told |  |  |
| 21 | P025 | careerjet: Hides errors: the profile gets fewer jobs without being told |  |  |
| 22 | P119 | jobfluent: Hides errors: the profile gets fewer jobs without being told |  |  |
| 23 | P171 | manfred: Hides errors: the profile gets fewer jobs without being told |  |  |
| 24 | P185 | paradigma_digital: Hides errors: the profile gets fewer jobs without being told |  |  |

## Phase 3 — colombiana: fixes that use the shared code

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 25 | P118 | jobfluent: Does not decide by the profile's work mode and country |  | S1/S3 |
| 26 | P144 | kairosds: Does not decide by the profile's work mode and country |  | S1/S3 |
| 27 | P247 | tecnoempleo: Uses its own copy instead of the shared code |  | S1–S5 |
| 28 | P205 | remote_es_list: Uses its own copy instead of the shared code |  | S1–S5 |
| 29 | P098 | indeed_es: Uses its own copy instead of the shared code |  | S1–S5 |
| 30 | P026 | careerjet: Uses its own copy instead of the shared code |  | S1–S5 |
| 31 | P121 | jobfluent: Uses its own copy instead of the shared code |  | S1–S5 |
| 32 | P173 | manfred: Uses its own copy instead of the shared code |  | S1–S5 |
| 33 | P187 | paradigma_digital: Uses its own copy instead of the shared code |  | S1–S5 |
| 34 | P146 | kairosds: Uses its own copy instead of the shared code |  | S1–S5 |

## Phase 4 — other plugins, fewest fixes first

Plugins sorted by number of fixes (rate limit excluded), all fixes of one plugin together.

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 35 | P096 | indeed_es (1 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 36 | P244 | tecnoempleo (1 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 37 | P318 | jobgether (1 fixes): Does not read every page of the profile's searches |  |  |
| 38 | P022 | ashby (2 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 39 | P021 | ashby (2 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 40 | P039 | dynamite_jobs (2 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 41 | P038 | dynamite_jobs (2 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 42 | P122 | jobgether (2 fixes): Does not use the profile's keywords |  |  |
| 43 | P123 | jobgether (2 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 44 | P193 | recruitee (2 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 45 | P192 | recruitee (2 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 46 | P227 | swissdevjobs_ch (2 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 47 | P229 | swissdevjobs_ch (2 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 48 | P008 | ageelink (3 fixes): Does not read every page of the profile's searches |  |  |
| 49 | P009 | ageelink (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 50 | P011 | ageelink (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 51 | P076 | greenhouse (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 52 | P075 | greenhouse (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 53 | P078 | greenhouse (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 54 | P160 | lever (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 55 | P159 | lever (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 56 | P162 | lever (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 57 | P174 | nodesk (3 fixes): Does not use the profile's keywords |  |  |
| 58 | P175 | nodesk (3 fixes): Does not read every page of the profile's searches |  |  |
| 59 | P176 | nodesk (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 60 | P189 | personio (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 61 | P188 | personio (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 62 | P191 | personio (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 63 | P206 | remotefr (3 fixes): Does not use the profile's keywords |  |  |
| 64 | P207 | remotefr (3 fixes): Does not read every page of the profile's searches |  |  |
| 65 | P208 | remotefr (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 66 | P210 | remoteok (3 fixes): Does not use the profile's keywords |  |  |
| 67 | P211 | remoteok (3 fixes): Does not read every page of the profile's searches |  |  |
| 68 | P212 | remoteok (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 69 | P238 | teamtailor (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 70 | P237 | teamtailor (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 71 | P240 | teamtailor (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 72 | P272 | workable (2 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 73 | P271 | workable (2 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 74 | P012 | apec_fr (3 fixes): Does not read every page of the profile's searches |  |  |
| 75 | P015 | apec_fr (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 76 | P014 | apec_fr (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 77 | P017 | arbeitnow (4 fixes): Does not use the profile's keywords |  |  |
| 78 | P018 | arbeitnow (4 fixes): Does not read every page of the profile's searches |  |  |
| 79 | P020 | arbeitnow (4 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 80 | P019 | arbeitnow (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 81 | P027 | collective_work (4 fixes): Does not use the profile's keywords |  |  |
| 82 | P028 | collective_work (4 fixes): Does not read every page of the profile's searches |  |  |
| 83 | P029 | collective_work (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 84 | P031 | collective_work (4 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 85 | P048 | fourday_week (4 fixes): Does not use the profile's keywords |  |  |
| 86 | P049 | fourday_week (4 fixes): Does not read every page of the profile's searches |  |  |
| 87 | P051 | fourday_week (4 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 88 | P050 | fourday_week (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 89 | P125 | jobicy (4 fixes): Does not use the profile's keywords |  |  |
| 90 | P126 | jobicy (4 fixes): Caps the results of the profile's searches |  |  |
| 91 | P128 | jobicy (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 92 | P127 | jobicy (4 fixes): The site ignores what the plugin asks for the profile |  |  |
| 93 | P131 | jobs_ch (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 94 | P130 | jobs_ch (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 95 | P133 | jobs_ch (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 96 | P134 | jobspresso (4 fixes): Does not use the profile's keywords |  |  |
| 97 | P135 | jobspresso (4 fixes): Does not read every page of the profile's searches |  |  |
| 98 | P136 | jobspresso (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 99 | P138 | jobspresso (4 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 100 | P141 | jobup_ch (3 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 101 | P140 | jobup_ch (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 102 | P143 | jobup_ch (3 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 103 | P154 | lennys_jobs (4 fixes): Does not use the profile's keywords |  |  |
| 104 | P155 | lennys_jobs (4 fixes): Does not read every page of the profile's searches |  |  |
| 105 | P156 | lennys_jobs (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 106 | P158 | lennys_jobs (4 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 107 | P261 | wellfound (4 fixes): Does not use the profile's keywords |  |  |
| 108 | P262 | wellfound (4 fixes): Does not use the profile's places |  |  |
| 109 | P264 | wellfound (4 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 110 | P263 | wellfound (4 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 111 | P266 | weworkremotely (3 fixes): Does not use the profile's keywords |  |  |
| 112 | P267 | weworkremotely (3 fixes): Does not read every page of the profile's searches |  |  |
| 113 | P269 | weworkremotely (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 114 | P274 | working_nomads (3 fixes): Does not use the profile's keywords |  |  |
| 115 | P275 | working_nomads (3 fixes): Does not read every page of the profile's searches |  |  |
| 116 | P277 | working_nomads (3 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 117 | P032 | dailyremote (5 fixes): Does not use the profile's keywords |  |  |
| 118 | P033 | dailyremote (5 fixes): Does not read every page of the profile's searches |  |  |
| 119 | P035 | dailyremote (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 120 | P034 | dailyremote (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 121 | P037 | dailyremote (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 122 | P060 | germantechjobs_de (5 fixes): Does not use the profile's keywords |  |  |
| 123 | P061 | germantechjobs_de (5 fixes): Does not read every page of the profile's searches |  |  |
| 124 | P063 | germantechjobs_de (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 125 | P065 | germantechjobs_de (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 126 | P062 | germantechjobs_de (5 fixes): The site ignores what the plugin asks for the profile |  |  |
| 127 | P086 | himalayas (5 fixes): Does not use the profile's keywords |  |  |
| 128 | P088 | himalayas (5 fixes): Caps the results of the profile's searches |  |  |
| 129 | P087 | himalayas (5 fixes): Does not read every page of the profile's searches |  |  |
| 130 | P090 | himalayas (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 131 | P089 | himalayas (5 fixes): The site ignores what the plugin asks for the profile |  |  |
| 132 | P213 | remotive (5 fixes): Does not use the profile's keywords |  |  |
| 133 | P215 | remotive (5 fixes): Caps the results of the profile's searches |  |  |
| 134 | P214 | remotive (5 fixes): Does not read every page of the profile's searches |  |  |
| 135 | P217 | remotive (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 136 | P216 | remotive (5 fixes): The site ignores what the plugin asks for the profile |  |  |
| 137 | P248 | themuse (5 fixes): Does not use the profile's keywords |  |  |
| 138 | P249 | themuse (5 fixes): Does not read every page of the profile's searches |  |  |
| 139 | P251 | themuse (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 140 | P250 | themuse (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 141 | P253 | themuse (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 142 | P041 | findwork (5 fixes): Does not use the profile's keywords |  |  |
| 143 | P042 | findwork (5 fixes): Does not read every page of the profile's searches |  |  |
| 144 | P045 | findwork (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 145 | P044 | findwork (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 146 | P047 | findwork (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 147 | P053 | france_travail (5 fixes): Does not use the profile's keywords |  |  |
| 148 | P054 | france_travail (5 fixes): Does not read every page of the profile's searches |  |  |
| 149 | P057 | france_travail (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 150 | P056 | france_travail (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 151 | P059 | france_travail (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 152 | P079 | hellowork (5 fixes): Does not use the profile's keywords |  |  |
| 153 | P080 | hellowork (5 fixes): Does not read every page of the profile's searches |  |  |
| 154 | P083 | hellowork (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 155 | P082 | hellowork (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 156 | P085 | hellowork (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 157 | P099 | indeed_fr (5 fixes): Does not use the profile's keywords |  |  |
| 158 | P100 | indeed_fr (5 fixes): Does not use the profile's places |  |  |
| 159 | P101 | indeed_fr (5 fixes): Caps the results of the profile's searches |  |  |
| 160 | P103 | indeed_fr (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 161 | P105 | indeed_fr (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 162 | P147 | landing_jobs (5 fixes): Does not use the profile's keywords |  |  |
| 163 | P148 | landing_jobs (5 fixes): Does not read every page of the profile's searches |  |  |
| 164 | P151 | landing_jobs (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 165 | P153 | landing_jobs (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 166 | P150 | landing_jobs (5 fixes): The site ignores what the plugin asks for the profile |  |  |
| 167 | P178 | pagepersonnel_fr (6 fixes): Does not use the profile's keywords |  |  |
| 168 | P179 | pagepersonnel_fr (6 fixes): Does not use the profile's places |  |  |
| 169 | P180 | pagepersonnel_fr (6 fixes): Does not read every page of the profile's searches |  |  |
| 170 | P182 | pagepersonnel_fr (6 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 171 | P181 | pagepersonnel_fr (6 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 172 | P184 | pagepersonnel_fr (6 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 173 | P194 | reed (5 fixes): Does not use the profile's keywords |  |  |
| 174 | P195 | reed (5 fixes): Does not read every page of the profile's searches |  |  |
| 175 | P198 | reed (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 176 | P197 | reed (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 177 | P200 | reed (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 178 | P230 | talent_com_fr (5 fixes): Does not use the profile's places |  |  |
| 179 | P231 | talent_com_fr (5 fixes): Does not read every page of the profile's searches |  |  |
| 180 | P234 | talent_com_fr (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 181 | P233 | talent_com_fr (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 182 | P236 | talent_com_fr (5 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 183 | P254 | usajobs (5 fixes): Does not use the profile's keywords |  |  |
| 184 | P255 | usajobs (5 fixes): Does not read every page of the profile's searches |  |  |
| 185 | P259 | usajobs (5 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 186 | P258 | usajobs (5 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 187 | P257 | usajobs (5 fixes): The site ignores what the plugin asks for the profile |  |  |
| 188 | P109 | job_room_swiss (6 fixes): Does not use the profile's keywords |  |  |
| 189 | P111 | job_room_swiss (6 fixes): Does not read every page of the profile's searches |  |  |
| 190 | P114 | job_room_swiss (6 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 191 | P113 | job_room_swiss (6 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 192 | P116 | job_room_swiss (6 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 193 | P110 | job_room_swiss (6 fixes): Filters the contract type itself |  |  |
| 194 | P163 | linkedin (6 fixes): Does not use the profile's keywords |  |  |
| 195 | P164 | linkedin (6 fixes): Does not use the profile's places |  |  |
| 196 | P165 | linkedin (6 fixes): Does not read every page of the profile's searches |  |  |
| 197 | P168 | linkedin (6 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 198 | P170 | linkedin (6 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 199 | P167 | linkedin (6 fixes): The site ignores what the plugin asks for the profile |  |  |
| 200 | P219 | smartrecruiters (6 fixes): Does not use the profile's keywords |  |  |
| 201 | P221 | smartrecruiters (6 fixes): Caps the results of the profile's searches |  |  |
| 202 | P220 | smartrecruiters (6 fixes): Does not read every page of the profile's searches |  |  |
| 203 | P224 | smartrecruiters (6 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 204 | P223 | smartrecruiters (6 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 205 | P226 | smartrecruiters (6 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 206 | P066 | glassdoor (7 fixes): Does not use the profile's keywords |  |  |
| 207 | P067 | glassdoor (7 fixes): Does not use the profile's places |  |  |
| 208 | P068 | glassdoor (7 fixes): Does not read every page of the profile's searches |  |  |
| 209 | P072 | glassdoor (7 fixes): Hides errors: the profile gets fewer jobs without being told |  |  |
| 210 | P071 | glassdoor (7 fixes): Does not decide by the profile's work mode and country |  | S1/S3 |
| 211 | P074 | glassdoor (7 fixes): Uses its own copy instead of the shared code |  | S1–S5 |
| 212 | P070 | glassdoor (7 fixes): The site ignores what the plugin asks for the profile |  |  |

## Phase 5 — rate limits and limited sources (at the end)

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 213 | S8 | shared (no plugin): There is no list of site rate limits; each plugin sets its own wait or none |  |  |
| 214 | P097 | indeed_es: Does not respect the site's rate limit |  | S8 |
| 215 | P120 | jobfluent: Does not respect the site's rate limit |  | S8 |
| 216 | P145 | kairosds: Does not respect the site's rate limit |  | S8 |
| 217 | P172 | manfred: Does not respect the site's rate limit |  | S8 |
| 218 | P186 | paradigma_digital: Does not respect the site's rate limit |  | S8 |
| 219 | P204 | remote_es_list: Does not respect the site's rate limit |  | S8 |
| 220 | P246 | tecnoempleo: Does not respect the site's rate limit |  | S8 |
| 221 | P010 | ageelink: Does not respect the site's rate limit |  | S8 |
| 222 | P016 | apec_fr: Does not respect the site's rate limit |  | S8 |
| 223 | P023 | ashby: Does not respect the site's rate limit |  | S8 |
| 224 | P030 | collective_work: Does not respect the site's rate limit |  | S8 |
| 225 | P036 | dailyremote: Does not respect the site's rate limit |  | S8 |
| 226 | P040 | dynamite_jobs: Does not respect the site's rate limit |  | S8 |
| 227 | P046 | findwork: Does not respect the site's rate limit |  | S8 |
| 228 | P052 | fourday_week: Does not respect the site's rate limit |  | S8 |
| 229 | P058 | france_travail: Does not respect the site's rate limit |  | S8 |
| 230 | P064 | germantechjobs_de: Does not respect the site's rate limit |  | S8 |
| 231 | P073 | glassdoor: Does not respect the site's rate limit |  | S8 |
| 232 | P077 | greenhouse: Does not respect the site's rate limit |  | S8 |
| 233 | P084 | hellowork: Does not respect the site's rate limit |  | S8 |
| 234 | P091 | himalayas: Does not respect the site's rate limit |  | S8 |
| 235 | P104 | indeed_fr: Does not respect the site's rate limit |  | S8 |
| 236 | P115 | job_room_swiss: Does not respect the site's rate limit |  | S8 |
| 237 | P124 | jobgether: Does not respect the site's rate limit |  | S8 |
| 238 | P132 | jobs_ch: Does not respect the site's rate limit |  | S8 |
| 239 | P137 | jobspresso: Does not respect the site's rate limit |  | S8 |
| 240 | P142 | jobup_ch: Does not respect the site's rate limit |  | S8 |
| 241 | P152 | landing_jobs: Does not respect the site's rate limit |  | S8 |
| 242 | P157 | lennys_jobs: Does not respect the site's rate limit |  | S8 |
| 243 | P161 | lever: Does not respect the site's rate limit |  | S8 |
| 244 | P169 | linkedin: Does not respect the site's rate limit |  | S8 |
| 245 | P177 | nodesk: Does not respect the site's rate limit |  | S8 |
| 246 | P183 | pagepersonnel_fr: Does not respect the site's rate limit |  | S8 |
| 247 | P190 | personio: Does not respect the site's rate limit |  | S8 |
| 248 | P199 | reed: Does not respect the site's rate limit |  | S8 |
| 249 | P209 | remotefr: Does not respect the site's rate limit |  | S8 |
| 250 | P218 | remotive: Does not respect the site's rate limit |  | S8 |
| 251 | P225 | smartrecruiters: Does not respect the site's rate limit |  | S8 |
| 252 | P228 | swissdevjobs_ch: Does not respect the site's rate limit |  | S8 |
| 253 | P235 | talent_com_fr: Does not respect the site's rate limit |  | S8 |
| 254 | P239 | teamtailor: Does not respect the site's rate limit |  | S8 |
| 255 | P252 | themuse: Does not respect the site's rate limit |  | S8 |
| 256 | P260 | usajobs: Does not respect the site's rate limit |  | S8 |
| 257 | P265 | wellfound: Does not respect the site's rate limit |  | S8 |
| 258 | P273 | workable: Does not respect the site's rate limit |  | S8 |
| 259 | L1 | adzuna: Adzuna: only 5 keywords × 5 countries × 2 pages per run; the monthly quota allows ~80 calls a day, shared by every profile |  |  |
| 260 | L2 | infojobs_api: Apify (InfoJobs): only 3 keywords; spend per job not measured reliably |  |  |
| 261 | P001 | adzuna: Does not use the profile's places |  |  |
| 262 | P002 | adzuna: Does not read every page of the profile's searches |  |  |
| 263 | P004 | adzuna: Does not decide by the profile's work mode and country |  | S1/S3 |
| 264 | P005 | adzuna: Hides errors: the profile gets fewer jobs without being told |  |  |
| 265 | P007 | adzuna: Uses its own copy instead of the shared code |  | S1–S5 |
| 266 | P106 | infojobs_api: Does not use the profile's places |  |  |
| 267 | P107 | infojobs_api: Hides errors: the profile gets fewer jobs without being told |  |  |
| 268 | P108 | infojobs_api: Uses its own copy instead of the shared code |  | S1–S5 |
| 269 | P006 | adzuna: Does not respect the site's rate limit |  | S8 |

## Checks to run

Not yet known to be bugs: each line is a live check; a failed check becomes a bug line.

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| 270 | P311 | adzuna: Not checked | Open |  |
| 271 | P312 | indeed_es: Not checked | Open |  |
| 272 | P313 | indeed_es: Not checked | Open |  |
| 273 | P314 | indeed_fr: Not checked | Open |  |
| 274 | P315 | indeed_fr: Not checked | Open |  |
| 275 | P316 | infojobs_api: Not checked | Open |  |
| 276 | P317 | jobgether: Not checked | Done |  |

## Features

| # | ID | Title | Status | Depends on |
|---|---|---|---|---|
| F1 | F1 | linkedin, glassdoor, google_jobs + other JobSpy boards: `linkedin.py` (own scraper) brings 0 jobs; no Google Jobs source; `glassdoor.py` is a plain scraper |  | S3 |
| F2 | F2 | consolidate_jobs, db, viewer: No first/last-seen dates; `last_seen_at` in the database is the build time |  |  |
| F3 | F3 | base.py + plugins with detail pages: `_fetch_description` reuses saved descriptions and `run()` loads detail pages only for kept jobs; no per-source count of pages fetched vs reused |  |  |
| F4 | F4 | daily.py, GitHub Actions: Manual runs only |  |  |
| F6 | F6 | run_jobs.py, every plugin, `docs/requirements.md`: Every source runs for every profile (or the profile's `sources` list) |  |  |
