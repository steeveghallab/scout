"""jobup_ch reads a job page's pay with the shared JSON-LD reader. Fake site, no network."""
import requests

from conftest import with_settings
from discovery.sources.passive import jobup_ch


class _Response:
    status_code = 200

    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


def test_jobup_ch_reads_the_pay_with_the_shared_reader(monkeypatch, tmp_path):
    """P444: a pay written as a plain number ("value": 95000) is kept in the job page's data; with no period
    it fills no salary field. A yearly pay fills them."""
    pages = {
        "1": '{"@type": "JobPosting", "description": "An ad.", "baseSalary": {"currency": "CHF", "value": 95000}}',
        "2": '{"@type": "JobPosting", "description": "An ad.", "baseSalary": {"@type": "MonetaryAmount", "currency": "CHF",'
             ' "value": {"@type": "QuantitativeValue", "minValue": 90000, "maxValue": 110000, "unitText": "YEAR"}}}',
    }
    source = jobup_ch.JobupChSource(with_settings({"cache_dir": str(tmp_path)}))
    monkeypatch.setattr(source._session, "get", lambda url, **kwargs: _Response(
        '<script type="application/ld+json">' + pages[url.rstrip("/").rsplit("/", 1)[1]] + "</script>"))

    jobs = []
    for job_id in pages:
        url = source.JOB_URL.format(id=job_id)
        jobs.append(source.normalize({"id": job_id, "title": "Product Owner", "_url": url, "_detail": source._detail(url)}))

    assert jobs[0]["raw_data"]["detail"]["salary"] == {"min": 95000, "max": 95000, "currency": "CHF", "unit": None}
    assert [(job["salary_min"], job["salary_max"], job["salary_currency"]) for job in jobs] == [
        (None, None, None), (90000, 110000, "CHF")]
