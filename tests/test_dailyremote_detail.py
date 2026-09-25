import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from discovery.sources.passive.dailyremote import DailyremoteSource  # noqa: E402

PAGE = """
<div class="dj-tags"><a class="dj-tag" href="/x">medical</a><a class="dj-tag" href="/y">b2b</a></div>
<aside><div class="dj-company-card"><h2 class="dj-company-card__name">[Hidden Company]</h2>
<div class="dj-company-card__tags">
<span class="dj-company-card__tag"><svg></svg> Employees 501-1,000 employees</span>
<span class="dj-company-card__tag"><svg></svg> Industry Software Development</span></div></div></aside>
"""


def test_parse_detail_reads_skills_and_company_facts():
    d = DailyremoteSource._parse_detail(PAGE)
    assert d["skills"] == ["medical", "b2b"]
    assert d["facts"] == ["Employees 501-1,000 employees", "Industry Software Development"]
    assert "company" not in d  # hidden company name is not kept


def test_parse_detail_keeps_a_real_company_name():
    d = DailyremoteSource._parse_detail(PAGE.replace("[Hidden Company]", "Acme Corp"))
    assert d["company"] == "Acme Corp"


def test_parse_detail_of_an_empty_page_is_empty():
    assert DailyremoteSource._parse_detail("<html></html>") == {}


def test_saved_detail_is_reused_without_a_request(tmp_path):
    master = tmp_path / "jobs_master.json"
    master.write_text(json.dumps([{"url": "https://d/1", "description": "",
                                   "raw_data": {"detail": {"skills": ["ops"]}}}]), encoding="utf-8")
    s = DailyremoteSource({"known_jobs_files": [str(master)], "cache_dir": str(tmp_path)})
    assert s._detail("https://d/1") == {"skills": ["ops"]}
    assert s._detail_reused == 1 and s._detail_loaded == 0


def test_no_detail_page_while_deciding_keep_or_drop(tmp_path):
    s = DailyremoteSource({"cache_dir": str(tmp_path)})
    s._defer_details = True
    assert s._detail("https://d/2") == {}
    assert s._detail_loaded == 0
