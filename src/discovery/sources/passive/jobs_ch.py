"""jobs_ch — jobs.ch (Switzerland) via the site's own search service. How it is read: `fetch/jobcloud.py`."""

from fetch.jobcloud import JobCloud

SOURCE_NAME = "jobs_ch"
NEEDS_BROWSER = False


class JobsChSource(JobCloud):
    SOURCE_NAME = SOURCE_NAME
    SITE = "https://www.jobs.ch"
    API_URL = "https://job-search-api.jobs.ch/search"
    JOB_URL = "https://www.jobs.ch/en/vacancies/detail/{id}/"
