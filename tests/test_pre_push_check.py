"""scripts/pre_push_check.py — a push is refused, with the reason, when the remote branch has commits this
laptop lacks, a pushed commit holds config/secrets.yaml or _test profile data,
a pushed commit changes a .py file of src/ or scripts/ and nothing in tests/, or a test fails without naming an
open backlog item; otherwise it goes through. Neither a commit nor a push dumps or checks a database."""

import importlib.util
import subprocess
from pathlib import Path

import pytest
import yaml

spec = importlib.util.spec_from_file_location("pre_push_check", Path(__file__).parent.parent / "scripts" / "pre_push_check.py")
ppc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ppc)

INDEX = "<!-- t -->\n|  | P1 | p: open item | Open |  |\n|  | P2 | p: done item | Done |  |\n"


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def commit(cwd, path, text):
    (cwd / path).parent.mkdir(parents=True, exist_ok=True)
    (cwd / path).write_text(text, encoding="utf-8")
    git(cwd, "add", "-f", path)
    git(cwd, "commit", "-q", "-m", f"add {path}")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A clone up to date with its remote (a local bare repo), as the current folder; no test fails unless a
    case says otherwise."""
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "t")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "t@t.t")
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "remote.git")
    work = tmp_path / "work"
    work.mkdir()
    git(work, "init", "-q", "-b", "main")
    commit(work, "docs/backlog/index.md", INDEX)
    git(work, "remote", "add", "origin", str(tmp_path / "remote.git"))
    git(work, "push", "-q", "origin", "main")
    monkeypatch.chdir(work)
    monkeypatch.setattr(ppc, "failing_tests", lambda folder: {})
    return work


def clean(work, monkeypatch):
    commit(work, "a.txt", "a")


def new_branch(work, monkeypatch):
    git(work, "checkout", "-q", "-b", "feature")
    commit(work, "a.txt", "a")
    return "refs/heads/feature"


def behind(work, monkeypatch):
    git(work.parent, "clone", "-q", str(work.parent / "remote.git"), "other")
    commit(work.parent / "other", "b.txt", "b")
    git(work.parent / "other", "push", "-q", "origin", "main")
    commit(work, "a.txt", "a")


def secrets(work, monkeypatch):
    commit(work, "config/secrets.yaml", "k: v")


def files_of_a_test_profile(work, monkeypatch):
    commit(work, "data/raw_jobs/SG_test/jobs.json", "[]")


def rows_of_a_test_profile(work, monkeypatch):
    commit(work, "data/scout_dump.sql", "CREATE TABLE jobs (id TEXT, profile TEXT);\n"
                                        "INSERT INTO jobs VALUES('1','SG');\nINSERT INTO jobs VALUES('2','SG_test');\n")


def failing(message):
    def make(work, monkeypatch):
        monkeypatch.setattr(ppc, "failing_tests", lambda folder: {"tests.test_a.test_x": message})
        commit(work, "a.txt", "a")
    return make


# Each case: what it does to the clone (returns the remote branch when not main), and a text the refusal
# holds (None: the push goes through).
CASES = {
    "clean": (clean, None),
    "new branch": (new_branch, None),
    "behind the remote": (behind, "Run: git pull, then push again."),
    "secrets": (secrets, "config/secrets.yaml"),
    "_test profile files": (files_of_a_test_profile, "data/raw_jobs/SG_test/jobs.json"),
    "failing test naming no item": (failing("assert 1 == 2"), "tests.test_a.test_x"),
    "failing test naming an open item": (failing("a.py (P1): product"), None),
    "failing test naming a done item": (failing("a.py (P2): product"), "tests.test_a.test_x"),
}


@pytest.mark.parametrize("case", CASES)
def test_pre_push_check(repo, monkeypatch, case):
    make, refused_with = CASES[case]
    branch = make(repo, monkeypatch) or "refs/heads/main"
    reason, commits = ppc.check("origin", branch, git(repo, "rev-parse", "HEAD"))
    if refused_with is None:
        assert reason is None
        assert commits == [git(repo, "rev-parse", "HEAD")]
    else:
        assert refused_with in (reason or "")


def commit_files(cwd, files=(), deleted=()):
    """One commit that writes each path of files and deletes each path of deleted."""
    for path in files:
        (cwd / path).parent.mkdir(parents=True, exist_ok=True)
        (cwd / path).write_text("x = 1\n", encoding="utf-8")
        git(cwd, "add", "-f", path)
    for path in deleted:
        git(cwd, "rm", "-q", path)
    git(cwd, "commit", "-q", "-m", "change")
    return git(cwd, "rev-parse", "--short=7", "HEAD")


def pushed_code_and_test(work):
    commit_files(work, ["src/a.py", "tests/test_a.py"])
    git(work, "push", "-q", "origin", "main")


# Each case: the commits it pushes (returns the refusal's '<commit> <path>' lines, [] when the push goes through).
TEST_CHANGE_CASES = {
    "code without a test change": lambda work: [f"{commit_files(work, ['src/a.py'])} src/a.py"],
    "script without a test change": lambda work: [f"{commit_files(work, ['scripts/s.py'])} scripts/s.py"],
    "code with a test change": lambda work: commit_files(work, ["src/a.py", "tests/test_a.py"]) and [],
    "test in a later commit": lambda work: [f"{commit_files(work, ['src/a.py'])} src/a.py",
                                            commit_files(work, ["tests/test_a.py"])][:1],
    "non-Python file": lambda work: commit_files(work, ["src/discovery/.gitkeep"]) and [],
    "deleted code without a test change": lambda work: pushed_code_and_test(work) or [
        f"{commit_files(work, deleted=['src/a.py'])} src/a.py"],
}


@pytest.mark.parametrize("case", TEST_CHANGE_CASES)
def test_push_needs_test_change(repo, case):
    named = TEST_CHANGE_CASES[case](repo)
    reason, _ = ppc.check("origin", "refs/heads/main", git(repo, "rev-parse", "HEAD"))
    if named:
        assert "changes nothing in tests/" in (reason or "")
        assert all(line in reason for line in named)
    else:
        assert reason is None


def test_the_tests_run_without_the_git_folder_of_the_push(tmp_path, monkeypatch):
    """D94: a push from a worktree hands the hook GIT_DIR; the tests are run without git's own variables
    (`git rev-parse --local-env-vars`), so their sample repos are never written into the pushed one."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_env.py").write_text(
        "import os\n\ndef test_env():\n    assert 'GIT_DIR' not in os.environ and 'GIT_INDEX_FILE' not in os.environ\n",
        encoding="utf-8")
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "pushed.git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_path / "index"))
    assert ppc.failing_tests(tmp_path) == {}


def test_the_same_files_are_tested_once(repo, monkeypatch):
    """D95: the tests run once on the same files: a push whose tree already passed on this laptop runs none; a
    push with a changed file, or after a failure, runs them."""
    runs = []
    failures = {}
    monkeypatch.setattr(ppc, "failing_tests", lambda folder: runs.append(folder) or failures)
    commit(repo, "a.txt", "a")
    ppc.tests_not_excused(git(repo, "rev-parse", "HEAD"))
    git(repo, "commit", "-q", "--allow-empty", "-m", "same files")
    ppc.tests_not_excused(git(repo, "rev-parse", "HEAD"))
    assert len(runs) == 1
    failures = {"tests.test_a.test_x": "boom"}
    commit(repo, "a.txt", "b")
    assert ppc.tests_not_excused(git(repo, "rev-parse", "HEAD")) == failures
    assert ppc.tests_not_excused(git(repo, "rev-parse", "HEAD")) == failures
    assert len(runs) == 3


def test_no_db_dump_hook():
    """V18.4: a commit runs no database dump; the pre-push check stays."""
    config = yaml.safe_load((Path(__file__).parent.parent / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    ids = [hook["id"] for repo in config["repos"] for hook in repo["hooks"]]
    assert "db-dump" not in ids
    assert "pre-push-check" in ids


def test_push_runs_no_dump_check(repo):
    """V18.4: a pushed data/scout_dump.sql, even with _test rows, is not read; behind the remote, the push names
    only git pull."""
    rows_of_a_test_profile(repo, None)
    reason, _ = ppc.check("origin", "refs/heads/main", git(repo, "rev-parse", "HEAD"))
    assert reason is None
    behind(repo, None)
    reason, _ = ppc.check("origin", "refs/heads/main", git(repo, "rev-parse", "HEAD"))
    assert "git pull" in reason and "db_restore" not in reason
