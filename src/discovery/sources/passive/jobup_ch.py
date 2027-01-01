"""jobup_ch — jobup.ch (Switzerland) via the site's own search service. How it is read: `discovery/jobcloud.py`."""

from discovery.jobcloud import JobCloud

SOURCE_NAME = "jobup_ch"
NEEDS_BROWSER = False


class JobupChSource(JobCloud):
    SOURCE_NAME = SOURCE_NAME
    SITE = "https://www.jobup.ch"
    API_URL = "https://job-search-api.jobup.ch/search"
    JOB_URL = "https://www.jobup.ch/en/jobs/detail/{id}/"
