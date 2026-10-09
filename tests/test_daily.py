import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import db  # noqa: E402

_SPEC = importlib.util.spec_from_file_location("daily", Path(__file__).parent.parent / "scripts" / "daily.py")
daily = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(daily)


def commands(plan):
    return [" ".join(cmd) for _, cmd in plan]


def test_every_step_that_knows_a_profile_gets_it():
    plan = commands(daily.steps("colombiana"))
    assert "scripts/run_jobs.py --profile colombiana" in plan
    assert "scripts/consolidate_jobs.py --profile colombiana" in plan
    assert "scripts/build_jobs_db.py --profile colombiana" in plan
    assert "scripts/send_jobs_to_convex.py --profile colombiana" in plan
    assert "scripts/run_companies.py --profile colombiana" in plan


def test_the_companies_step_can_be_switched_off_per_profile():
    plan = commands(daily.steps("colombiana", companies=False))
    assert not any("run_companies" in c for c in plan)
    assert any("run_jobs" in c for c in plan)


def test_jobs_are_sent_to_convex_after_the_database_load_and_nothing_is_dumped():
    plan = commands(daily.steps("SG"))
    assert plan.index("scripts/send_jobs_to_convex.py --profile SG") == \
        plan.index("scripts/build_jobs_db.py --profile SG") + 1
    assert not any("db_dump" in c for c in plan)


def test_a_run_does_no_sync_check_and_commits_nothing(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("must not run")
    ran = []
    monkeypatch.setattr(sys, "argv", ["daily.py", "--profile", "SG"])
    monkeypatch.setattr(daily, "load_config", lambda: {})
    monkeypatch.setattr(daily, "get_profile", lambda config, name: {"companies": False})
    monkeypatch.setattr(daily, "run", lambda label, cmd: ran.append(cmd))
    monkeypatch.setattr(db, "sync_status", refuse)
    monkeypatch.setattr(daily.subprocess, "run", refuse)
    daily.main()
    assert ran == [cmd for _, cmd in daily.steps("SG", companies=False)]
