# Scout — architecture

How the code is built. What Scout and its plugins must do: `docs/requirements.md`.

## Shared code every plugin uses

A plugin uses the shared helper for each need below, never its own copy of the same logic. A need
with no shared helper yet is a backlog line.

| Need | Shared helper |
|---|---|
| Keep filter | `BaseSource._matches_profile` (`base.py`); a location that says only "Remote" is a remote job: `remote_only` (`places.py`); remote wanted: `wants_remote` (`work_mode.py`); hybrid jobs are kept like on-site ones; distance from the profile's cities: `within_reach` (a job offered in several places: joined by ";"), `profile_cities`, `city_name`; place not found, other countries only: `outside_country` (`places.py`, GeoNames world data in `cache/places/`, `update_places`); remote job open to the profile's country: `remote_open_to`, `profile_country`, `residence`, `remote_countries` (`places.py`, regions in `_REGIONS`); its description's limits when its location and title name no country: `description_open_to` (`places.py`, phrases in `_LIMITS`); a town, province or region its description requires living in: `must_live_near` (`places.py`, phrases in `_LIVE_IN`); a source whose remote job's place is where the person must live: `REMOTE_PLACE_IS_RESIDENCE` (`base.py`); a place written with the country its site gives it: `with_country` (`places.py`) |
| Place of a saved job that is doubtful | the reasons: `doubts`, `doubtful_jobs`, the result from the towns of its ad: `decide` (`place_check.py`); the towns, read by an AI: `ask` (`place_ai.py`); saved in `job_checks`: `save_checks`, `save_result` (`db.py`) |
| Work mode (remote, hybrid) | `work_mode()` (`work_mode.py`) |
| Work mode of a saved job that is doubtful | the reasons: `other_mode_words` (`work_mode.py`), `doubts` (`place_check.py`); read by an AI: `ask` with the subject "work mode" (`place_ai.py`); the result: `decide_mode`; the job with it, for the check of its place: `with_checked_mode` (`place_check.py`); saved in `job_checks` |
| Saved job that may be outside the search | the reason: `doubts` (`place_check.py`), its general words: `search_check.general_words` (`config/settings.yaml`); read by an AI: `ask` with the subject "search" (`place_ai.py`); the result: `decide_search`; saved in `job_checks` with the keywords asked with |
| Text a site sends with broken accents ("TÃ‰CNICO") | `repair_texts` (`broken_text.py`) |
| Dates of a job | `relative_date`, `date_value`, `page_posted_date` (`dates.py`) |
| Date to ask the site from | `fetch_since`, `days_since`, `pick_window`, `mark_fetch_complete` (`base.py`) |
| Job pages (description, date) | `_fetch_description` (`base.py`), set by `DATE_FROM_DETAIL`, `DETAIL_DATE_FIELDS`, `DESCRIPTION_FROM_JSONLD`; page loaded from another address than the job's url: `_detail_page_url`; a page that answers 404 or 410 drops its job (`_load_job_page`, `_prepare`); the page's own data in `raw_data["job_page"]`: `KEEPS_JOB_PAGE`, `_with_job_page` (`base.py`), `page_job_data` (`dates.py`); pages opened and reused, said in the status note: `_count_detail`, called by a plugin that sends its own request for a job page (`base.py`) |
| Salary | from text: `_parse_salary_range` (`base.py`); from a job page's JSON-LD: `page_salary` (`dates.py`); yearly pay in the salary fields, any other period as a tag: `_salary_by_period` (`base.py`) |
| Language | of an ad: `ad_language`, of any text: `detect_language` (`language.py`), applied by `BaseSource.run`; a detected language not in `profile_languages` (`language.py`): dropped; a language the job asks for (`asked_languages`) not in `spoken_languages` (`language.py`): dropped (`BaseSource._asks_other_language`) |
| Cache | `_load_cache`, `_save_cache` (`base.py`) |
| Pages that need a browser | `fetch_rendered` (`browser.py`) |
| Certificates the requests are checked with | `use_own_certificates` (`src/certificates.py`), called by each script that sends requests, before the first one |
| Rate limit | `with site_request(url):` around each request (the wait counts from the end of the previous request to the same host); a request sent by a library: `wait_for_site` before it, `request_ended` after it; `site_wait_seconds`; after a 429: `retry_wait_seconds`, `max_throttled` (`base.py`); seconds between two requests of a source to the same host: its `wait_seconds` (`config/sources.yaml`), else `waits.pause_between_requests_seconds` (`config/settings.yaml`) |
| A site that answers only so many requests per run: its searches take turns | `requests_per_run` (`config/sources.yaml`, `base.py`), the plugin's `search_names`, `searches_done`, `searches_tried` (`base.py`); the order: `_turns_plan` (`run_jobs.py`), days kept in `keyword_searches` |
| A lost connection, sent once more | `send_retrying(url, send)` in place of `with site_request(url):`; a request that starts something billed or changed on the site: `resend=False` (sent again only when it never reached the site) (`base.py`) |
| A wait a site's own docs ask for before reading an answer | `pause` (`base.py`) |
| Page limit reached | `mark_page_limit_reached` (`base.py`) |
| Source not run for something missing (key, setting, browser), said in the status note | `not_run` (`base.py`); run `NOT RUN` (`run_jobs.py`) |
| Kind of an answer that holds no job (check or refusal page, the site's own "no results", page with no job list, empty data list), from the site's own marks; said in the status note | `empty_answer` (`base.py`) |
| Time limit per search | `run_search` (`base.py`), stopped at its next `wait_for_site`; seconds: `limits.stop_search_after_seconds` |
| Search not fetched, jobs of ended searches kept | `run_search(..., jobs_of, read)` (an error stops that search only; the jobs of its pages read, added to `read`, kept; the jobs written to `partial_path`), `search_not_fetched` (`base.py`); read by `source_outcome` (`run_jobs.py`): source `PARTIAL`, `ERR` when no job is kept |
| Cities of the profile with their country, countries a search covers, a site's provinces within reach of them | `city_countries`, `reach_countries`, `provinces_within_reach`; the country written in a profile location: `country_name` (`places.py`) |
| A profile's Apify budget, shared by every source through Apify | `budget_left`, `daily_usd`, `share` (`apify.py`); the day's spend, by every source or one: `get_spend` (`db.py`) |
| A source read through an Apify actor (use_apify, key, keywords of the day, runs, spend) | `ApifySource` (`apify.py`): `apify_key`, `keywords_of_run`, `apify_run`, `record_apify_spend`, `keyword_cost`; the keywords of the day: `keywords_to_search` (`apify.py`), planned for every such source by `_apify_plan` (`run_jobs.py`) |

## No hardcoded values

Limits, timeouts and keys come from the config files.

## Dates

`date_posted` = the latest publication date seen. Times are stored in UTC; date-only
comparisons use the local calendar date.
