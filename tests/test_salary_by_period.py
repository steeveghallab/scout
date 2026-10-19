"""P502: reed, dynamite_jobs and jobup_ch sort a pay with the shared _salary_by_period: a yearly pay in the
salary fields, any other period as a tag ("GBP 14 per hour"). No network."""
from conftest import with_settings
from discovery.sources.passive import dynamite_jobs, jobup_ch, reed


def _fields(job):
    return job["salary_min"], job["salary_max"], job["salary_currency"], [t for t in job["tags"] if t[:1].isupper()]


def test_reed_dynamite_and_jobup_sort_the_pay_with_the_shared_rule(tmp_path):
    config = with_settings({"cache_dir": str(tmp_path)})

    source = reed.ReedSource(config)
    source._defer_details = True  # no job page
    def reed_job(salary_type, low, high):
        return source.normalize({"url": "/jobs/x/1", "jobDetail": {"jobId": 1, "jobTitle": "PM", "salaryType": salary_type,
                                                                   "salaryFrom": low, "salaryTo": high}})
    assert _fields(reed_job(5, 50000, 60000)) == (50000, 60000, "GBP", [])
    assert _fields(reed_job(1, 12.89, 12.89)) == (None, None, None, ["GBP 12.89 per hour"])
    assert _fields(reed_job(2, 400, 475)) == (None, None, None, ["GBP 400–475 per day"])

    source = dynamite_jobs.DynamiteJobsSource(config)
    def dynamite_job(kind):
        return source.normalize({"slug": "pm", "title": "PM", "salary": {"public": True, "from": 17, "to": 20,
                                                                        "currency": "EUR", "type": kind}})
    assert _fields(dynamite_job("yearly")) == (17, 20, "EUR", [])
    assert _fields(dynamite_job("hourly")) == (None, None, None, ["EUR 17–20 per hour"])

    source = jobup_ch.JobupChSource(config)
    def jobup_job(unit):
        return source.normalize({"id": "1", "title": "PM", "_detail": {"salary": {"min": 30, "max": 30,
                                                                                 "currency": "CHF", "unit": unit}}})
    assert _fields(jobup_job("YEAR")) == (30, 30, "CHF", [])
    assert _fields(jobup_job("HOUR")) == (None, None, None, ["CHF 30 per hour"])
