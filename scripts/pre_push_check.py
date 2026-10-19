"""
scripts/pre_push_check.py — body of the pre-push hook (.pre-commit-config.yaml), run before every push, on
every branch. It refuses the push, with the reason, when:
- the branch on the remote has commits this laptop doesn't have      -> git pull, then scripts/db_restore.py
- a pushed commit adds or changes config/secrets.yaml or a file in data/raw_jobs/*_test/ or
  data/raw_companies/*_test/, or the pushed data/scout_dump.sql holds rows of a profile ending in _test
- a pushed commit adds, changes or deletes a .py file in src/ or scripts/ and changes nothing in tests/
- `pytest tests/ -q`, run on a checkout of the pushed commit, has a failure whose message names no
  open item of docs/backlog/index.md; it is not run when the same files (the commit's tree) already passed
  on this laptop
Otherwise it lists the commits being pushed.
"""

import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

SECRETS = "config/secrets.yaml"
TEST_PROFILE_FILES = re.compile(r"data/raw_(jobs|companies)/[^/]+_test/")
CODE = re.compile(r"(src|scripts)/.+\.py")
DUMP = "data/scout_dump.sql"
INDEX = "docs/backlog/index.md"
TESTED = "scout_tested_trees"  # in git's common folder (shared by the worktrees): the trees whose tests passed


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()


def remote_head(remote: str, branch: str) -> str | None:
    """The commit the branch is on at the remote; None when the push creates it."""
    for line in git("ls-remote", remote, branch).splitlines():
        sha, ref = line.split()
        if ref == branch:
            return sha
    return None


def is_behind(head: str | None, local_sha: str) -> bool:
    """True when the remote branch is on a commit that is not in local_sha's history."""
    return head is not None and subprocess.run(
        ["git", "merge-base", "--is-ancestor", head, local_sha], capture_output=True).returncode != 0


def pushed_commits(remote: str, head: str | None, local_sha: str) -> list[str]:
    """The commits being pushed, oldest first: in local_sha's history, not on the remote."""
    return git("rev-list", "--reverse", local_sha, "--not", f"--remotes={remote}", *([head] if head else [])).split()


def changed_files(commits: list[str]) -> list[tuple[str, str]]:
    """(commit, path) for each file a commit adds or changes."""
    return [(sha, path) for sha in commits
            for path in git("diff-tree", "-r", "-z", "--root", "--no-commit-id", "--name-only", "--diff-filter=d",
                            sha).split("\0") if path]


def code_without_test(commits: list[str]) -> list[str]:
    """'<commit> <path>' for each .py file of src/ or scripts/ a commit adds, changes or deletes while it changes
    nothing in tests/."""
    found = []
    for sha in commits:
        paths = [path for path in git("diff-tree", "-r", "-z", "--root", "--no-commit-id", "--name-only",
                                      sha).split("\0") if path]
        if not any(path.startswith("tests/") for path in paths):
            found += [f"{sha[:7]} {path}" for path in paths if CODE.fullmatch(path)]
    return found


def rows_of_test_profiles(local_sha: str) -> list[str]:
    """'<table>: <profile>' for each profile ending in _test with rows in the pushed data/scout_dump.sql."""
    conn = sqlite3.connect(":memory:")
    conn.executescript(git("show", f"{local_sha}:{DUMP}"))
    found = []
    for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        if any(column[1] == "profile" for column in conn.execute(f'PRAGMA table_info("{table}")')):
            found += [f"{table}: {profile}" for (profile,) in conn.execute(
                f"SELECT DISTINCT profile FROM \"{table}\" WHERE profile LIKE '%\\_test' ESCAPE '\\'")]
    conn.close()
    return found


def failing_tests(folder: Path, report: Path | None = None) -> dict[str, str]:
    """Each failing test of `pytest tests/ -q` run in folder, on folder's own src/, with its failure message.
    pytest's report is written to report (default: folder/pytest_report.xml)."""
    report = report or folder / "pytest_report.xml"
    # Without git's own variables (GIT_DIR is set when the push is made from a worktree): the tests' sample
    # repos would else be written into the pushed one.
    git_vars = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True, check=True).stdout.split()
    env = {k: v for k, v in os.environ.items() if k not in git_vars}
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(folder / "src"), os.environ.get("PYTHONPATH")]))
    result = subprocess.run([sys.executable, "-m", "pytest", "tests/", "-q", f"--junitxml={report}"], cwd=folder,
                            env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode not in (0, 1):
        return {"pytest did not finish:\n" + "\n".join((result.stdout + result.stderr).splitlines()[-20:]): ""}
    return {f"{case.get('classname')}.{case.get('name')}": problem.get("message", "")
            for case in ET.parse(report).iter("testcase") for problem in case if problem.tag in ("failure", "error")}


def open_items(index_text: str) -> set[str]:
    """IDs of the items of docs/backlog/index.md whose status is not Done."""
    found = set()
    for line in index_text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 5 and re.fullmatch(r"[A-Z]+\d+", cells[1]) and cells[3] != "Done":
            found.add(cells[1])
    return found


def tests_not_excused(local_sha: str) -> dict[str, str]:
    """The failing tests of the pushed commit whose message names no open backlog item. None, without running
    them, when its tree is in TESTED; it is added there when none is left."""
    tree = git("rev-parse", f"{local_sha}^{{tree}}")
    tested = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")) / TESTED
    if tested.exists() and tree in tested.read_text(encoding="utf-8").split():
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "pushed"
        git("worktree", "add", "--detach", str(folder), local_sha)
        try:
            failures = failing_tests(folder)
            index = folder / INDEX
            open_ids = open_items(index.read_text(encoding="utf-8")) if index.exists() else set()
        finally:
            git("worktree", "remove", "--force", str(folder))
    not_excused = {name: message for name, message in failures.items()
                   if not any(re.search(rf"\b{item}\b", message) for item in open_ids)}
    if not not_excused:
        with tested.open("a", encoding="utf-8") as f:
            f.write(tree + "\n")
    return not_excused


def check(remote: str, branch: str, local_sha: str) -> tuple[str | None, list[str]]:
    """(the reason to refuse the push, None when it can go; the commits being pushed, oldest first)."""
    head = remote_head(remote, branch)
    if is_behind(head, local_sha):
        return (f"{branch} on {remote} has commits this laptop doesn't have.\n"
                "Run: git pull, then python scripts/db_restore.py   — then push again."), []
    commits = pushed_commits(remote, head, local_sha)
    changed = changed_files(commits)
    forbidden = [f"{sha[:7]} {path}" for sha, path in changed if path == SECRETS or TEST_PROFILE_FILES.match(path)]
    if forbidden:
        return ("These pushed commits hold config/secrets.yaml or a _test profile's data:\n  "
                + "\n  ".join(forbidden)), commits
    if any(path == DUMP for _, path in changed) and subprocess.run(
            ["git", "cat-file", "-e", f"{local_sha}:{DUMP}"], capture_output=True).returncode == 0:
        rows = rows_of_test_profiles(local_sha)
        if rows:
            return f"The pushed {DUMP} holds rows of a _test profile:\n  " + "\n  ".join(rows), commits
    untested = code_without_test(commits)
    if untested:
        return ("Every code change needs its unit test. Each of these pushed commits changes code in src/ or "
                "scripts/ and changes nothing in tests/:\n  " + "\n  ".join(untested)), commits
    failing = tests_not_excused(local_sha)
    if failing:
        return ("Failing tests whose message names no open item of docs/backlog/index.md:\n"
                + "\n".join(f"  {name}: {message.splitlines()[0] if message else ''}"
                            for name, message in failing.items())), commits
    return None, commits


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # pre-commit reads the hook's output as UTF-8
    remote = os.environ["PRE_COMMIT_REMOTE_NAME"]
    branch = os.environ["PRE_COMMIT_REMOTE_BRANCH"]
    local_sha = os.environ.get("PRE_COMMIT_TO_REF") or git("rev-parse", os.environ["PRE_COMMIT_LOCAL_BRANCH"])
    reason, commits = check(remote, branch, local_sha)
    if reason:
        print("PUSH REFUSED — nothing was pushed.")
        print(reason)
        return 1
    print(f"Pushing {len(commits)} commit(s) to {branch} on {remote}:")
    for sha in commits:
        print("  " + git("show", "-s", "--format=%h %s", sha))
    return 0


if __name__ == "__main__":
    sys.exit(main())
