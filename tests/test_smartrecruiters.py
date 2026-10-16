import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import discovery.sources.passive.smartrecruiters as sr  # noqa: E402
from discovery.sources.passive.smartrecruiters import SmartRecruitersSource  # noqa: E402


class Resp:
    status_code = 200

    def json(self):
        return {"content": []}

    def raise_for_status(self):
        pass


def asked_params(tmp_path, monkeypatch, since_date):
    asked = []
    monkeypatch.setattr(sr.requests, "get", lambda *a, **k: asked.append(k.get("params")) or Resp())
    src = SmartRecruitersSource({"cache_dir": str(tmp_path)})
    src.since_date = since_date
    src.fetch({})
    return asked


def test_each_company_is_asked_for_jobs_released_since_the_last_complete_run(tmp_path, monkeypatch):
    asked = asked_params(tmp_path, monkeypatch, date(2026, 9, 28))
    assert asked == [{"releasedAfter": "2026-09-28T00:00:00.000Z"}] * len(sr.DEFAULT_TOKENS)


def test_a_first_run_asks_for_jobs_released_30_days_back(tmp_path, monkeypatch):
    asked = asked_params(tmp_path, monkeypatch, None)
    since = (date.today() - timedelta(days=30)).isoformat()
    assert asked[0] == {"releasedAfter": f"{since}T00:00:00.000Z"}
