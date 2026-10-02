# Scout — requirements

How Scout and every passive plugin must work. Every backlog Requirement comes from here.

---

## 1. How Scout must work

1. **The profile defines the search** (section 2). Nothing about a person's search is written in
   the code.
2. **Every plugin builds its search from the profile it is run with:** one search per keyword, for
   each location of the profile and for remote jobs, every page, every contract type. The country,
   board, city filter and remote filter are worked out from the profile.
3. **A site with no search** (company job board, full feed) is fetched completely.
4. **Every run starts from the last one:** each source fetches what was published since its last
   complete run for that profile. First run of a source for a profile: one month back.
5. **The keep filter** keeps a job when it is remote, or on-site / hybrid near one of the profile's
   cities; it is open to someone living in the profile's country; and its language is one of the
   profile's languages.
   Nothing else drops a job — not its title, salary, contract type, seniority or time zone.
6. **Every plugin stays under its site's rate limit.** The limits are in one list, in one place.
7. **Plugins are independent and built the same way**, so they can run in parallel.
8. **Every run reports**, per source, what was searched and whether everything was fetched. Nothing
   is cut silently.
9. **Daily file → master file → database → HTML viewer.** The user filters the rest there.

---

## 2. The profile

| Setting | What it says |
|---|---|
| **Keywords** | The jobs to search for |
| **Locations** | The cities where the person can work, and the places around them. The first city is where the person lives |
| **Languages** | The posting languages the person reads |

- **Country of residence** is worked out from the locations (Barcelona → Spain). The run prints it
  ("Profile SG: lives in Barcelona, Spain"). An ambiguous or unknown city is asked once, never
  guessed. Only a profile with no city (remote only) states its country.
- **Regions** containing that country (Spain → EU, Europe, EMEA, Schengen) come from one general
  table in the code, the same for every profile.
- **Never a filter:** salary (fetched, the user checks it), contract type (permanent, fixed-term,
  freelance, internship), job title, seniority, time zone, a preferred work mode (no profile
  setting to refuse remote, hybrid or on-site).
- **First-run depth:** one month back by default; the person is asked when the profile is created
  whether to go further.

---

## 3. What is dropped, and only this

| Case | Result |
|---|---|
| Remote | Kept (then the country and language rows below) |
| On-site or hybrid within `nearby_km` (profile, default 30) of one of the profile's cities | Kept |
| On-site or hybrid farther away | Dropped |
| Remote, open to the profile's country or a region containing it ("EU only", "EMEA") | Kept |
| Remote, restricted to countries or regions without the profile's country ("US only", "must live in Germany") | Dropped |
| Remote, restriction unknown | Kept |
| Posting language in the profile's languages | Kept |
| Posting language not in the profile's languages (German for SG) | Dropped |
| Language cannot be detected | Kept |
| Time-zone requirement ("US hours") | Ignored — kept |

---

## 4. Special sources

| Source | Limit | Handling |
|---|---|---|
| Adzuna | 250 calls/day, 1,000/week, 2,500/month | Counter in the database (`api_quota_usage`, `quota_status.py`) |
| InfoJobs through Apify | Free account: $5 credit/month, blocked once used | Spend logged (`spend_log`) |

Their rules are backlog lines L1 and L2.

---

## 5. Requirements for every plugin

Holds **per profile**: a plugin that passes for one profile can fail for another.

### R1 — Keywords: all of them, from the profile

- Every search term comes from the profile's keywords. No search term, category, tag, role slug
  or profession list written in the plugin.
- One search per keyword, every keyword. No `[:N]` slice; no keywords glued into one query unless
  the site's own syntax ORs them and that is checked live.
- Exception: Adzuna and InfoJobs/Apify (section 4) — recorded as they are.
- A site with no keyword search passes only if the plugin fetches everything the site lists.

Fail examples: `"keywords": "product manager"`, `_SEARCH_URL = ".../product-manager..."`,
`_CATEGORIES = [...]`, `keywords[:3]`, `keywords[0]`.

### R2 — Locations and remote: all of them, from the profile

- Every city and nearby place of the profile is searched on each site that filters by place.
- Remote, hybrid and on-site jobs are always searched: remote anywhere, hybrid and on-site in the
  profile's places.
- Fail: only the first city searched; remote-only on a site that also lists jobs in the profile's
  places; a city-only filter that misses remote jobs
  listed under another city; a city, country, province, locale or remote filter written in the
  code.
- A remote-only board passes.

### R3 — Languages

- No language or locale written in the plugin that limits what the site returns.
- Jobs are dropped for language only as section 3 says.

### R4 — Every contract type

- No contract-type filter in the request, no job dropped for its contract type.

### R5 — Every page

- Fetches until the site says there is nothing more, up to `network.max_pages_per_source`.
- Reaching the page limit (raw count = pages × page size) is reported by the run.
- A plugin reading one page only ("load more" is JavaScript) is `UNKNOWN` until the page's own
  network requests are checked live for a JSON endpoint or page parameter.
- Page 2 returns different jobs from page 1.

### R6 — No cap on results

- `limit`, `count`, `results_wanted`, `maxItems`, `per_page` are the site's maximum per request, with
  pagination on top — never a total cap. Exception: Apify (section 4).

### R7 — Dates from the last run

- Where the site offers a "published since" filter, the plugin uses the last complete run's date
  (`since_date`), first run one month back. No fixed window (`hours_old=72`).

### R8 — The site does what the plugin asks

- Raw records match the request: category, remote filter, keyword. Two different requests do not
  return the same records. A parameter the site ignores is a failure (checked live with and
  without it).

### R9 — Keep or drop decided from the job itself

- Work mode comes from the job's own data or words. `remote: True` for every record only on a
  remote-only board.
- Country restrictions on remote jobs are read from the job (section 3).
- An override of `_matches_profile` does not drop a job the profile accepts.

### R10 — No silent failure

- An error, a 429, a block or an empty answer prints a clear line and ends `ERR` / `SUSPECT` —
  never `OK` with fewer jobs. A partial fetch is reported and not cached as complete.
  `except Exception: return []` without a printed reason fails.

### R11 — Rate limit

- The plugin waits between requests to the same site as that site's limit requires, from the
  shared list — not its own number, not none.

### R12 — Independent, safe to run in parallel

- No shared state with other plugins, no writes outside its own cache, a known site (domain) so the
  runner never runs two plugins on the same site together, finishes within the time limit.

### R13 — Built like the others

- Uses the shared helpers of `base.py` for keywords, locations and work mode, dates, rate limit,
  detail pages, keep filter — no own copy of the same logic. Where no shared helper exists yet,
  it is a backlog line.

---
