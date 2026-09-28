"""jobs_ch — jobs.ch (Switzerland) via the site's own search service.

jobs.ch and jobup.ch are the same platform: same search service
(`GET https://job-search-api.jobs.ch/search?query=<keyword>&page=N`) and the same schema.org
`JobPosting` JSON-LD on each job page (`https://www.jobs.ch/en/vacancies/detail/<id>/`). This
plugin is jobup_ch's class with the jobs.ch addresses: one search per profile keyword, full
description from the job page, full remote vs hybrid from the ad's own words, hybrid jobs kept
(tag "hybrid"). Rules → jobup_ch.py.
"""

from discovery.sources.passive import jobup_ch as _jobup

SOURCE_NAME = "jobs_ch"
SOURCE_TIER = "experimental"
MIN_EXPECTED_RESULTS = 1
NEEDS_BROWSER = False


class JobsChSource(_jobup.JobupChSource):
    SOURCE_NAME = SOURCE_NAME
    SITE = "https://www.jobs.ch"
    API_URL = "https://job-search-api.jobs.ch/search"
    JOB_URL = "https://www.jobs.ch/en/vacancies/detail/{id}/"
