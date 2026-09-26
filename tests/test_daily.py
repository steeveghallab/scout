import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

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
    assert "scripts/run_companies.py --profile colombiana" in plan


def test_the_companies_step_can_be_switched_off_per_profile():
    plan = commands(daily.steps("colombiana", companies=False))
    assert not any("run_companies" in c for c in plan)
    assert any("run_jobs" in c for c in plan)


def test_the_commit_covers_only_the_profiles_own_folders():
    paths = daily.commit_paths("colombiana", companies=True)
    assert [p.replace("\\", "/") for p in paths] == [
        "data/raw_jobs/colombiana", "data/raw_companies/colombiana", "data/scout_dump.sql"]
    assert not any("SG" in p for p in paths)


def test_without_companies_the_commit_leaves_the_company_folder_out():
    paths = [p.replace("\\", "/") for p in daily.commit_paths("SG", companies=False)]
    assert paths == ["data/raw_jobs/SG", "data/scout_dump.sql"]
