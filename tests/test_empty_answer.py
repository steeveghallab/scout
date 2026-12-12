"""S54: the shared check names the kind of a site's answer that holds no job (check or refusal page, the
site's own "no results", page with no job list, empty data list), and the status note of a source that
received 0 records says it for each search."""
import importlib.util
import json
from pathlib import Path

import pytest

from conftest import DummySource, with_settings
from discovery.base import EMPTY_DATA_LIST, NO_JOB_LIST, REFUSAL_PAGE, SITE_NO_RESULTS

_SPEC = importlib.util.spec_from_file_location(
    "run_jobs", Path(__file__).parent.parent / "scripts" / "run_jobs.py")
rj = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rj)

ANSWERS = Path(__file__).parent / "data" / "empty_answers"
# One site's marks of each kind.
PAGE_MARKS = {"refusal": ("Checking your browser",), "no_results": ("No hemos encontrado ofertas",),
              "job_list": ('class="job-list"',)}
DATA_MARKS = {"refusal": ("Access denied",), "no_results": ("no results",), "data_list": ("data", "jobs")}


def saved(name):
    text = (ANSWERS / name).read_text(encoding="utf-8")
    return json.loads(text) if name.endswith(".json") else text


@pytest.fixture
def source(tmp_path):
    return DummySource(with_settings({"cache_dir": str(tmp_path)}))


@pytest.mark.parametrize("name, marks, kind", [
    ("refusal.html", PAGE_MARKS, REFUSAL_PAGE),
    ("no_results.html", PAGE_MARKS, SITE_NO_RESULTS),
    ("no_job_list.html", PAGE_MARKS, NO_JOB_LIST),
    ("with_jobs.html", PAGE_MARKS, None),
    ("empty_data_list.json", DATA_MARKS, EMPTY_DATA_LIST),
    ("with_data.json", DATA_MARKS, None),
])
def test_the_check_names_the_kind_of_each_saved_answer(source, name, marks, kind):
    assert source.empty_answer("'Administrativo' in Barcelona", saved(name), **marks) == kind
    assert source.empty_answers == ([{"search": "'Administrativo' in Barcelona", "kind": kind}] if kind else [])


def test_data_with_no_list_where_the_site_puts_it_is_no_job_list(source):
    assert source.empty_answer("'Jira'", {"error": "moved"}, **DATA_MARKS) == NO_JOB_LIST


def test_a_refusal_page_is_named_before_its_missing_job_list(source):
    assert source.empty_answer("'Jira'", "<p>Access denied</p>", refusal=("access DENIED",),
                               job_list=('class="job-list"',)) == REFUSAL_PAGE


def test_the_status_note_of_zero_records_says_each_search_s_kind(tmp_path):
    path = tmp_path / "list.json"
    path.write_text(json.dumps({
        "error": None, "searches_not_fetched": [], "jobs": [], "received": 0,
        "searches_run": [{"search": "'Administrativo' in Barcelona", "received": 0},
                         {"search": "'Recepcionista' in Barcelona", "received": 0}],
        "empty_answers": [{"search": "'Administrativo' in Barcelona", "kind": SITE_NO_RESULTS},
                          {"search": "'Recepcionista' in Barcelona", "kind": REFUSAL_PAGE}]}), encoding="utf-8")
    out = rj.source_outcome(path, 0)
    assert out["status"] == "EMPTY"
    assert out["note"] == (f"0 received, no error; searches: 'Administrativo' in Barcelona 0 ({SITE_NO_RESULTS}), "
                           f"'Recepcionista' in Barcelona 0 ({REFUSAL_PAGE})")


def test_an_empty_answer_outside_any_search_run_is_in_the_note(tmp_path):
    path = tmp_path / "list.json"
    path.write_text(json.dumps({"error": None, "searches_not_fetched": [], "jobs": [], "received": 0,
                                "searches_run": [], "empty_answers": [{"search": "the job list",
                                                                       "kind": NO_JOB_LIST}]}),
                    encoding="utf-8")
    assert rj.source_outcome(path, 0)["note"] == f"0 received, no error; searches: the job list ({NO_JOB_LIST})"
