# Scout — requirements

How Scout and every passive plugin must work. Every backlog Requirement comes from here.

---

## 1. How Scout must work

1. **Daily file → master file → Turso → site.** Every source the profile runs is fetched
   once a day into the daily file. The user filters the rest on the site's jobs page. No score or ranking.
   `data/raw_jobs/<profile>/jobs_<date>.json` → `data/raw_jobs/<profile>/jobs_master.json` →
   Turso → the site's jobs page.
2. **Companies to target** go to `data/raw_companies/<profile>/companies_master.json`.

---

## 2. The profile

| Setting | What it says |
|---|---|
| **Keywords** | The jobs to search for |
| **Locations** | The cities where the person can work, and the places around them. The first city is where the person lives. `Remote` when the person takes remote jobs: every profile has it unless the person refuses them |
| **Languages** | The posting languages the person reads; else the run stops |
| **Spoken languages** | The languages the person works in (optional, default: Languages) |
| **Sectors** | The kinds of jobs searched (optional): a source listing other sectors only (`sectors` in `config/sources.yaml`) is left out |
| **Work permits** | Other countries the person may work for (optional): a remote job asking for a permit to work in one of them is kept |
| **Nearby km** | On-site and hybrid jobs within this distance of one of the cities are kept (default 30). A city is written "City, Country" (Barcelona, Spain), or "City, State or region, Country" when the country has several (San Diego, California, United States); else the run stops |

- **Country of residence** is worked out from the locations (Barcelona → Spain). The run prints it
  ("Profile SG: lives in Barcelona, Spain"). An ambiguous or unknown city is asked once, never
  guessed. Only a profile with no city (remote only) states its country.
- **Regions** containing that country (Spain → EU, Europe, EMEA, Schengen) come from one general
  table in the code, the same for every profile.
- **Other countries** whose remote jobs a profile takes come from its languages: `remote_countries`
  in `config/settings.yaml`, the same for every profile.
- **Never a filter:** salary (fetched, the user checks it), contract type (permanent, fixed-term,
  freelance, internship), job title (except a language it names, section 3), seniority, hybrid or on-site work (no profile setting to
  refuse them).
- **First-run depth:** the person is asked when the profile is created whether to go further back
  than R7's default.

---

## 3. What is dropped, and only this

| Case | Result |
|---|---|
| Remote, the profile's locations include `Remote` | Kept (then the country and language rows below) |
| Remote, the profile's locations do not include `Remote` | Dropped |
| On-site or hybrid within `nearby_km` (profile, default 30) of one of the profile's cities; offered in several places: one of them | Kept |
| On-site or hybrid farther away; offered in several places: every one of them | Dropped |
| On-site or hybrid (its checked work mode when it has one), saved, its place doubtful, or far when it was kept as remote, every town its ad gives as the workplace farther than `nearby_km` or in another country (profiles with `check_places: true`) | Kept in the database, marked Too far (`job_checks`); on the jobs page, hidden at stage Saved unless asked for, shown with its reason |
| On-site or hybrid, found only by a search with no place (a whole country, made for remote jobs) | Dropped |
| Remote, open to the profile's country, a region containing it ("EU only", "EMEA") or one of its other countries (section 2) | Kept |
| Remote, restricted to countries or regions without the profile's country ("US only", "must live in Germany") | Dropped |
| Remote, location naming countries, title naming a region or country ("Sales Engineer (EMEA)" in "Ireland; United Kingdom") | The location's countries decide |
| Remote, on a source whose place is where the person must live (checked on the site), its place only in other countries ("Remote · Manchester") | Dropped |
| Remote, on a source whose town is its own, whatever the job's limit (checked on the site): its town is not read; its country, then its description's limits ("must live in the US"), decide | As the rows above and below |
| Remote, location and title naming no country, description limiting where the person lives to other countries ("must live in the US", "US residents only") | Dropped |
| Remote, location and title naming no country, description asking for a permit to work in other countries than the profile's, its regions and its work permits ("authorized to work in the UK") | Dropped |
| Remote, location not within `nearby_km` of the profile's cities, description requiring to live in towns, provinces or regions that are all farther than `nearby_km` from them ("Imprescindible residir en la Comunidad de Madrid") | Dropped |
| Remote, that place a wish ("valorable", "no imprescindible"), one of several places that fits, or not found | Kept |
| Remote, a country named in the description outside these limits ("our office in New York") | Kept |
| Remote, restriction unknown | Kept |
| Posting language in the profile's languages | Kept |
| Posting language not in the profile's languages (German for SG) | Dropped |
| Title and job description in one of the profile's languages, its lists (requirements, conditions) in another | Kept |
| Language cannot be detected | Kept |
| Title naming a language not in the profile's spoken languages ("Recepcionista con inglés") | Dropped |
| Description saying a language not in the profile's spoken languages is required ("Inglés imprescindible", "Fluent German required") | Dropped |
| Description naming that language as a plus ("inglés valorable", "German is a plus") | Kept |
| Its job page answers "not found" or "gone" (404, 410) | Dropped |

---

## 4. Special sources

| Source | Limit | Handling |
|---|---|---|
| Adzuna | `config/sources.yaml` (`adzuna.limits.published`) | Counter in the database each run uses (`api_quota_usage`), added up over the test and prod databases (one Adzuna account): `quota_status.py`, `adzuna.daily_calls`; each run searches the profile's keywords searched longest ago (`keyword_searches`), as many as fit in its `adzuna_daily_calls` and in `adzuna.daily_calls` |
| Apify | Each profile's own account: $5 credit/month, blocked once used | One daily budget per profile for every source through Apify (`apify_daily_usd`, else `apify.daily_usd`); each source spends at most its share (`apify.shares`) and what is left of the day; each run's own cost logged with its source (`spend_log`): `quota_status.py` |
| InfoJobs through Apify | $0.001 per search and $0.0008 per job returned | Each run searches the profile's keywords searched longest ago (`keyword_searches`), as many as fit in what InfoJobs may still spend today, each search at most `apify_jobs_per_search` jobs |
| LinkedIn through Apify | $0.001 per search and $0.0004 per job returned | Each run searches the profile's keywords searched longest ago (`keyword_searches`), as many as fit in what LinkedIn may still spend today, each search at most `apify_jobs_per_search` jobs |
| Workable | `config/sources.yaml` (`workable.limits.seen_in_runs`) | Each run sends its search at most `requests_per_run` requests, the searches (a keyword in a place) tried longest ago first (`keyword_searches`), each from the day it was last read in full; none after a 429 |
| AI services that read an ad's town and work mode, and whether it matches the search | Each service's `daily_questions` (`place_ai.services` of `config/settings.yaml`), every profile together | Questions counted per UTC day in `api_quota_usage`, added up over the test and prod databases: `quota_status.py`; a service at its maximum passes the ad to the next one; with none left, the jobs wait for a later run (`scripts/check_places.py`) |

The rules of Adzuna and Apify are backlog lines L1 and L2.

---

## 5. Requirements for every plugin

Holds **per profile**: a plugin that passes for one profile can fail for another.

The model to copy for a new plugin: `remote_es_list` (`src/discovery/sources/passive/remote_es_list.py`).

### R1 — Keywords: all of them, from the profile

- Every search term comes from the profile's keywords. No search term, category, tag, role slug
  or profession list written in the plugin.
- One search per keyword, every keyword. No `[:N]` slice; no keywords glued into one query unless
  the site's own syntax ORs them and that is checked live.
- Exception: Adzuna, InfoJobs/Apify and Workable (section 4) — recorded as they are.
- A site with no keyword search passes only if the plugin fetches everything the site lists.

Fail examples: `"keywords": "product manager"`, `_SEARCH_URL = ".../product-manager..."`,
`_CATEGORIES = [...]`, `keywords[:3]`, `keywords[0]`.

### R2 — Locations and remote: all of them, from the profile

- Every city and nearby place of the profile is searched on each site that filters by place.
- Hybrid and on-site jobs are always searched in the profile's places; remote jobs anywhere when the
  profile's locations include `Remote`.
- Fail: only the first city searched; remote-only on a site that also lists jobs in the profile's
  places; a city-only filter that misses remote jobs
  listed under another city; a city, country, board, province, locale or remote filter written in the
  code.
- A remote-only board passes.

### R3 — Languages

- No language or locale written in the plugin that limits what the site returns.
- Jobs are dropped for language only as section 3 says.

### R4 — Every contract type

- No contract-type filter in the request.

### R5 — Every page

- Fetches until the site says there is nothing more, up to `limits.max_pages_per_source`.
- Reaching the page limit (raw count = pages × page size) is reported by the run.
- A plugin reading one page only ("load more" is JavaScript) is `UNKNOWN` until the page's own
  network requests are checked live for a JSON endpoint or page parameter.
- Page 2 returns different jobs from page 1.

### R6 — No cap on results

- No source is capped. `limit`, `count`, `results_wanted`, `maxItems`, `per_page` are the site's
  maximum per request, with pagination on top — never a total cap.
- Exception: a source with a limit (rate limit, paid quota, a cap set by the site) is capped only as
  its limit requires. Each source's limits are written in `config/sources.yaml`.
- A test profile's `max_jobs_per_source` stops each source once that many jobs are kept; a test that
  needs more runs without it (`.claude/rules/testing.md` rule 5). A profile without the key gets
  every result.

### R7 — Dates from the last run

- Where the site offers a "published since" filter, the plugin uses the last complete run's date
  (`since_date`), first run one month back. No fixed window (`hours_old=72`).

### R8 — The site does what the plugin asks

- Raw records match the request: category, remote filter, keyword. Two different requests do not
  return the same records. A parameter the site ignores is a failure (checked live with and
  without it).

### R9 — Keep or drop decided from the job itself

- A saved job whose ad has words of another work mode than its label, or a word about one when the label is unknown, is
  checked (profiles with `check_places: true`): the work mode found, with the ad's words, is shown in place of the label
  and decides whether its place is checked. "Not clear": the ad says both remote and on-site. "Not stated": it says
  nothing about it.
- Work mode comes from the job's own data or words. `remote: True` for every record only on a
  remote-only board.
- A site's remote flag that is also set on hybrid or on-site jobs adds the tag `loose_remote`
  (`LOOSE_REMOTE` of `src/offer/work_mode.py`). A site's flag is checked on the site before the
  plugin is enabled.
- Country restrictions on remote jobs are read from the job (section 3).
- An override of `_matches_profile` does not drop a job the profile accepts, except a job section 3
  drops as found only by a search with no place.

### R10 — No silent failure

- An error, a 429 or a block prints a clear line and ends `PARTIAL` (`ERR` when no job is kept); an
  answer with 0 records ends `EMPTY`; records received and all dropped end `OK` — never `OK` with fewer jobs.
  The status note says the records received (since the day asked for), the jobs kept and the number
  dropped per reason; with 0 records, each search run and the records it returned.
- A source that does not run (a key, setting, browser or quota missing, or it does not fit the profile) ends
  `NOT RUN`, its note what is missing in words ("key missing: careerjet.api_key in config/secrets.yaml").
  `except Exception: return []` without a printed reason fails. A source error never stops the run.
- A lost connection is sent once more after the site's wait before the search is listed as not fetched; a request
  that starts something billed or changed on the site is sent again only when it never reached the site.
- An error line, printed or saved (the run-status file), holds no API key: a key goes in a request's
  header, or is taken out of the error's text when the site takes it only in the URL.
- Cache first: the cache is checked before fetching. Only an `OK` response with ≥ 1 record is
  cached; a partial fetch is not cached as complete. Exception: a test run does not use the cache,
  unless it tests the cache (`.claude/rules/testing.md` rule 5).
- The run reports, per source, what was searched and whether everything was fetched.

### R11 — Rate limit

- The plugin waits between requests to the same site as that site's limit requires — not none.
- Legitimate routes only: no defeating captchas or anti-bot checks.

### R12 — Independent, safe to run in parallel

- No shared state with other plugins or other profiles. A plugin writes only to its own cache,
  inside the folders and database rows of the profile it is run with.
- A known site (domain), so the runner never runs two plugins on the same site together.
- Each search finishes within its time limit (`limits.stop_search_after_seconds`); a source has no
  time limit of its own.

### R13 — Full raw data

- Every external record keeps its full raw data in `raw_data`, never trimmed.
- A job read from a web page keeps its card's HTML (`raw_data["card"]`) and its job page's own data, the JSON-LD
  JobPosting or its microdata element (`raw_data["job_page"]`). A JobSpy source keeps JobSpy's row.

---

## 6. Web version

**Access**

1. Scout has one URL. Each person logs in with their own login and sees only their own profile.
2. One admin login sees every profile and switches between them.
3. Only the admin adds a person and their profile. The admin can delete all data of one profile.
4. API keys, emails and other people's data never reach the site or the browser.

**Data**

5. Turso is the only database. There is no `scout.db`, dump, restore or sync between laptops.
6. Turso starts empty. No job or run from `scout.db` is moved.
7. Sections 1–5 still apply.
8. Companies (`data/raw_companies/`) stay on the laptop and are not on the site.

**Site**

9. It shows what the HTML viewer shows today.
10. A person sets a job's stage on the site. It's saved at once, with the stages of `STAGES` in
    `src/storage/db.py`.
11. Optional, later: a person exports their own jobs to Excel.
12. It works on a phone.
13. A "last run" panel, admin only, shows each profile's last run and each source's result
    (`OK` / `PARTIAL` / `ERR` / `EMPTY`).

**Fetch**

14. GitHub Actions runs each profile's fetch twice a day (morning and lunchtime), and on demand, with no laptop.
    A run into prod runs the code of branch `release` (the last release tag); a run into test the code of `main`.

**Cost**

15. Free plans only. No payment method is added to Turso, Vercel or GitHub. When a limit gets close,
    Scout stops and says so.
16. Keys are kept in the GitHub and Vercel settings, never in git.

**Profiles**

17. The first profile is `colombiana`.
18. A profile runs only plugins with no open backlog item that changes the jobs that profile gets from them.
19. The jobs page shows the search of the profile shown: its jobs, places, km and languages. Each person changes
    the search of their own profile there; the admin changes any. The search of a profile is kept in Turso;
    `config/profiles.yaml` gives it when Turso has none. A search has at least one city.

---
