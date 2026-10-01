# Issues found by the audit — tracker

One row per issue. A plugin issue = one requirement failed by one plugin (for any profile). Set `Status` to `Done` when the fix passed its live test. Source: `docs/source-audit-report.md`.

**Totals:** 33 shared issues (common code, config, docs) + 277 plugin issues = **310**. Plus 7 checks still UNKNOWN (not counted as issues).

## Shared issues (Parts A–G)

| ID | Part | Issue | Fixed by | Status |
|---|---|---|---|---|
| G01 | A1 | Work mode in every profile | S1/S2 | |
| G02 | A1 | Languages in every profile | S1/S2 | |
| G03 | A1 | Search settings held elsewhere | S1/S2 | |
| G04 | A2 | `config.example.yaml` ↔ `config/CLAUDE.md` | S7 | |
| G05 | A3 | Country of residence worked out | S3 | |
| G06 | A3 | Region table (EU, EMEA, Schengen) | S3 | |
| G07 | B1 | Keyword order / slices outside plugins | L1 | |
| G08 | B2 | Missing: keywords helper | S4/S5 | |
| G09 | B2 | Missing: locations / work-mode search helper | S4/S5 | |
| G10 | B2 | Missing: since-date helper + first-run window | S4/S5 | |
| G11 | B2 | Missing: rate-limit helper | S4/S5 | |
| G12 | B2 | Missing: pagination helper with page-limit reporting | S4/S5 | |
| G13 | B2 | Missing: country/region + remote-restriction + language keep rules | S4/S5 | |
| G14 | B3 | Global keys holding search values | L1/plugins | |
| G15 | D2 | One list of site rate limits, used by runner and plugins | S5 | |
| G16 | D3 | `since_date` used | S4 | |
| G17 | D3 | First run: one month back | S4 | |
| G18 | D4 | SUSPECT means "0 records on an OK answer" | S6 | |
| G19 | D4 | Consecutive-SUSPECT counter ("⚠ may be broken") | S6 | |
| G20 | D4 | Page limit reached / partial fetch reported | S6 | |
| G21 | D5 | Never partial/empty cached as complete | S5 | |
| G22 | E1 | Place + work mode match | S1 | |
| G23 | E1 | Substring match on "Remote" | S1 | |
| G24 | E2 | Language drop per section 3 | S2 | |
| G25 | E3 | Remote restricted to other countries | S3 | |
| G26 | G1 | Root `CLAUDE.md` "Silent-breakage … persisted consecutive-SUSPECT counter prints ⚠ after 3 runs"; same in `src/discovery/CLAUDE.md:139–142` | docs, with the fix | |
| G27 | G1 | `src/discovery/CLAUDE.md:19` `MIN_EXPECTED_RESULTS` "fewer → SUSPECT" | docs, with the fix | |
| G28 | G1 | `src/discovery/CLAUDE.md:143–144` status line `OK: N new / OK: 0 new / SUSPECT: 0 records / FAIL / SKIPPED` | docs, with the fix | |
| G29 | G1 | Root + `src/discovery/CLAUDE.md:136` "Timeouts … from config, never hardcoded" | docs, with the fix | |
| G30 | G1 | `src/discovery/CLAUDE.md:43` "fetch() saves … always, even on partial results" vs `:151` "never partial" | docs, with the fix | |
| G31 | G1 | Root "Keep filter: discard unless remote / location / nearby" | docs, with the fix | |
| G32 | G1 | `work_mode.py:8` "Used by jobup_ch, jobs_ch, indeed_es, indeed_fr"; `config/CLAUDE.md:31` same 4 | docs, with the fix | |
| G33 | G1 | `config/config.example.yaml:32` "languages: Language codes to search in" | docs, with the fix | |

## Plugin issues

| ID | Plugin | Requirement | Profiles | When | Status |
|---|---|---|---|---|---|
| P001 | adzuna | R2 Location | all that run it | plugin chat | |
| P002 | adzuna | R5 Pages | all that run it | plugin chat | |
| P003 | adzuna | R7 Dates since last run | all that run it | after S4 | |
| P004 | adzuna | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P005 | adzuna | R10 Errors reported | all that run it | plugin chat | |
| P006 | adzuna | R11 Rate limit | all that run it | after S8 | |
| P007 | adzuna | R13 Built like the others | all that run it | after S1–S5 | |
| P008 | ageelink | R5 Pages | all that run it | plugin chat | |
| P009 | ageelink | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P010 | ageelink | R11 Rate limit | all that run it | after S8 | |
| P011 | ageelink | R13 Built like the others | all that run it | after S1–S5 | |
| P012 | apec_fr | R5 Pages | all that run it | plugin chat | |
| P013 | apec_fr | R7 Dates since last run | all that run it | after S4 | |
| P014 | apec_fr | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P015 | apec_fr | R10 Errors reported | all that run it | plugin chat | |
| P016 | apec_fr | R11 Rate limit | all that run it | after S8 | |
| P017 | arbeitnow | R1 Keywords | all that run it | plugin chat | |
| P018 | arbeitnow | R5 Pages | all that run it | plugin chat | |
| P019 | arbeitnow | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P020 | arbeitnow | R10 Errors reported | all that run it | plugin chat | |
| P021 | ashby | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P022 | ashby | R10 Errors reported | all that run it | plugin chat | |
| P023 | ashby | R11 Rate limit | all that run it | after S8 | |
| P024 | careerjet | R2 Location | all that run it | plugin chat | |
| P025 | careerjet | R10 Errors reported | all that run it | plugin chat | |
| P026 | careerjet | R13 Built like the others | all that run it | after S1–S5 | |
| P027 | collective_work | R1 Keywords | all that run it | plugin chat | |
| P028 | collective_work | R5 Pages | all that run it | plugin chat | |
| P029 | collective_work | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P030 | collective_work | R11 Rate limit | all that run it | after S8 | |
| P031 | collective_work | R13 Built like the others | all that run it | after S1–S5 | |
| P032 | dailyremote | R1 Keywords | all that run it | plugin chat | |
| P033 | dailyremote | R5 Pages | all that run it | plugin chat | |
| P034 | dailyremote | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P035 | dailyremote | R10 Errors reported | all that run it | plugin chat | |
| P036 | dailyremote | R11 Rate limit | all that run it | after S8 | |
| P037 | dailyremote | R13 Built like the others | all that run it | after S1–S5 | |
| P038 | dynamite_jobs | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P039 | dynamite_jobs | R10 Errors reported | all that run it | plugin chat | |
| P040 | dynamite_jobs | R11 Rate limit | all that run it | after S8 | |
| P041 | findwork | R1 Keywords | SG | plugin chat | |
| P042 | findwork | R5 Pages | all that run it | plugin chat | |
| P043 | findwork | R7 Dates since last run | all that run it | after S4 | |
| P044 | findwork | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P045 | findwork | R10 Errors reported | all that run it | plugin chat | |
| P046 | findwork | R11 Rate limit | all that run it | after S8 | |
| P047 | findwork | R13 Built like the others | all that run it | after S1–S5 | |
| P048 | fourday_week | R1 Keywords | all that run it | plugin chat | |
| P049 | fourday_week | R5 Pages | all that run it | plugin chat | |
| P050 | fourday_week | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P051 | fourday_week | R10 Errors reported | all that run it | plugin chat | |
| P052 | fourday_week | R11 Rate limit | all that run it | after S8 | |
| P053 | france_travail | R1 Keywords | SG | plugin chat | |
| P054 | france_travail | R5 Pages | all that run it | plugin chat | |
| P055 | france_travail | R7 Dates since last run | all that run it | after S4 | |
| P056 | france_travail | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P057 | france_travail | R10 Errors reported | all that run it | plugin chat | |
| P058 | france_travail | R11 Rate limit | all that run it | after S8 | |
| P059 | france_travail | R13 Built like the others | all that run it | after S1–S5 | |
| P060 | germantechjobs_de | R1 Keywords | all that run it | plugin chat | |
| P061 | germantechjobs_de | R5 Pages | all that run it | plugin chat | |
| P062 | germantechjobs_de | R8 Site obeys the request | all that run it | plugin chat | |
| P063 | germantechjobs_de | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P064 | germantechjobs_de | R11 Rate limit | all that run it | after S8 | |
| P065 | germantechjobs_de | R13 Built like the others | all that run it | after S1–S5 | |
| P066 | glassdoor | R1 Keywords | all that run it | plugin chat | |
| P067 | glassdoor | R2 Location | all that run it | plugin chat | |
| P068 | glassdoor | R5 Pages | all that run it | plugin chat | |
| P069 | glassdoor | R7 Dates since last run | all that run it | after S4 | |
| P070 | glassdoor | R8 Site obeys the request | all that run it | plugin chat | |
| P071 | glassdoor | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P072 | glassdoor | R10 Errors reported | all that run it | plugin chat | |
| P073 | glassdoor | R11 Rate limit | all that run it | after S8 | |
| P074 | glassdoor | R13 Built like the others | all that run it | after S1–S5 | |
| P075 | greenhouse | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P076 | greenhouse | R10 Errors reported | all that run it | plugin chat | |
| P077 | greenhouse | R11 Rate limit | all that run it | after S8 | |
| P078 | greenhouse | R13 Built like the others | all that run it | after S1–S5 | |
| P079 | hellowork | R1 Keywords | all that run it | plugin chat | |
| P080 | hellowork | R5 Pages | all that run it | plugin chat | |
| P081 | hellowork | R7 Dates since last run | all that run it | after S4 | |
| P082 | hellowork | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P083 | hellowork | R10 Errors reported | all that run it | plugin chat | |
| P084 | hellowork | R11 Rate limit | all that run it | after S8 | |
| P085 | hellowork | R13 Built like the others | all that run it | after S1–S5 | |
| P086 | himalayas | R1 Keywords | all that run it | plugin chat | |
| P087 | himalayas | R5 Pages | all that run it | plugin chat | |
| P088 | himalayas | R6 Result cap | all that run it | plugin chat | |
| P089 | himalayas | R8 Site obeys the request | all that run it | plugin chat | |
| P090 | himalayas | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P091 | himalayas | R11 Rate limit | all that run it | after S8 | |
| P092 | indeed_es | R1 Keywords | SG, colombiana, SGTest | plugin chat | Done |
| P093 | indeed_es | R2 Location | all that run it | plugin chat | Done |
| P094 | indeed_es | R6 Result cap | all that run it | plugin chat | |
| P095 | indeed_es | R7 Dates since last run | all that run it | after S4 | |
| P096 | indeed_es | R9 Work setup / keep decision | SG, colombiana_test, SGManager, SGTest | after S1/S3 | |
| P097 | indeed_es | R11 Rate limit | all that run it | after S8 | |
| P098 | indeed_es | R13 Built like the others | all that run it | after S1–S5 | |
| P099 | indeed_fr | R1 Keywords | SG, SGTest | plugin chat | |
| P100 | indeed_fr | R2 Location | all that run it | plugin chat | |
| P101 | indeed_fr | R6 Result cap | all that run it | plugin chat | |
| P102 | indeed_fr | R7 Dates since last run | all that run it | after S4 | |
| P103 | indeed_fr | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P104 | indeed_fr | R11 Rate limit | all that run it | after S8 | |
| P105 | indeed_fr | R13 Built like the others | all that run it | after S1–S5 | |
| P106 | infojobs_api | R2 Location | all that run it | plugin chat | |
| P107 | infojobs_api | R10 Errors reported | all that run it | plugin chat | |
| P108 | infojobs_api | R13 Built like the others | all that run it | after S1–S5 | |
| P109 | job_room_swiss | R1 Keywords | SG | plugin chat | |
| P110 | job_room_swiss | R4 Contract type | all that run it | plugin chat | |
| P111 | job_room_swiss | R5 Pages | all that run it | plugin chat | |
| P112 | job_room_swiss | R7 Dates since last run | all that run it | after S4 | |
| P113 | job_room_swiss | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P114 | job_room_swiss | R10 Errors reported | all that run it | plugin chat | |
| P115 | job_room_swiss | R11 Rate limit | all that run it | after S8 | |
| P116 | job_room_swiss | R13 Built like the others | all that run it | after S1–S5 | |
| P117 | jobfluent | R2 Location | all that run it | plugin chat | |
| P118 | jobfluent | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P119 | jobfluent | R10 Errors reported | all that run it | plugin chat | |
| P120 | jobfluent | R11 Rate limit | all that run it | after S8 | |
| P121 | jobfluent | R13 Built like the others | all that run it | after S1–S5 | |
| P122 | jobgether | R1 Keywords | all that run it | plugin chat | |
| P123 | jobgether | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P124 | jobgether | R11 Rate limit | all that run it | after S8 | |
| P125 | jobicy | R1 Keywords | all that run it | plugin chat | |
| P126 | jobicy | R6 Result cap | all that run it | plugin chat | |
| P127 | jobicy | R8 Site obeys the request | all that run it | plugin chat | |
| P128 | jobicy | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P129 | jobs_ch | R7 Dates since last run | all that run it | after S4 | |
| P130 | jobs_ch | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P131 | jobs_ch | R10 Errors reported | all that run it | plugin chat | |
| P132 | jobs_ch | R11 Rate limit | all that run it | after S8 | |
| P133 | jobs_ch | R13 Built like the others | all that run it | after S1–S5 | |
| P134 | jobspresso | R1 Keywords | all that run it | plugin chat | |
| P135 | jobspresso | R5 Pages | all that run it | plugin chat | |
| P136 | jobspresso | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P137 | jobspresso | R11 Rate limit | all that run it | after S8 | |
| P138 | jobspresso | R13 Built like the others | all that run it | after S1–S5 | |
| P139 | jobup_ch | R7 Dates since last run | all that run it | after S4 | |
| P140 | jobup_ch | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P141 | jobup_ch | R10 Errors reported | all that run it | plugin chat | |
| P142 | jobup_ch | R11 Rate limit | all that run it | after S8 | |
| P143 | jobup_ch | R13 Built like the others | all that run it | after S1–S5 | |
| P144 | kairosds | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P145 | kairosds | R11 Rate limit | all that run it | after S8 | |
| P146 | kairosds | R13 Built like the others | all that run it | after S1–S5 | |
| P147 | landing_jobs | R1 Keywords | all that run it | plugin chat | |
| P148 | landing_jobs | R5 Pages | all that run it | plugin chat | |
| P149 | landing_jobs | R7 Dates since last run | all that run it | after S4 | |
| P150 | landing_jobs | R8 Site obeys the request | all that run it | plugin chat | |
| P151 | landing_jobs | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P152 | landing_jobs | R11 Rate limit | all that run it | after S8 | |
| P153 | landing_jobs | R13 Built like the others | all that run it | after S1–S5 | |
| P154 | lennys_jobs | R1 Keywords | all that run it | plugin chat | |
| P155 | lennys_jobs | R5 Pages | all that run it | plugin chat | |
| P156 | lennys_jobs | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P157 | lennys_jobs | R11 Rate limit | all that run it | after S8 | |
| P158 | lennys_jobs | R13 Built like the others | all that run it | after S1–S5 | |
| P159 | lever | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P160 | lever | R10 Errors reported | all that run it | plugin chat | |
| P161 | lever | R11 Rate limit | all that run it | after S8 | |
| P162 | lever | R13 Built like the others | all that run it | after S1–S5 | |
| P163 | linkedin | R1 Keywords | all that run it | plugin chat | |
| P164 | linkedin | R2 Location | all that run it | plugin chat | |
| P165 | linkedin | R5 Pages | all that run it | plugin chat | |
| P166 | linkedin | R7 Dates since last run | all that run it | after S4 | |
| P167 | linkedin | R8 Site obeys the request | all that run it | plugin chat | |
| P168 | linkedin | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P169 | linkedin | R11 Rate limit | all that run it | after S8 | |
| P170 | linkedin | R13 Built like the others | all that run it | after S1–S5 | |
| P171 | manfred | R10 Errors reported | all that run it | plugin chat | |
| P172 | manfred | R11 Rate limit | all that run it | after S8 | |
| P173 | manfred | R13 Built like the others | all that run it | after S1–S5 | |
| P174 | nodesk | R1 Keywords | all that run it | plugin chat | |
| P175 | nodesk | R5 Pages | all that run it | plugin chat | |
| P176 | nodesk | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P177 | nodesk | R11 Rate limit | all that run it | after S8 | |
| P178 | pagepersonnel_fr | R1 Keywords | all that run it | plugin chat | |
| P179 | pagepersonnel_fr | R2 Location | all that run it | plugin chat | |
| P180 | pagepersonnel_fr | R5 Pages | all that run it | plugin chat | |
| P181 | pagepersonnel_fr | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P182 | pagepersonnel_fr | R10 Errors reported | all that run it | plugin chat | |
| P183 | pagepersonnel_fr | R11 Rate limit | all that run it | after S8 | |
| P184 | pagepersonnel_fr | R13 Built like the others | all that run it | after S1–S5 | |
| P185 | paradigma_digital | R10 Errors reported | all that run it | plugin chat | |
| P186 | paradigma_digital | R11 Rate limit | all that run it | after S8 | |
| P187 | paradigma_digital | R13 Built like the others | all that run it | after S1–S5 | |
| P188 | personio | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P189 | personio | R10 Errors reported | all that run it | plugin chat | |
| P190 | personio | R11 Rate limit | all that run it | after S8 | |
| P191 | personio | R13 Built like the others | all that run it | after S1–S5 | |
| P192 | recruitee | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P193 | recruitee | R10 Errors reported | all that run it | plugin chat | |
| P194 | reed | R1 Keywords | SG | plugin chat | |
| P195 | reed | R5 Pages | all that run it | plugin chat | |
| P196 | reed | R7 Dates since last run | all that run it | after S4 | |
| P197 | reed | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P198 | reed | R10 Errors reported | all that run it | plugin chat | |
| P199 | reed | R11 Rate limit | all that run it | after S8 | |
| P200 | reed | R13 Built like the others | all that run it | after S1–S5 | |
| P201 | remote_es_list | R1 Keywords | all that run it | plugin chat | Done |
| P202 | remote_es_list | R5 Pages | all that run it | plugin chat | |
| P203 | remote_es_list | R10 Errors reported | all that run it | plugin chat | |
| P204 | remote_es_list | R11 Rate limit | all that run it | after S8 | |
| P205 | remote_es_list | R13 Built like the others | all that run it | after S1–S5 | |
| P206 | remotefr | R1 Keywords | all that run it | plugin chat | |
| P207 | remotefr | R5 Pages | all that run it | plugin chat | |
| P208 | remotefr | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P209 | remotefr | R11 Rate limit | all that run it | after S8 | |
| P210 | remoteok | R1 Keywords | all that run it | plugin chat | |
| P211 | remoteok | R5 Pages | all that run it | plugin chat | |
| P212 | remoteok | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P213 | remotive | R1 Keywords | all that run it | plugin chat | |
| P214 | remotive | R5 Pages | all that run it | plugin chat | |
| P215 | remotive | R6 Result cap | all that run it | plugin chat | |
| P216 | remotive | R8 Site obeys the request | all that run it | plugin chat | |
| P217 | remotive | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P218 | remotive | R11 Rate limit | all that run it | after S8 | |
| P219 | smartrecruiters | R1 Keywords | all that run it | plugin chat | |
| P220 | smartrecruiters | R5 Pages | all that run it | plugin chat | |
| P221 | smartrecruiters | R6 Result cap | all that run it | plugin chat | |
| P222 | smartrecruiters | R7 Dates since last run | all that run it | after S4 | |
| P223 | smartrecruiters | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P224 | smartrecruiters | R10 Errors reported | all that run it | plugin chat | |
| P225 | smartrecruiters | R11 Rate limit | all that run it | after S8 | |
| P226 | smartrecruiters | R13 Built like the others | all that run it | after S1–S5 | |
| P227 | swissdevjobs_ch | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P228 | swissdevjobs_ch | R11 Rate limit | all that run it | after S8 | |
| P229 | swissdevjobs_ch | R13 Built like the others | all that run it | after S1–S5 | |
| P230 | talent_com_fr | R2 Location | all that run it | plugin chat | |
| P231 | talent_com_fr | R5 Pages | all that run it | plugin chat | |
| P232 | talent_com_fr | R7 Dates since last run | all that run it | after S4 | |
| P233 | talent_com_fr | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P234 | talent_com_fr | R10 Errors reported | all that run it | plugin chat | |
| P235 | talent_com_fr | R11 Rate limit | all that run it | after S8 | |
| P236 | talent_com_fr | R13 Built like the others | all that run it | after S1–S5 | |
| P237 | teamtailor | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P238 | teamtailor | R10 Errors reported | all that run it | plugin chat | |
| P239 | teamtailor | R11 Rate limit | all that run it | after S8 | |
| P240 | teamtailor | R13 Built like the others | all that run it | after S1–S5 | |
| P241 | tecnoempleo | R1 Keywords | all that run it | plugin chat | Done |
| P242 | tecnoempleo | R5 Pages | all that run it | plugin chat | |
| P243 | tecnoempleo | R7 Dates since last run | all that run it | after S4 | |
| P244 | tecnoempleo | R9 Work setup / keep decision | SG, colombiana_test, SGManager, SGTest | after S1/S3 | |
| P245 | tecnoempleo | R10 Errors reported | all that run it | plugin chat | |
| P246 | tecnoempleo | R11 Rate limit | all that run it | after S8 | |
| P247 | tecnoempleo | R13 Built like the others | all that run it | after S1–S5 | |
| P248 | themuse | R1 Keywords | all that run it | plugin chat | |
| P249 | themuse | R5 Pages | all that run it | plugin chat | |
| P250 | themuse | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P251 | themuse | R10 Errors reported | all that run it | plugin chat | |
| P252 | themuse | R11 Rate limit | all that run it | after S8 | |
| P253 | themuse | R13 Built like the others | all that run it | after S1–S5 | |
| P254 | usajobs | R1 Keywords | all that run it | plugin chat | |
| P255 | usajobs | R5 Pages | all that run it | plugin chat | |
| P256 | usajobs | R7 Dates since last run | all that run it | after S4 | |
| P257 | usajobs | R8 Site obeys the request | all that run it | plugin chat | |
| P258 | usajobs | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P259 | usajobs | R10 Errors reported | all that run it | plugin chat | |
| P260 | usajobs | R11 Rate limit | all that run it | after S8 | |
| P261 | wellfound | R1 Keywords | all that run it | plugin chat | |
| P262 | wellfound | R2 Location | all that run it | plugin chat | |
| P263 | wellfound | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P264 | wellfound | R10 Errors reported | all that run it | plugin chat | |
| P265 | wellfound | R11 Rate limit | all that run it | after S8 | |
| P266 | weworkremotely | R1 Keywords | all that run it | plugin chat | |
| P267 | weworkremotely | R5 Pages | all that run it | plugin chat | |
| P268 | weworkremotely | R7 Dates since last run | all that run it | after S4 | |
| P269 | weworkremotely | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P270 | workable | R7 Dates since last run | all that run it | after S4 | |
| P271 | workable | R9 Work setup / keep decision | all that run it | after S1/S3 | |
| P272 | workable | R10 Errors reported | all that run it | plugin chat | |
| P273 | workable | R11 Rate limit | all that run it | after S8 | |
| P274 | working_nomads | R1 Keywords | all that run it | plugin chat | |
| P275 | working_nomads | R5 Pages | all that run it | plugin chat | |
| P276 | working_nomads | R7 Dates since last run | all that run it | after S4 | |
| P277 | working_nomads | R9 Work setup / keep decision | all that run it | after S1/S3 | |

## Still UNKNOWN (checks to run, not issues yet)

| Plugin | Requirement | Profiles |
|---|---|---|
| adzuna | R8 Site obeys the request | SG, colombiana_test, SGManager, SGTest |
| indeed_es | R5 Pages | SG, colombiana, colombiana_test, SGManager, SGTest |
| indeed_es | R8 Site obeys the request | SG, colombiana, colombiana_test, SGManager, SGTest |
| indeed_fr | R5 Pages | SG, colombiana_test, SGManager, SGTest |
| indeed_fr | R8 Site obeys the request | SG, colombiana_test, SGManager, SGTest |
| infojobs_api | R8 Site obeys the request | SG, colombiana, colombiana_test, SGManager, SGTest |
| jobgether | R5 Pages | SG, colombiana_test, SGManager, SGTest |
