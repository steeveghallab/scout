from datetime import date, timedelta

from conftest import with_settings
import discovery.sources.passive.smartrecruiters as sr
from discovery.sources.passive.smartrecruiters import SmartRecruitersSource


class Resp:
    status_code = 200

    def json(self):
        return {"content": []}

    def raise_for_status(self):
        pass


def asked_params(tmp_path, monkeypatch, since_date, keywords=("Jira",)):
    asked = []
    monkeypatch.setattr(sr.requests, "get", lambda *a, **k: asked.append(k.get("params")) or Resp())
    src = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    src.since_date = since_date
    src.fetch({"keywords": list(keywords)})
    return asked


def test_each_company_is_asked_for_jobs_released_since_the_last_complete_run(tmp_path, monkeypatch):
    asked = asked_params(tmp_path, monkeypatch, date(2026, 9, 28))
    assert asked == [{"releasedAfter": "2026-09-28T00:00:00.000Z", "q": "Jira"}] * len(sr.DEFAULT_TOKENS)


def test_a_first_run_asks_for_jobs_released_30_days_back(tmp_path, monkeypatch):
    asked = asked_params(tmp_path, monkeypatch, None)
    since = (date.today() - timedelta(days=30)).isoformat()
    assert asked[0] == {"releasedAfter": f"{since}T00:00:00.000Z", "q": "Jira"}


def test_each_profile_keyword_is_searched_once_per_company(tmp_path, monkeypatch):
    asked = asked_params(tmp_path, monkeypatch, date(2026, 9, 28), keywords=("Jira Administrator", "Product Ops"))
    assert [p["q"] for p in asked] == ["Jira Administrator", "Product Ops"] * len(sr.DEFAULT_TOKENS)


def test_a_job_matching_several_keywords_is_kept_once(tmp_path, monkeypatch):
    calls = []

    class JobResp(Resp):
        def __init__(self, job_id):
            self.job_id = job_id

        def json(self):
            return {"content": [{"id": self.job_id, "name": "Jira Administrator"}]}

    def fake_get(*a, **k):
        calls.append(k.get("params"))
        return JobResp("same-id")

    monkeypatch.setattr(sr.requests, "get", fake_get)
    src = SmartRecruitersSource(with_settings({"cache_dir": str(tmp_path)}))
    src.since_date = date(2026, 9, 28)
    records = src.fetch({"keywords": ["Jira Administrator", "Product Ops"]})
    kept_from_first_token = [r for r in records if r["_token"] == next(iter(sr.DEFAULT_TOKENS))]
    assert len(kept_from_first_token) == 1
