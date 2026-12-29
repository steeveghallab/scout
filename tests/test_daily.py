import importlib.util
import subprocess
import sys
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("daily", Path(__file__).parent.parent / "scripts/daily.py")
daily = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(daily)


def commands(plan):
    return [" ".join(cmd) for _, cmd in plan]


def test_every_step_that_knows_a_profile_gets_it():
    plan = commands(daily.steps("colombiana"))
    assert "scripts/run_jobs.py --profile colombiana" in plan
    assert "scripts/consolidate_jobs.py --profile colombiana" in plan
    assert "scripts/send_jobs_to_turso.py --profile colombiana" in plan
    assert "scripts/run_companies.py --profile colombiana" in plan


def test_the_companies_step_can_be_switched_off_per_profile():
    plan = commands(daily.steps("colombiana", companies=False))
    assert not any("run_companies" in c for c in plan)
    assert any("run_jobs" in c for c in plan)


def test_jobs_are_sent_to_turso_after_the_merge_and_nothing_is_dumped():
    plan = commands(daily.steps("SG"))
    assert plan.index("scripts/send_jobs_to_turso.py --profile SG") == \
        plan.index("scripts/consolidate_jobs.py --profile SG") + 1
    assert not any("db_dump" in c for c in plan)


def test_steps_load_no_database():
    assert not any("build_jobs_db" in c for c in commands(daily.steps("SG_test")))


def test_a_run_does_no_sync_check_and_commits_nothing(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("must not run")
    ran = []
    monkeypatch.setattr(sys, "argv", ["daily.py", "--profile", "SG"])
    monkeypatch.setattr(daily, "load_config", lambda: {})
    monkeypatch.setattr(daily, "get_profile", lambda config, name: {"companies": False})
    monkeypatch.setattr(daily, "run", lambda label, cmd: ran.append(cmd))
    monkeypatch.setattr(daily.subprocess, "run", refuse)
    daily.main()
    assert ran == [cmd for _, cmd in daily.steps("SG", companies=False)]


def test_the_daily_run_checks_places_after_sending(monkeypatch, capsys):
    """Right after the sending, only for a profile that asks for it; a check that fails or hangs ends in one line, and
    the steps after it still run."""
    plan = commands(daily.steps("p", check_places=True))
    assert plan.index("scripts/check_places.py --profile p") == plan.index("scripts/send_jobs_to_turso.py --profile p") + 1
    assert not any("check_places" in c for c in commands(daily.steps("p")))

    def pretend(args, **kwargs):
        ran.append(args[1])
        if args[1] != daily.CHECK_PLACES:
            return subprocess.CompletedProcess(args, 0)
        assert kwargs["timeout"] == 12 * 60
        if ends == "hangs":
            raise subprocess.TimeoutExpired(args, kwargs["timeout"])
        return subprocess.CompletedProcess(args, ends)

    monkeypatch.setattr(sys, "argv", ["daily.py", "--profile", "colombiana"])
    monkeypatch.setattr(daily, "load_config", lambda: {"place_ai": {"minutes": 10, "last_ad_minutes": 2}})
    monkeypatch.setattr(daily, "get_profile", lambda config, name: {"check_places": True})
    monkeypatch.setattr(daily.subprocess, "run", pretend)
    for ends, line in ((0, None), (1, "exit code 1"), ("hangs", "cut off after 12 minutes")):
        ran = []
        daily.main()
        out = capsys.readouterr().out
        assert ran[-2:] == [daily.CHECK_PLACES, "scripts/run_companies.py"]
        assert "Daily run complete." in out
        assert [text for text in out.splitlines() if "WARN" in text and line and line in text] if line else "WARN" not in out
