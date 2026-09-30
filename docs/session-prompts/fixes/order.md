# Fix order — one chat per line

Open a **new chat** for each line and paste its command. Do the lines top to bottom. Mark the line's issue `Done` in `issues.md` when finished (the chat does it).

Rate limits (R11 issues, S8) and the limited sources (adzuna, infojobs_api: L1, L2) are done **at the end** (phase 5).

## Phase 1 — colombiana: plugin-only fixes

| # | Issue | Plugin | Bug | Command |
|---|---|---|---|---|
| 1 | P241 | tecnoempleo | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P241` |
| 2 | P201 | remote_es_list | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P201` |
| 3 | P092 | indeed_es | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P092` |
| 4 | P093 | indeed_es | R2 Location | `run docs/session-prompts/fixes/plugin-fix.md for P093` |
| 5 | P024 | careerjet | R2 Location | `run docs/session-prompts/fixes/plugin-fix.md for P024` |
| 6 | P117 | jobfluent | R2 Location | `run docs/session-prompts/fixes/plugin-fix.md for P117` |
| 7 | P094 | indeed_es | R6 Result cap | `run docs/session-prompts/fixes/plugin-fix.md for P094` |
| 8 | P242 | tecnoempleo | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P242` |
| 9 | P202 | remote_es_list | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P202` |
| 10 | P245 | tecnoempleo | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P245` |
| 11 | P203 | remote_es_list | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P203` |
| 12 | P025 | careerjet | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P025` |
| 13 | P119 | jobfluent | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P119` |
| 14 | P171 | manfred | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P171` |
| 15 | P185 | paradigma_digital | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P185` |

## Phase 2 — shared fixes colombiana needs

Changes the common code only, no plugin file.

| # | Issue | Plugin | Bug | Command |
|---|---|---|---|---|
| 16 | S4 | — | Shared "since last run" date helper (first run: one month) | `run docs/session-prompts/fixes/shared.md item S4` |
| 17 | S1 | — | Work-mode setting; hybrid kept only in the profile's places | `run docs/session-prompts/fixes/shared.md item S1` |
| 18 | S3 | — | Remote jobs limited to other countries dropped | `run docs/session-prompts/fixes/shared.md item S3` |
| 19 | S2 | — | Language keep rule (colombiana keeps 433 English ads) | `run docs/session-prompts/fixes/shared.md item S2` |
| 20 | S5 | — | Shared page loop that reports "page limit reached" | `run docs/session-prompts/fixes/shared.md item S5` |

## Phase 3 — colombiana: fixes that needed the shared code

| # | Issue | Plugin | Bug | Command |
|---|---|---|---|---|
| 21 | P243 | tecnoempleo | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P243` |
| 22 | P095 | indeed_es | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P095` |
| 23 | P118 | jobfluent | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P118` |
| 24 | P144 | kairosds | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P144` |
| 25 | P247 | tecnoempleo | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P247` |
| 26 | P205 | remote_es_list | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P205` |
| 27 | P098 | indeed_es | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P098` |
| 28 | P026 | careerjet | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P026` |
| 29 | P121 | jobfluent | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P121` |
| 30 | P173 | manfred | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P173` |
| 31 | P187 | paradigma_digital | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P187` |
| 32 | P146 | kairosds | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P146` |

## Phase 4a — other shared fixes

| # | Issue | Plugin | Bug | Command |
|---|---|---|---|---|
| 33 | S6 | — | SUSPECT = 0 raw records; raw count in the run status | `run docs/session-prompts/fixes/shared.md item S6` |
| 34 | S7 | — | Timeouts read from the real config key | `run docs/session-prompts/fixes/shared.md item S7` |

## Phase 4b — other plugins, fewest fixes first

Plugins sorted by number of fixes (rate limit excluded), all fixes of one plugin together.

| # | Issue | Plugin | Bug | Command |
|---|---|---|---|---|
| 35 | P096 | indeed_es (1 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P096` |
| 36 | P244 | tecnoempleo (1 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P244` |
| 37 | P022 | ashby (2 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P022` |
| 38 | P021 | ashby (2 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P021` |
| 39 | P039 | dynamite_jobs (2 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P039` |
| 40 | P038 | dynamite_jobs (2 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P038` |
| 41 | P122 | jobgether (2 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P122` |
| 42 | P123 | jobgether (2 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P123` |
| 43 | P193 | recruitee (2 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P193` |
| 44 | P192 | recruitee (2 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P192` |
| 45 | P227 | swissdevjobs_ch (2 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P227` |
| 46 | P229 | swissdevjobs_ch (2 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P229` |
| 47 | P008 | ageelink (3 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P008` |
| 48 | P009 | ageelink (3 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P009` |
| 49 | P011 | ageelink (3 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P011` |
| 50 | P076 | greenhouse (3 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P076` |
| 51 | P075 | greenhouse (3 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P075` |
| 52 | P078 | greenhouse (3 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P078` |
| 53 | P160 | lever (3 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P160` |
| 54 | P159 | lever (3 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P159` |
| 55 | P162 | lever (3 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P162` |
| 56 | P174 | nodesk (3 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P174` |
| 57 | P175 | nodesk (3 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P175` |
| 58 | P176 | nodesk (3 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P176` |
| 59 | P189 | personio (3 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P189` |
| 60 | P188 | personio (3 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P188` |
| 61 | P191 | personio (3 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P191` |
| 62 | P206 | remotefr (3 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P206` |
| 63 | P207 | remotefr (3 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P207` |
| 64 | P208 | remotefr (3 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P208` |
| 65 | P210 | remoteok (3 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P210` |
| 66 | P211 | remoteok (3 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P211` |
| 67 | P212 | remoteok (3 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P212` |
| 68 | P238 | teamtailor (3 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P238` |
| 69 | P237 | teamtailor (3 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P237` |
| 70 | P240 | teamtailor (3 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P240` |
| 71 | P272 | workable (3 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P272` |
| 72 | P270 | workable (3 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P270` |
| 73 | P271 | workable (3 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P271` |
| 74 | P012 | apec_fr (4 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P012` |
| 75 | P015 | apec_fr (4 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P015` |
| 76 | P013 | apec_fr (4 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P013` |
| 77 | P014 | apec_fr (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P014` |
| 78 | P017 | arbeitnow (4 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P017` |
| 79 | P018 | arbeitnow (4 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P018` |
| 80 | P020 | arbeitnow (4 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P020` |
| 81 | P019 | arbeitnow (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P019` |
| 82 | P027 | collective_work (4 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P027` |
| 83 | P028 | collective_work (4 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P028` |
| 84 | P029 | collective_work (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P029` |
| 85 | P031 | collective_work (4 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P031` |
| 86 | P048 | fourday_week (4 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P048` |
| 87 | P049 | fourday_week (4 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P049` |
| 88 | P051 | fourday_week (4 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P051` |
| 89 | P050 | fourday_week (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P050` |
| 90 | P125 | jobicy (4 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P125` |
| 91 | P126 | jobicy (4 fixes) | R6 Result cap | `run docs/session-prompts/fixes/plugin-fix.md for P126` |
| 92 | P128 | jobicy (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P128` |
| 93 | P127 | jobicy (4 fixes) | R8 Site obeys the request | `run docs/session-prompts/fixes/plugin-fix.md for P127` |
| 94 | P131 | jobs_ch (4 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P131` |
| 95 | P129 | jobs_ch (4 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P129` |
| 96 | P130 | jobs_ch (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P130` |
| 97 | P133 | jobs_ch (4 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P133` |
| 98 | P134 | jobspresso (4 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P134` |
| 99 | P135 | jobspresso (4 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P135` |
| 100 | P136 | jobspresso (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P136` |
| 101 | P138 | jobspresso (4 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P138` |
| 102 | P141 | jobup_ch (4 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P141` |
| 103 | P139 | jobup_ch (4 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P139` |
| 104 | P140 | jobup_ch (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P140` |
| 105 | P143 | jobup_ch (4 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P143` |
| 106 | P154 | lennys_jobs (4 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P154` |
| 107 | P155 | lennys_jobs (4 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P155` |
| 108 | P156 | lennys_jobs (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P156` |
| 109 | P158 | lennys_jobs (4 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P158` |
| 110 | P261 | wellfound (4 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P261` |
| 111 | P262 | wellfound (4 fixes) | R2 Location | `run docs/session-prompts/fixes/plugin-fix.md for P262` |
| 112 | P264 | wellfound (4 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P264` |
| 113 | P263 | wellfound (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P263` |
| 114 | P266 | weworkremotely (4 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P266` |
| 115 | P267 | weworkremotely (4 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P267` |
| 116 | P268 | weworkremotely (4 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P268` |
| 117 | P269 | weworkremotely (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P269` |
| 118 | P274 | working_nomads (4 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P274` |
| 119 | P275 | working_nomads (4 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P275` |
| 120 | P276 | working_nomads (4 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P276` |
| 121 | P277 | working_nomads (4 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P277` |
| 122 | P032 | dailyremote (5 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P032` |
| 123 | P033 | dailyremote (5 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P033` |
| 124 | P035 | dailyremote (5 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P035` |
| 125 | P034 | dailyremote (5 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P034` |
| 126 | P037 | dailyremote (5 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P037` |
| 127 | P060 | germantechjobs_de (5 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P060` |
| 128 | P061 | germantechjobs_de (5 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P061` |
| 129 | P063 | germantechjobs_de (5 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P063` |
| 130 | P065 | germantechjobs_de (5 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P065` |
| 131 | P062 | germantechjobs_de (5 fixes) | R8 Site obeys the request | `run docs/session-prompts/fixes/plugin-fix.md for P062` |
| 132 | P086 | himalayas (5 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P086` |
| 133 | P088 | himalayas (5 fixes) | R6 Result cap | `run docs/session-prompts/fixes/plugin-fix.md for P088` |
| 134 | P087 | himalayas (5 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P087` |
| 135 | P090 | himalayas (5 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P090` |
| 136 | P089 | himalayas (5 fixes) | R8 Site obeys the request | `run docs/session-prompts/fixes/plugin-fix.md for P089` |
| 137 | P213 | remotive (5 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P213` |
| 138 | P215 | remotive (5 fixes) | R6 Result cap | `run docs/session-prompts/fixes/plugin-fix.md for P215` |
| 139 | P214 | remotive (5 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P214` |
| 140 | P217 | remotive (5 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P217` |
| 141 | P216 | remotive (5 fixes) | R8 Site obeys the request | `run docs/session-prompts/fixes/plugin-fix.md for P216` |
| 142 | P248 | themuse (5 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P248` |
| 143 | P249 | themuse (5 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P249` |
| 144 | P251 | themuse (5 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P251` |
| 145 | P250 | themuse (5 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P250` |
| 146 | P253 | themuse (5 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P253` |
| 147 | P041 | findwork (6 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P041` |
| 148 | P042 | findwork (6 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P042` |
| 149 | P045 | findwork (6 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P045` |
| 150 | P043 | findwork (6 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P043` |
| 151 | P044 | findwork (6 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P044` |
| 152 | P047 | findwork (6 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P047` |
| 153 | P053 | france_travail (6 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P053` |
| 154 | P054 | france_travail (6 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P054` |
| 155 | P057 | france_travail (6 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P057` |
| 156 | P055 | france_travail (6 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P055` |
| 157 | P056 | france_travail (6 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P056` |
| 158 | P059 | france_travail (6 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P059` |
| 159 | P079 | hellowork (6 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P079` |
| 160 | P080 | hellowork (6 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P080` |
| 161 | P083 | hellowork (6 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P083` |
| 162 | P081 | hellowork (6 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P081` |
| 163 | P082 | hellowork (6 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P082` |
| 164 | P085 | hellowork (6 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P085` |
| 165 | P099 | indeed_fr (6 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P099` |
| 166 | P100 | indeed_fr (6 fixes) | R2 Location | `run docs/session-prompts/fixes/plugin-fix.md for P100` |
| 167 | P101 | indeed_fr (6 fixes) | R6 Result cap | `run docs/session-prompts/fixes/plugin-fix.md for P101` |
| 168 | P102 | indeed_fr (6 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P102` |
| 169 | P103 | indeed_fr (6 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P103` |
| 170 | P105 | indeed_fr (6 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P105` |
| 171 | P147 | landing_jobs (6 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P147` |
| 172 | P148 | landing_jobs (6 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P148` |
| 173 | P149 | landing_jobs (6 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P149` |
| 174 | P151 | landing_jobs (6 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P151` |
| 175 | P153 | landing_jobs (6 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P153` |
| 176 | P150 | landing_jobs (6 fixes) | R8 Site obeys the request | `run docs/session-prompts/fixes/plugin-fix.md for P150` |
| 177 | P178 | pagepersonnel_fr (6 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P178` |
| 178 | P179 | pagepersonnel_fr (6 fixes) | R2 Location | `run docs/session-prompts/fixes/plugin-fix.md for P179` |
| 179 | P180 | pagepersonnel_fr (6 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P180` |
| 180 | P182 | pagepersonnel_fr (6 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P182` |
| 181 | P181 | pagepersonnel_fr (6 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P181` |
| 182 | P184 | pagepersonnel_fr (6 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P184` |
| 183 | P194 | reed (6 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P194` |
| 184 | P195 | reed (6 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P195` |
| 185 | P198 | reed (6 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P198` |
| 186 | P196 | reed (6 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P196` |
| 187 | P197 | reed (6 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P197` |
| 188 | P200 | reed (6 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P200` |
| 189 | P230 | talent_com_fr (6 fixes) | R2 Location | `run docs/session-prompts/fixes/plugin-fix.md for P230` |
| 190 | P231 | talent_com_fr (6 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P231` |
| 191 | P234 | talent_com_fr (6 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P234` |
| 192 | P232 | talent_com_fr (6 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P232` |
| 193 | P233 | talent_com_fr (6 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P233` |
| 194 | P236 | talent_com_fr (6 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P236` |
| 195 | P254 | usajobs (6 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P254` |
| 196 | P255 | usajobs (6 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P255` |
| 197 | P259 | usajobs (6 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P259` |
| 198 | P256 | usajobs (6 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P256` |
| 199 | P258 | usajobs (6 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P258` |
| 200 | P257 | usajobs (6 fixes) | R8 Site obeys the request | `run docs/session-prompts/fixes/plugin-fix.md for P257` |
| 201 | P109 | job_room_swiss (7 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P109` |
| 202 | P111 | job_room_swiss (7 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P111` |
| 203 | P114 | job_room_swiss (7 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P114` |
| 204 | P112 | job_room_swiss (7 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P112` |
| 205 | P113 | job_room_swiss (7 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P113` |
| 206 | P116 | job_room_swiss (7 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P116` |
| 207 | P110 | job_room_swiss (7 fixes) | R4 Contract type | `run docs/session-prompts/fixes/plugin-fix.md for P110` |
| 208 | P163 | linkedin (7 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P163` |
| 209 | P164 | linkedin (7 fixes) | R2 Location | `run docs/session-prompts/fixes/plugin-fix.md for P164` |
| 210 | P165 | linkedin (7 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P165` |
| 211 | P166 | linkedin (7 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P166` |
| 212 | P168 | linkedin (7 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P168` |
| 213 | P170 | linkedin (7 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P170` |
| 214 | P167 | linkedin (7 fixes) | R8 Site obeys the request | `run docs/session-prompts/fixes/plugin-fix.md for P167` |
| 215 | P219 | smartrecruiters (7 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P219` |
| 216 | P221 | smartrecruiters (7 fixes) | R6 Result cap | `run docs/session-prompts/fixes/plugin-fix.md for P221` |
| 217 | P220 | smartrecruiters (7 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P220` |
| 218 | P224 | smartrecruiters (7 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P224` |
| 219 | P222 | smartrecruiters (7 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P222` |
| 220 | P223 | smartrecruiters (7 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P223` |
| 221 | P226 | smartrecruiters (7 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P226` |
| 222 | P066 | glassdoor (8 fixes) | R1 Keywords | `run docs/session-prompts/fixes/plugin-fix.md for P066` |
| 223 | P067 | glassdoor (8 fixes) | R2 Location | `run docs/session-prompts/fixes/plugin-fix.md for P067` |
| 224 | P068 | glassdoor (8 fixes) | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P068` |
| 225 | P072 | glassdoor (8 fixes) | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P072` |
| 226 | P069 | glassdoor (8 fixes) | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P069` |
| 227 | P071 | glassdoor (8 fixes) | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P071` |
| 228 | P074 | glassdoor (8 fixes) | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P074` |
| 229 | P070 | glassdoor (8 fixes) | R8 Site obeys the request | `run docs/session-prompts/fixes/plugin-fix.md for P070` |

## Phase 5 — rate limits and limited sources (at the end)

| # | Issue | Plugin | Bug | Command |
|---|---|---|---|---|
| 230 | S8 | — | One shared list of site rate limits | `run docs/session-prompts/fixes/shared.md item S8` |
| 231 | P097 | indeed_es | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P097` |
| 232 | P120 | jobfluent | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P120` |
| 233 | P145 | kairosds | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P145` |
| 234 | P172 | manfred | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P172` |
| 235 | P186 | paradigma_digital | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P186` |
| 236 | P204 | remote_es_list | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P204` |
| 237 | P246 | tecnoempleo | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P246` |
| 238 | P010 | ageelink | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P010` |
| 239 | P016 | apec_fr | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P016` |
| 240 | P023 | ashby | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P023` |
| 241 | P030 | collective_work | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P030` |
| 242 | P036 | dailyremote | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P036` |
| 243 | P040 | dynamite_jobs | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P040` |
| 244 | P046 | findwork | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P046` |
| 245 | P052 | fourday_week | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P052` |
| 246 | P058 | france_travail | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P058` |
| 247 | P064 | germantechjobs_de | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P064` |
| 248 | P073 | glassdoor | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P073` |
| 249 | P077 | greenhouse | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P077` |
| 250 | P084 | hellowork | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P084` |
| 251 | P091 | himalayas | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P091` |
| 252 | P104 | indeed_fr | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P104` |
| 253 | P115 | job_room_swiss | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P115` |
| 254 | P124 | jobgether | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P124` |
| 255 | P132 | jobs_ch | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P132` |
| 256 | P137 | jobspresso | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P137` |
| 257 | P142 | jobup_ch | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P142` |
| 258 | P152 | landing_jobs | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P152` |
| 259 | P157 | lennys_jobs | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P157` |
| 260 | P161 | lever | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P161` |
| 261 | P169 | linkedin | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P169` |
| 262 | P177 | nodesk | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P177` |
| 263 | P183 | pagepersonnel_fr | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P183` |
| 264 | P190 | personio | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P190` |
| 265 | P199 | reed | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P199` |
| 266 | P209 | remotefr | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P209` |
| 267 | P218 | remotive | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P218` |
| 268 | P225 | smartrecruiters | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P225` |
| 269 | P228 | swissdevjobs_ch | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P228` |
| 270 | P235 | talent_com_fr | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P235` |
| 271 | P239 | teamtailor | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P239` |
| 272 | P252 | themuse | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P252` |
| 273 | P260 | usajobs | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P260` |
| 274 | P265 | wellfound | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P265` |
| 275 | P273 | workable | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P273` |
| 276 | L1 | adzuna | Keyword rotation + daily budget | `run docs/session-prompts/fixes/shared.md item L1` |
| 277 | L2 | infojobs_api | Apify budget | `run docs/session-prompts/fixes/shared.md item L2` |
| 278 | P001 | adzuna | R2 Location | `run docs/session-prompts/fixes/plugin-fix.md for P001` |
| 279 | P002 | adzuna | R5 Pages | `run docs/session-prompts/fixes/plugin-fix.md for P002` |
| 280 | P003 | adzuna | R7 Dates since last run | `run docs/session-prompts/fixes/plugin-fix.md for P003` |
| 281 | P004 | adzuna | R9 Work setup / keep decision | `run docs/session-prompts/fixes/plugin-fix.md for P004` |
| 282 | P005 | adzuna | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P005` |
| 283 | P007 | adzuna | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P007` |
| 284 | P106 | infojobs_api | R2 Location | `run docs/session-prompts/fixes/plugin-fix.md for P106` |
| 285 | P107 | infojobs_api | R10 Errors reported | `run docs/session-prompts/fixes/plugin-fix.md for P107` |
| 286 | P108 | infojobs_api | R13 Built like the others | `run docs/session-prompts/fixes/plugin-fix.md for P108` |

| 287 | P006 | adzuna | R11 Rate limit | `run docs/session-prompts/fixes/plugin-fix.md for P006` |
