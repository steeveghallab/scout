"""scripts/stop_check.py — when a file differs from main, Claude cannot stop while a test fails, unless the failure
message names an open backlog item whose line names the test; when nothing differs from main, pytest is not run;
when Claude is already continuing because of the hook (stop_hook_active), Claude may stop."""

import importlib.util
import io
import subprocess
import sys
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("stop_check", Path(__file__).parent.parent / "scripts" / "stop_check.py")
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

INDEX = ("<!-- t -->\n|  | P1 | p: open item | Open |  |\n|  | P2 | p: done item | Done |  |\n"
         "|  | P3 | p: open item | Open |  |\n")
LINES = {"P1": "| P1 | ... | `test_x` | Open |", "P2": "| P2 | ... | `test_x` | Done |", "P3": "| P3 | ... | — | Open |"}


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def write(cwd, path, text):
    (cwd / path).parent.mkdir(parents=True, exist_ok=True)
    (cwd / path).write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repo on main with the backlog committed, as the current folder."""
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "t")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "t@t.t")
    git(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, "docs/backlog/index.md", INDEX)
    for item, line in LINES.items():
        write(tmp_path, f"docs/backlog/{item}.md", line)
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "backlog")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def uncommitted(work):
    write(work, "src/a.py", "x = 1\n")
    git(work, "add", "src/a.py")


def untracked(work):
    write(work, "docs/new.md", "x")


def on_a_branch(work):
    git(work, "switch", "-q", "-c", "D1")
    write(work, "config/a.yaml", "x: 1")
    git(work, "add", "config/a.yaml")
    git(work, "commit", "-q", "-m", "D1: a")


# Each case: what it does to the repo, the failing tests pytest reports (None: pytest must not run), and a text
# the reason holds (None: Claude may stop).
CASES = {
    "nothing differs from main": (lambda work: None, None, None),
    "uncommitted change, tests pass": (uncommitted, {}, None),
    "uncommitted change, test fails": (uncommitted, {"tests.test_a.test_x": "assert 1 == 2"}, "tests.test_a.test_x"),
    "new file, test fails": (untracked, {"tests.test_a.test_x": "assert 1 == 2"}, "tests.test_a.test_x"),
    "commit on a branch, test fails": (on_a_branch, {"tests.test_a.test_x[a.b]": "assert 1 == 2"},
                                       "tests.test_a.test_x[a.b]"),
    "names an open item whose line names the test": (uncommitted, {"tests.test_a.test_x": "a.py (P1): x"}, None),
    "names an open item whose line doesn't name the test": (uncommitted, {"tests.test_a.test_x": "a.py (P3): x"},
                                                            "tests.test_a.test_x"),
    "names a done item whose line names the test": (uncommitted, {"tests.test_a.test_x": "a.py (P2): x"},
                                                    "tests.test_a.test_x"),
    "pytest did not finish": (uncommitted, {"pytest did not finish:\nImportError": ""}, "pytest did not finish"),
}


@pytest.mark.parametrize("case", CASES)
def test_stop_hook_runs_pytest(repo, monkeypatch, case):
    make, failures, blocked_with = CASES[case]
    make(repo)
    runs = []

    def fake_failing_tests(folder, report):
        root = repo.resolve()
        assert Path(folder).resolve() == root and root not in Path(report).resolve().parents  # report not in the repo
        runs.append(folder)
        return failures

    monkeypatch.setattr(sc, "failing_tests", fake_failing_tests)
    reason = sc.check()
    assert bool(runs) == (failures is not None)
    if blocked_with is None:
        assert reason is None
    else:
        assert blocked_with in (reason or "")


def test_stop_hook_blocks_once(repo, monkeypatch):
    uncommitted(repo)
    monkeypatch.setattr(sc, "failing_tests", lambda folder, report: {"tests.test_a.test_x": "assert 1 == 2"})
    assert "tests.test_a.test_x" in (sc.check() or "")
    assert sc.check(stop_hook_active=True) is None
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"stop_hook_active": true}'))
    assert sc.main() == 0
