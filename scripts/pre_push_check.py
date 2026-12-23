"""
scripts/pre_push_check.py — body of the pre-push hook (.pre-commit-config.yaml), run before every push, on
every branch. It refuses the push, with the reason, when:
- the branch on the remote has commits this laptop doesn't have      -> git pull
  On release, those commits are a fix release's copies of commits of main: the push is refused only when the
  ID that starts one's subject starts no subject of the pushed commit's history
- a pushed commit adds or changes config/secrets.yaml or a file in data/raw_jobs/*_test/ or
  data/raw_companies/*_test/
- a pushed commit adds, changes or deletes a .py file in src/ or scripts/ and changes nothing in tests/
- the tests its changed files can affect, run with `pytest -q` on a checkout of the pushed commit, have a
  failure whose message names no open item of docs/backlog/index.md; a test file that already passed on the
  same files (the commit's tree) on this laptop does not run again, and none run after every test passed on them
Otherwise it lists the commits being pushed and the tests run.
Each push, refused or not, first prints Vercel's Functions Storage and Deployment Storage of vercel.team on their
last day (config/settings.yaml), against vercel.storage_limit_gb, and says when one is at or above
vercel.storage_skip_gb; a refused or failed request prints Vercel's answer.

The changed files are those that differ between the branch on the remote and the pushed commit; for a branch
the push creates, those of the pushed commits, deleted files included. They run:
- a .py file of src/ or scripts/: the test files of tests/ that use it, directly or through other code of
  src/ or scripts/. A file uses a module it imports (and each package above it), each module under the fixed
  start of a name it builds for importlib.import_module, and a code file whose name (a script: or its name
  without .py) a string of it holds when the file is a test or a script; a file that reads every .py file of
  a folder, or imports a module by a name it does not start, uses all code
- a test file: itself
- a file that is not Python, outside tests/, src/ and scripts/: the test files that read it. A test file reads a
  path when it or code it uses holds a string that is the path or one of its folders, or a pattern given to glob
  or rglob that matches it
- tests/conftest.py, loaded before every test, or code it uses or a file they read; a file no test file reads;
  any other file; no changed file: `pytest tests/`
"""

import ast
import fnmatch
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple

import requests
import yaml

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from certificates import use_own_certificates  # noqa: E402

SECRETS = "config/secrets.yaml"
SETTINGS = "config/settings.yaml"
TEST_PROFILE_FILES = re.compile(r"data/raw_(jobs|companies)/[^/]+_test/")
CODE = re.compile(r"(src|scripts)/.+\.py")
TEST = re.compile(r"tests/(.+/)?(test_[^/]+|conftest)\.py")
CODE_FOLDERS = ("src/", "scripts/", "tests/")
INDEX = "docs/backlog/index.md"
RELEASE = "refs/heads/release"
ID = re.compile(r"[A-Z]+\d+(\.[A-Z]*\d+)*")
VERCEL_USAGE = "https://api.vercel.com/v1/usage-metrics/query"  # the query `vercel usage` sends (not in the REST API docs)
STORAGE = {"Functions Storage": "deployment_lambda_storage_size", "Deployment Storage": "deployment_storage_size"}
TESTED = "scout_tested_trees"  # in git's common folder (shared by the worktrees): the tests that passed on each tree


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


def not_copied_from(head: str, local_sha: str) -> list[str]:
    """'<commit> <subject>' for each commit of head not in local_sha's history whose subject starts with no ID
    that starts a subject of local_sha's history."""
    ids = {m.group() for subject in git("log", local_sha, "--format=%s").splitlines() if (m := ID.match(subject))}
    return [line for line in git("log", head, "--not", local_sha, "--format=%h %s").splitlines()
            if not ((m := ID.match(line.partition(" ")[2])) and m.group() in ids)]


def pushed_commits(remote: str, head: str | None, local_sha: str) -> list[str]:
    """The commits being pushed, oldest first: in local_sha's history, not on the remote."""
    return git("rev-list", "--reverse", local_sha, "--not", f"--remotes={remote}", *([head] if head else [])).split()


def changed_files(commits: list[str]) -> list[tuple[str, str]]:
    """(commit, path) for each file a commit adds or changes."""
    return [(sha, path) for sha in commits
            for path in git("diff-tree", "-r", "-z", "--root", "--no-commit-id", "--name-only", "--diff-filter=d",
                            sha).split("\0") if path]


def changed_paths(head: str | None, commits: list[str], local_sha: str) -> list[str]:
    """The files that differ between head (the remote branch) and local_sha; with no head, those the commits add,
    change or delete. Sorted."""
    if head:
        paths = git("diff", "-z", "--name-only", "--no-renames", head, local_sha).split("\0")
    else:
        paths = [path for sha in commits for path in git("diff-tree", "-r", "-z", "--root", "--no-commit-id",
                                                         "--name-only", "--no-renames", sha).split("\0")]
    return sorted({path for path in paths if path})


def module_name(path: str) -> str:
    """The name src/a/b.py or scripts/b.py is imported by (a.b, b; src/a/__init__.py: a)."""
    parts = Path(path).with_suffix("").parts[1:]
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


class Uses(NamedTuple):
    names: set[str]  # the module names imported, a name ending with "." standing for each module under it
    strings: set[str]  # the strings of a test or a script (the code files it names)
    everything: bool  # True when it uses all code
    paths: set[str]  # every string it holds (the paths it reads)
    globs: set[str]  # the patterns it gives to glob or rglob


def _uses(path: Path, rel: str) -> Uses:
    """What the file uses: the code it imports or names, the paths it reads."""
    names, strings, everything, paths, globs = set(), set(), False, set(), set()
    package = module_name(rel).rsplit(".", 1)[0] if not rel.endswith("__init__.py") else module_name(rel)
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        found = []
        if isinstance(node, ast.Import):
            found = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                start = package.split(".")[:len(package.split(".")) - node.level + 1] if package else []
                base = ".".join(start + ([base] if base else []))
            found = [base] + [f"{base}.{alias.name}" for alias in node.names]
        elif isinstance(node, ast.Call) and node.args:
            func = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            arg = node.args[0]
            if func in ("glob", "rglob") and isinstance(arg, ast.Constant):
                globs.add(str(arg.value))
                everything |= str(arg.value).endswith(".py")
            elif func in ("import_module", "__import__"):
                if isinstance(arg, ast.Constant):
                    found = [str(arg.value)]
                elif (isinstance(arg, ast.JoinedStr) and arg.values and isinstance(arg.values[0], ast.Constant)
                      and str(arg.values[0].value).endswith(".")):
                    names.add(arg.values[0].value)
                    found = [arg.values[0].value.rstrip(".")]
                else:
                    everything = True
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            paths.add(node.value)
            if rel.startswith(("tests/", "scripts/")):
                strings.add(node.value)
        for name in filter(None, found):
            parts = name.split(".")
            names.update(".".join(parts[:i]) for i in range(1, len(parts) + 1))
    return Uses(names, strings, everything, paths, globs)


def _reads(uses: Uses, path: str) -> bool:
    """True when uses names path or one of its folders, or holds a glob pattern that matches it."""
    return (any(s.strip("/") and (s == path or path.startswith(s.rstrip("/") + "/")) for s in uses.paths)
            or any(fnmatch.fnmatch(path, g) or fnmatch.fnmatch(Path(path).name, g) for g in uses.globs))


def _is_used(path: str, names: set[str], strings: set[str]) -> bool:
    """True when the code file path is a module of names or is named by one of strings."""
    module, file = module_name(path), Path(path).name
    return (module in names or any(n.endswith(".") and module.startswith(n) for n in names)
            or any(s == file or s.endswith("/" + file) or (path.startswith("scripts/") and s == Path(path).stem)
                   for s in strings))


def tests_to_run(folder: Path, changed: list[str]) -> list[str]:
    """The test files of folder's tests/ that the changed files can affect, sorted; ["tests/"] for every test."""
    def traced(path: str) -> bool:
        return bool(CODE.fullmatch(path) or TEST.fullmatch(path)
                    or not (path.startswith(CODE_FOLDERS) or path.endswith(".py")))

    if not changed or not all(traced(p) for p in changed):
        return ["tests/"]
    code = {p.relative_to(folder).as_posix(): p for top in ("src", "scripts") for p in (folder / top).rglob("*.py")
            if "__pycache__" not in p.parts}
    parsed: dict[str, Uses] = {}

    def closure(start: str) -> Uses:
        found = Uses(set(), set(), False, set(), set())
        todo, seen = [start], set()
        while todo:
            rel = todo.pop()
            if rel in seen:
                continue
            seen.add(rel)
            if rel not in parsed:
                parsed[rel] = _uses(folder / rel, rel)
            uses = parsed[rel]
            found = Uses(found.names | uses.names, found.strings | uses.strings, found.everything or uses.everything,
                         found.paths | uses.paths, found.globs | uses.globs)
            todo += [p for p in code if p not in seen and _is_used(p, uses.names, uses.strings)]
        return found

    def affected(uses: Uses, path: str) -> bool:
        if CODE.fullmatch(path):
            return uses.everything or _is_used(path, uses.names, uses.strings)
        return not TEST.fullmatch(path) and _reads(uses, path)

    conftest = "tests/conftest.py"
    shared = closure(conftest) if (folder / conftest).exists() else Uses(set(), set(), False, set(), set())
    if conftest in changed or any(affected(shared, p) for p in changed):
        return ["tests/"]
    tests = sorted(p.relative_to(folder).as_posix() for p in (folder / "tests").rglob("test_*.py")
                   if "__pycache__" not in p.parts)
    run, read = [], set()
    for test in tests:
        uses = closure(test)
        read |= {p for p in changed if not CODE.fullmatch(p) and not TEST.fullmatch(p) and affected(uses, p)}
        if test in changed or any(affected(uses, p) for p in changed):
            run.append(test)
    if any(p not in read for p in changed if not CODE.fullmatch(p) and not TEST.fullmatch(p)):
        return ["tests/"]
    return ["tests/"] if run == tests else run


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


def failing_tests(folder: Path, targets: list[str]) -> dict[str, str]:
    """Each failing test of `pytest <targets> -q` run in folder, on folder's own src/, with its failure message.
    pytest's report is written to folder/pytest_report.xml."""
    report = folder / "pytest_report.xml"
    # Without git's own variables (GIT_DIR is set when the push is made from a worktree): the tests' sample
    # repos would else be written into the pushed one.
    git_vars = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True, check=True).stdout.split()
    env = {k: v for k, v in os.environ.items() if k not in git_vars}
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(folder / "src"), os.environ.get("PYTHONPATH")]))
    result = subprocess.run([sys.executable, "-m", "pytest", *targets, "-q", f"--junitxml={report}"], cwd=folder,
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


def passed_targets(tested: Path, tree: str) -> set[str]:
    """The pytest targets that passed on tree, from TESTED: one "<tree> <target>" per line; a line holding only
    a tree is `tests/`."""
    if not tested.exists():
        return set()
    return {(words + ["tests/"])[1] for words in map(str.split, tested.read_text(encoding="utf-8").splitlines())
            if words and words[0] == tree}


def tests_not_excused(local_sha: str, changed: list[str]) -> tuple[dict[str, str], list[str] | None]:
    """(the failing tests of the pushed commit whose message names no open backlog item; the tests run: those the
    changed files can affect, less those that passed on its tree). No test runs (None) when all of them passed
    on its tree, or every test did; the tests run are added to TESTED when no failure is left."""
    tree = git("rev-parse", f"{local_sha}^{{tree}}")
    tested = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")) / TESTED
    passed = passed_targets(tested, tree)
    if "tests/" in passed:
        return {}, None
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "pushed"
        git("worktree", "add", "--detach", str(folder), local_sha)
        try:
            targets = tests_to_run(folder, changed)
            to_run = [target for target in targets if target not in passed]
            failures = failing_tests(folder, to_run) if to_run else {}
            index = folder / INDEX
            open_ids = open_items(index.read_text(encoding="utf-8")) if index.exists() else set()
        finally:
            git("worktree", "remove", "--force", str(folder))
    if targets and not to_run:
        return {}, None
    not_excused = {name: message for name, message in failures.items()
                   if not any(re.search(rf"\b{item}\b", message) for item in open_ids)}
    if not not_excused:
        with tested.open("a", encoding="utf-8") as f:
            f.writelines(f"{tree} {target}\n" for target in to_run)
    return not_excused, to_run


def tests_run_line(run: list[str] | None) -> str:
    """The line of the push's output that names the tests run."""
    if run is None:
        return "Tests run: none, these files already passed them."
    return "Tests run: " + (", ".join(run) if run else "none, no test uses the changed files.")


def check(remote: str, branch: str, local_sha: str) -> tuple[str | None, list[str], str | None]:
    """(the reason to refuse the push, None when it can go; the commits being pushed, oldest first; the line that
    names the tests run, None when the push is refused before they run)."""
    head = remote_head(remote, branch)
    if is_behind(head, local_sha):
        if branch != RELEASE:
            return (f"{branch} on {remote} has commits this laptop doesn't have.\n"
                    "Run: git pull, then push again."), [], None
        lacking = not_copied_from(head, local_sha)
        if lacking:
            return (f"These commits of {branch} on {remote} have an ID that starts no subject of the pushed "
                    "commit's history:\n  " + "\n  ".join(lacking)), [], None
    commits = pushed_commits(remote, head, local_sha)
    changed = changed_files(commits)
    forbidden = [f"{sha[:7]} {path}" for sha, path in changed if path == SECRETS or TEST_PROFILE_FILES.match(path)]
    if forbidden:
        return ("These pushed commits hold config/secrets.yaml or a _test profile's data:\n  "
                + "\n  ".join(forbidden)), commits, None
    untested = code_without_test(commits)
    if untested:
        return ("Every code change needs its unit test. Each of these pushed commits changes code in src/ or "
                "scripts/ and changes nothing in tests/:\n  " + "\n  ".join(untested)), commits, None
    failing, run = tests_not_excused(local_sha, changed_paths(head, commits, local_sha))
    if failing:
        return ("Failing tests whose message names no open item of docs/backlog/index.md:\n"
                + "\n".join(f"  {name}: {message.splitlines()[0] if message else ''}"
                            for name, message in failing.items())), commits, tests_run_line(run)
    return None, commits, tests_run_line(run)


def storage_lines() -> list[str]:
    """One line per STORAGE metric: its bytes on the last day, in GB, against vercel.storage_limit_gb, and whether
    it is at or above vercel.storage_skip_gb; Vercel's answer when the request is refused or fails."""
    vercel = yaml.safe_load(Path(SETTINGS).read_text(encoding="utf-8"))["vercel"]
    secrets = yaml.safe_load(Path(SECRETS).read_text(encoding="utf-8")) if Path(SECRETS).exists() else {}
    token = ((secrets or {}).get("vercel") or {}).get("api_token")
    if not token:
        return [f"Vercel storage not read: {SECRETS} has no vercel.api_token."]
    limit, skip = vercel["storage_limit_gb"], vercel["storage_skip_gb"]
    now = datetime.now(timezone.utc)
    lines = []
    for name, metric in STORAGE.items():
        answer = None
        try:
            answer = requests.post(VERCEL_USAGE, params={"slug": vercel["team"]},
                                   headers={"Authorization": f"Bearer {token}"},
                                   json={"metric": metric, "from": (now - timedelta(days=1)).isoformat(),
                                         "to": now.isoformat(), "format": "timeseries",
                                         "granularity": {"unit": "day", "step": 1},
                                         "views": {"total": {"groupBy": []}}},
                                   timeout=vercel["request_timeout_seconds"])
            answer.raise_for_status()
            results = answer.json()["results"]["views"]["total"]["results"]
            # A metric with no usage in the range has no result.
            used = results[0]["values"][-1] / 1e9 if results else 0.0
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as error:
            said = f"{answer.status_code} {answer.text}" if answer is not None else str(error)
            lines.append(f"{name}: not read, Vercel answered {said}")
            continue
        lines.append(f"{name}: {used:.2f} GB of {limit} GB"
                     + (f", at or above vercel.storage_skip_gb ({skip} GB)" if used >= skip else ""))
    return lines


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # pre-commit reads the hook's output as UTF-8
    remote = os.environ["PRE_COMMIT_REMOTE_NAME"]
    branch = os.environ["PRE_COMMIT_REMOTE_BRANCH"]
    local_sha = os.environ.get("PRE_COMMIT_TO_REF") or git("rev-parse", os.environ["PRE_COMMIT_LOCAL_BRANCH"])
    use_own_certificates()
    for line in storage_lines():
        print(line)
    reason, commits, tests_run = check(remote, branch, local_sha)
    if tests_run:
        print(tests_run)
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
