"""scripts/check_hooks.py — a commit is refused, naming `python -m pre_commit install`, when the laptop has no
pre-push hook."""

import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "scripts/check_hooks.py"


def run(cwd):
    return subprocess.run([sys.executable, str(SCRIPT)], cwd=cwd, capture_output=True, text=True, encoding="utf-8")


def test_commit_without_push_hook_is_refused(tmp_path):
    """D121: no pre-push file in git's hooks folder: refused with the command; with it: goes through."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    hooks = tmp_path / ".git/hooks"
    hooks.mkdir(exist_ok=True)
    refused = run(tmp_path)
    assert refused.returncode == 1
    assert "python -m pre_commit install" in refused.stdout
    (hooks / "pre-push").write_text("#!/bin/sh\n", encoding="utf-8")
    assert run(tmp_path).returncode == 0


def test_check_hooks_runs_on_every_commit():
    """D121: the check is a pre-commit hook that runs on every commit, whatever files it holds."""
    config = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    hook = next(h for repo in config["repos"] for h in repo["hooks"] if h["id"] == "check-hooks")
    assert hook["entry"] == "python scripts/check_hooks.py"
    assert hook["stages"] == ["pre-commit"] and hook["always_run"] is True and hook["pass_filenames"] is False
