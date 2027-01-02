"""scripts/pre_push_check.py — a push is refused, with the reason, when the remote branch has commits this
laptop lacks, a pushed commit holds config/secrets.yaml or _test profile data,
a pushed commit changes a .py file of src/ or scripts/ and nothing in tests/, or a test fails without naming an
open backlog item; otherwise it goes through. Neither a commit nor a push dumps or checks a database."""

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import requests
import yaml

spec = importlib.util.spec_from_file_location("pre_push_check", Path(__file__).parent.parent / "scripts/pre_push_check.py")
ppc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ppc)

# D140.2: this file writes docs/backlog in sample repositories only; tests/conftest.py checks it.
pytestmark = pytest.mark.reads_no("docs/backlog")

ITEMS = {"P1": "# p: open item\n\n|  | P1 | p |  | Open |\n", "P2": "# p: done item\n\n|  | P2 | p | 1.0 | Done |\n"}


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
    for issue, text in ITEMS.items():
        commit(work, f"docs/backlog/p/{issue}.md", text)
    git(work, "remote", "add", "origin", str(tmp_path / "remote.git"))
    git(work, "push", "-q", "origin", "main")
    monkeypatch.chdir(work)
    monkeypatch.setattr(ppc, "failing_tests", lambda folder, targets: {})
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


def commit_as(cwd, path, text, subject):
    (cwd / path).write_text(text, encoding="utf-8")
    git(cwd, "add", path)
    git(cwd, "commit", "-q", "-m", subject)


def release_moved_to_main(only_on_release=False):
    """release on the remote holds a copy of a commit of main (a fix release), and a commit of its own when
    only_on_release; the push moves release to a new commit of main."""
    def make(work, monkeypatch):
        commit_as(work, "fix.txt", "fix", "X1: fix")
        git(work, "push", "-q", "origin", "main")
        git(work, "checkout", "-q", "-b", "release", "main~1")
        commit_as(work, "fix.txt", "fix, copied", "X1: fix")
        if only_on_release:
            commit_as(work, "hotfix.txt", "hotfix", "X3: fix made on release only")
        git(work, "push", "-q", "origin", "release")
        git(work, "checkout", "-q", "main")
        commit_as(work, "a.txt", "a", "X2: release closed")
        return "refs/heads/release"
    return make


def secrets(work, monkeypatch):
    commit(work, "config/secrets.yaml", "k: v")


def files_of_a_test_profile(work, monkeypatch):
    commit(work, "data/raw_jobs/SG_test/jobs.json", "[]")


def rows_of_a_test_profile(work, monkeypatch):
    commit(work, "data/scout_dump.sql", "CREATE TABLE jobs (id TEXT, profile TEXT);\n"
                                        "INSERT INTO jobs VALUES('1','SG');\nINSERT INTO jobs VALUES('2','SG_test');\n")


def failing(message):
    def make(work, monkeypatch):
        monkeypatch.setattr(ppc, "failing_tests", lambda folder, targets: {"tests.test_a.test_x": message})
        commit(work, "a.txt", "a")
    return make


# Each case: what it does to the clone (returns the remote branch when not main), and a text the refusal
# holds (None: the push goes through).
CASES = {
    "clean": (clean, None),
    "new branch": (new_branch, None),
    "behind the remote": (behind, "Run: git pull, then push again."),
    "release moved to main over copies of its commits": (release_moved_to_main(), None),
    "release moved to main over a commit main lacks": (release_moved_to_main(only_on_release=True),
                                                       "X3: fix made on release only"),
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
    reason, commits, _ = ppc.check("origin", branch, git(repo, "rev-parse", "HEAD"))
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
    reason, _, _ = ppc.check("origin", "refs/heads/main", git(repo, "rev-parse", "HEAD"))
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
    assert ppc.failing_tests(tmp_path, ["tests/"]) == {}


def test_the_same_files_are_tested_once(repo, monkeypatch):
    """D95: the tests run once on the same files: a push whose tree already passed on this laptop runs none; a
    push with a changed file, or after a failure, runs them."""
    runs = []
    failures = {}
    monkeypatch.setattr(ppc, "failing_tests", lambda folder, targets: runs.append(folder) or failures)
    commit(repo, "a.txt", "a")
    ppc.tests_not_excused(git(repo, "rev-parse", "HEAD"), ["a.txt"])
    git(repo, "commit", "-q", "--allow-empty", "-m", "same files")
    ppc.tests_not_excused(git(repo, "rev-parse", "HEAD"), ["a.txt"])
    assert len(runs) == 1
    failures = {"tests.test_a.test_x": "boom"}
    commit(repo, "a.txt", "b")
    assert ppc.tests_not_excused(git(repo, "rev-parse", "HEAD"), ["a.txt"])[0] == failures
    assert ppc.tests_not_excused(git(repo, "rev-parse", "HEAD"), ["a.txt"])[0] == failures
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
    reason, _, _ = ppc.check("origin", "refs/heads/main", git(repo, "rev-parse", "HEAD"))
    assert reason is None
    behind(repo, None)
    reason, _, _ = ppc.check("origin", "refs/heads/main", git(repo, "rev-parse", "HEAD"))
    assert "git pull" in reason and "db_restore" not in reason


TREE = {
    "src/pkg/__init__.py": "",
    "src/pkg/base.py": "import json\n",
    "src/pkg/a.py": "from pkg import b\n",
    "src/pkg/b.py": "import pkg.base\n",
    "src/pkg/c.py": "",
    "src/pkg/plugins/__init__.py": "",
    "src/pkg/plugins/p1.py": "from pkg.base import json\n",
    "src/pkg/loader.py": "import importlib\n\ndef load(name):\n    return importlib.import_module(f'pkg.plugins.{name}')\n",
    "scripts/s.py": "import pkg.c\n",
    "src/pkg/settings.py": "from pathlib import Path\nFOLDER = Path(__file__).parent.parent.parent / 'conf'\n",
    "tests/conftest.py": "import pkg.base\nSETTINGS = 'config/settings.yaml'\n",
    "tests/test_a.py": "import pkg.a\n",
    "tests/test_b.py": "from pkg.b import x\n",
    "tests/test_s.py": "import importlib.util\nfrom pathlib import Path\n"
                       "spec = importlib.util.spec_from_file_location('s', Path('scripts') / 's.py')\n",
    "tests/test_loader.py": "from pkg import loader\n",
    "tests/test_rules.py": "from pathlib import Path\n\ndef test_rules():\n    list(Path('src').rglob('*.py'))\n",
    "tests/test_none.py": "def test_none():\n    pass\n",
    "tests/test_settings.py": "import pkg.settings\n",
    "tests/test_backlog.py": "from pathlib import Path\nITEMS = Path('docs/backlog')\n",
    "tests/test_req.py": "from pathlib import Path\nREQ = Path('docs/requirements.md')\n",
}


@pytest.fixture
def tree(tmp_path):
    for path, text in TREE.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text, encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("changed, run", [
    (["src/pkg/b.py"], ["tests/test_a.py", "tests/test_b.py", "tests/test_rules.py"]),
    (["src/pkg/c.py"], ["tests/test_rules.py", "tests/test_s.py"]),
    (["scripts/s.py"], ["tests/test_s.py"]),
    (["src/pkg/plugins/p1.py"], ["tests/test_rules.py"]),
    (["src/pkg/gone.py"], ["tests/test_rules.py"]),
    (["tests/test_none.py"], ["tests/test_none.py"]),
    (["tests/test_none.py", "src/pkg/c.py"], ["tests/test_none.py", "tests/test_rules.py", "tests/test_s.py"]),
    (["tests/test_deleted.py"], []),
    (["tests/conftest.py"], ["tests/"]),
    (["src/pkg/base.py"], ["tests/"]),
    (["src/pkg/__init__.py"], ["tests/"]),
])
def test_code_change_runs_tests_that_import_it(tree, changed, run):
    """D118: a changed .py file of src/ or scripts/ runs the test files that import it, directly or through other
    code (not through code that can load every module of a folder, D160); a script counts
    when the test names its file; a test that reads every .py file of a folder runs on each change in it; a
    changed test runs itself; tests/conftest.py, loaded before every test, and the code it imports run every
    test."""
    assert ppc.tests_to_run(tree, changed) == run


@pytest.mark.parametrize("changed, run", [
    ("tests/test_none.py", ["tests/test_borrows.py", "tests/test_borrows_again.py", "tests/test_none.py"]),
    ("tests/test_borrows.py", ["tests/test_borrows.py", "tests/test_borrows_again.py"]),
    ("tests/test_borrows_again.py", ["tests/test_borrows_again.py"]),
    ("tests/test_deleted.py", ["tests/test_orphan.py"]),
])
def test_a_changed_test_file_runs_the_test_files_that_import_it(tree, changed, run):
    """D141: a changed or deleted test file runs each test file that imports it, directly or through another test
    file."""
    (tree / "tests/test_borrows.py").write_text("from test_none import test_none as borrowed\n", encoding="utf-8")
    (tree / "tests/test_borrows_again.py").write_text("import test_borrows\n", encoding="utf-8")
    (tree / "tests/test_orphan.py").write_text("from test_deleted import LIST\n", encoding="utf-8")
    assert ppc.tests_to_run(tree, [changed]) == run


@pytest.mark.parametrize("changed", [[], ["docs/a.md"], ["tests/data/a.json"], ["src/pkg/c.py", "config/a.yaml"],
                                     ["src/pkg/data.json"]])
def test_untraced_file_runs_every_test(tree, changed):
    """D118: a changed file that is not a .py file of src/, scripts/ or tests/, or no changed file, runs every
    test."""
    assert ppc.tests_to_run(tree, changed) == ["tests/"]


@pytest.mark.parametrize("changed, run", [
    (["docs/backlog/D1.md"], ["tests/test_backlog.py"]),
    (["docs/backlog/D1.md", "docs/requirements.md"], ["tests/test_backlog.py", "tests/test_req.py"]),
    (["docs/backlog/D1.md", "src/pkg/c.py"], ["tests/test_backlog.py", "tests/test_rules.py", "tests/test_s.py"]),
])
def test_backlog_only_push_runs_backlog_tests(tree, changed, run):
    """D119: a changed file that is not Python, outside tests/, src/ and scripts/, runs the test files that name
    its path or one of its folders."""
    assert ppc.tests_to_run(tree, changed) == run


def test_file_named_by_code_runs_its_tests(tree):
    """D119: a test reads the files the code it uses names (a folder built from Path(__file__) included)."""
    assert ppc.tests_to_run(tree, ["conf/a.yaml"]) == ["tests/test_settings.py"]


@pytest.mark.parametrize("changed", [["docs/a.md"], ["docs/backlog/D1.md", "docs/a.md"], ["config/settings.yaml"],
                                     ["src/pkg/data.json"], ["tests/data/a.json"], ["setup.py"]])
def test_file_no_test_reads_runs_every_test(tree, changed):
    """D119: a changed file no test file names, one tests/conftest.py names, a file that is not Python in src/,
    scripts/ or tests/, or a .py file outside them runs every test."""
    assert ppc.tests_to_run(tree, changed) == ["tests/"]


def test_a_test_passed_on_the_same_files_runs_once(repo, monkeypatch):
    """D127: a test file that passed on a tree runs no more on it (a branch's push, then main's push after its
    fast-forward merge, run each test once); a run of every test covers every test file; the push names the
    tests run."""
    runs = []
    monkeypatch.setattr(ppc, "failing_tests", lambda folder, targets: runs.append(targets) or {})
    monkeypatch.setattr(ppc, "tests_to_run", lambda folder, changed: ["tests/test_a.py"])
    commit(repo, "a.txt", "a")
    sha = git(repo, "rev-parse", "HEAD")
    assert ppc.tests_not_excused(sha, ["a.txt"]) == ({}, ["tests/test_a.py"])
    assert ppc.tests_not_excused(sha, ["a.txt"]) == ({}, None)
    monkeypatch.setattr(ppc, "tests_to_run", lambda folder, changed: ["tests/test_a.py", "tests/test_b.py"])
    assert ppc.tests_not_excused(sha, ["a.txt"]) == ({}, ["tests/test_b.py"])
    monkeypatch.setattr(ppc, "tests_to_run", lambda folder, changed: ["tests/"])
    assert ppc.tests_not_excused(sha, ["a.txt"]) == ({}, ["tests/"])
    assert ppc.tests_not_excused(sha, ["a.txt"]) == ({}, None)
    monkeypatch.setattr(ppc, "tests_to_run", lambda folder, changed: ["tests/test_c.py"])
    assert ppc.tests_not_excused(sha, ["a.txt"]) == ({}, None)
    assert runs == [["tests/test_a.py"], ["tests/test_b.py"], ["tests/"]]


# A test's folder searches, sample files and unread folders (D140.2). ROOT is the repository's folder.
ROOT_LINE = "import pytest\nfrom pathlib import Path\nROOT = Path(__file__).parent.parent\n"
READERS = {
    "src/plugins/p1.py": "",
    "src/base.py": "",
    "scripts/s.py": "from pathlib import Path\nPAGE = Path(__file__).parent.parent / 'docs' / 'page.html'\n",
    "scripts/loader.py": "import importlib\n\ndef load(path):\n    name = f'plugins.{path.stem}'\n"
                         "    return importlib.import_module(name)\n",
    "tests/conftest.py": "from pathlib import Path\n\ndef place_data():\n    data = Path(__file__).parent / 'data'\n"
                         "    return data / 'towns.txt'\n",
    "tests/test_plugins.py": ROOT_LINE + "FILES = sorted((ROOT / 'src/plugins').glob('*.py'))\n",
    "tests/test_all_code.py": ROOT_LINE + "FILES = [p for d in ('src', 'scripts') for p in (ROOT / d).rglob('*.py')]\n",
    "tests/test_any_folder.py": "def files(folder):\n    return list(folder.glob('*.py'))\n",
    "tests/test_loader.py": "import loader\n",
    "tests/test_site.py": ROOT_LINE + "FILES = [p for d in ('site/lib',) for p in (ROOT / d).rglob('*')]\n",
    "tests/test_samples.py": ROOT_LINE + "SAVED = Path(__file__).parent / 'data/saved'\n\n"
                             "def read(name):\n    return (SAVED / f'{name}.json').read_text()\n",
    "tests/test_page.py": ROOT_LINE + "SCRIPT = ROOT / 'scripts/s.py'\n",
    "tests/test_backlog.py": ROOT_LINE + "INDEX = ROOT / 'docs/backlog/index.md'\nITEMS = ROOT / 'docs/backlog'\n",
    "tests/test_copy.py": ROOT_LINE + "pytestmark = pytest.mark.reads_no('docs/backlog')\nINDEX = 'docs/backlog/index.md'\n",
    "tests/test_tmp.py": "def test_tmp(tmp_path):\n    (tmp_path / 'docs/backlog').mkdir()\n    list(tmp_path.glob('*.md'))\n",
    "tests/test_key.py": "def host(app):\n    return app.get('site') or app['site'] or app == 'site'\n",
}


@pytest.mark.parametrize("changed, run", [
    ("scripts/s.py", ["all_code", "any_folder", "page"]),
    ("src/base.py", ["all_code", "any_folder"]),
    ("src/plugins/p1.py", ["all_code", "any_folder", "plugins"]),
    ("tests/data/saved/a.json", ["samples"]),
    ("tests/data/towns.txt", None),
    ("tests/data/unread.txt", None),
    ("docs/backlog/D1.md", ["backlog"]),
    ("docs/page.html", ["page"]),
    ("site/lib/a.ts", ["site"]),
])
def test_a_change_runs_only_the_tests_that_read_its_folder(tmp_path, changed, run):
    """D140.2: a folder search counts for the folder it is made on (one not readable in the code counts for all
    code); a sample file of tests/data/ runs the tests that read its folder, every test when tests/conftest.py or
    no test reads it; a path written in parts is read whole; a path under tmp_path, one a test file marks reads_no,
    or a key is not a file of the repository."""
    for path, text in READERS.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text, encoding="utf-8")
    assert ppc.tests_to_run(tmp_path, [changed]) == (
        ["tests/"] if run is None else [f"tests/test_{name}.py" for name in run])


def test_a_changed_plugin_runs_its_tests_and_the_shared_rules():
    """D160: a changed plugin runs the test files that name it and those of the rules every plugin follows: no other
    plugin's, none that reaches it only through the daily run, not this file. This file runs for
    scripts/pre_push_check.py and the code it imports; the code every plugin uses runs every test."""
    root = Path(__file__).parent.parent
    name = "jobicy"  # the file's whole name in one string would make this file one of its tests
    plugin = f"src/discovery/sources/passive/{name}.py"
    run = ppc.tests_to_run(root, [plugin])
    assert {"tests/test_jobicy.py", "tests/test_code_rules.py", "tests/test_raw_data_complete.py"} <= set(run)
    assert not {"tests/test_indeed_es.py", "tests/test_daily.py", "tests/test_pre_push_check.py"} & set(run)
    for changed in ("scripts/pre_push_check.py", "src/certificates.py"):
        assert "tests/test_pre_push_check.py" in ppc.tests_to_run(root, [changed])
    assert ppc.tests_to_run(root, [plugin, "src/fetch/base.py"]) == ["tests/"]


def test_a_changed_index_runs_the_tests_of_the_whole_backlog():
    """D140.2, D171: docs/backlog/index.md runs only the test file that reads the repository's whole backlog."""
    root = Path(__file__).parent.parent
    assert ppc.tests_to_run(root, ["docs/backlog/index.md"]) == ["tests/test_docs_consistency.py"]


INDEX = "# Backlog\n\n## Release 1.1: a\n\n- `x`\n\n## Done\n\n- `y`\n"
FIELDS = ["#", "Issue", "Plugin", "Requirement", "Today", "Proposed fix", "Expected behavior", "Finished when",
          "Not included", "Test live", "Unit test", "Depends on", "Release", "Status"]


def ticket(iid="D1", without=None, **changed):
    """The file of a correct open ticket, with the cells of `changed` (a space written _) and no column `without`."""
    values = dict.fromkeys(FIELDS, "text") | {"#": "", "Issue": iid, "Release": "", "Status": "Open", "Depends on": ""}
    values |= {name.replace("_", " "): value for name, value in changed.items()}
    fields = [name for name in FIELDS if name != without]
    return (f"# A title\n\n| {' | '.join(fields)} |\n|{'---|' * len(fields)}\n"
            f"| {' | '.join(values[name] for name in fields)} |\n")


@pytest.fixture
def backlog(repo, monkeypatch):
    """The clone with a pushed backlog: index.md, and x/D9, a wrong ticket no push of a case changes. `runs` of the
    result: the files each run of the tests was chosen for."""
    for path, text in {"docs/backlog/index.md": INDEX, "docs/requirements.md": "## 2. Search\n\n### R1 Places\n",
                       "docs/backlog/x/D9.md": "wrong", "docs/backlog/y/D8.md": ticket("D8", Status="Done", Release="1.0")
                       }.items():
        commit(repo, path, text)
    git(repo, "push", "-q", "origin", "main")
    runs = []
    monkeypatch.setattr(ppc, "tests_to_run", lambda folder, changed: runs.append(changed) or ["tests/test_a.py"])
    return repo, runs


def push(work):
    return ppc.check("origin", "refs/heads/main", git(work, "rev-parse", "HEAD"))


def test_a_push_of_tickets_checks_only_these_tickets(backlog):
    """D171: a new, changed, closed or moved ticket is checked alone, and no test runs; the wrong x/D9, not
    changed, is not read."""
    work, runs = backlog
    commit(work, "docs/backlog/x/D1.md", ticket())
    commit(work, "docs/backlog/x/P3.md", ticket("P3", Requirement="§2, R1", Status="Done", Release="1.1"))
    reason, _, line = push(work)
    assert (reason, runs) == (None, [])
    assert "D1, P3" in line and "Tests run: none" in line
    git(work, "mv", "docs/backlog/x/P3.md", "docs/backlog/y/P3.md")
    git(work, "commit", "-q", "-m", "move")
    assert (push(work)[0], runs) == (None, [])
    git(work, "rm", "-q", "docs/backlog/y/P3.md", "docs/backlog/y/D8.md")
    git(work, "commit", "-q", "-m", "empty folder")
    assert "its folder y holds no ticket" in push(work)[0]


@pytest.mark.parametrize("path, text, said", [
    ("x/D1.md", ticket(without="Today"), "its fields"),
    ("x/D1.md", ticket(without="Not included"), "its fields"),
    ("x/D1.md", ticket(Finished_when=""), "Finished when is empty"),
    ("x/D1.md", ticket(Today=""), "Today is empty"),
    ("x/D1.md", ticket().replace("| Open |", "|"), "cells"),
    ("x/D1.md", ticket() + "more\n", "lines"),
    ("x/D1.md", "", "lines"),
    ("x/D1.md", ticket("D2"), "its Issue cell is D2"),
    ("x/D8.md", ticket("D8"), "also in docs/backlog/y/D8.md"),
    ("D1.md", ticket(), "not in a folder"),
    ("z/D1.md", ticket(), "z is not in docs/backlog/index.md"),
    ("y/D1.md", ticket(), "under Done"),
    ("x/D1.md", ticket(Release="1.1"), "open, its Release is 1.1"),
    ("x/D1.md", ticket(Status="Done"), "Done with no Release"),
    ("x/D1.md", ticket(Status="Done", Release="soon"), "Release is soon"),
    ("x/D1.md", ticket(Status="Finished"), "Status is Finished"),
    ("x/D1.md", ticket(**{"#": "12"}), "# is 12"),
    ("x/P1.md", ticket("P1", Requirement="R7"), "Requirement"),
    ("x/P1.md", ticket("P1", Requirement="R1", Test_live="profile **SG_test**"), "Test live names a profile"),
], ids=lambda value: value if len(value) < 50 else "")
def test_a_wrong_ticket_refuses_the_push(backlog, path, text, said):
    """D171: a push that holds a wrong ticket is refused, with the ticket and what is wrong; no test runs."""
    work, runs = backlog
    commit(work, f"docs/backlog/{path}", text)
    reason = push(work)[0]
    assert reason and Path(path).stem in reason and said in reason, reason
    assert runs == []


def test_a_push_of_code_and_tickets_tests_the_code_and_checks_the_tickets(backlog):
    """D171: the tests are chosen for the other files; index.md is one of them, the whole backlog is then read."""
    work, runs = backlog
    commit(work, "docs/backlog/x/D1.md", ticket())
    commit(work, "a.txt", "a")
    assert push(work)[0] is None
    commit(work, "docs/backlog/index.md", INDEX + "\n")
    assert push(work)[0] is None
    assert runs == [["a.txt"], ["a.txt", "docs/backlog/index.md"]]
    commit(work, "docs/backlog/x/D1.md", ticket(Today=""))
    assert "Today is empty" in push(work)[0]
    assert len(runs) == 2


def test_a_test_that_reads_a_path_it_marks_reads_no_fails(tmp_path):
    """D140.2: tests/conftest.py fails a test that opens or lists a path its reads_no mark names."""
    root = Path(__file__).parent.parent
    test = tmp_path / "test_marked.py"
    test.write_text("import pytest\nfrom pathlib import Path\npytestmark = pytest.mark.reads_no('config')\n"
                    f"ROOT = Path({str(root)!r})\n\ndef test_reads():\n    (ROOT / 'config/settings.yaml').read_text()\n\n"
                    "def test_lists():\n    list((ROOT / 'config').iterdir())\n\n"
                    "def test_other():\n    (ROOT / 'setup.py').read_text()\n", encoding="utf-8")
    ran = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "conftest", "-p", "no:cacheprovider", str(test)],
                         cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(root / "tests")}, capture_output=True, text=True)
    assert "3 passed, 2 errors" in ran.stdout, ran.stdout  # each error comes after its test
    assert "reads_no names config, and the test reads config/settings.yaml" in ran.stdout


def test_the_tests_run_side_by_side(tmp_path, monkeypatch):
    """D140.1: the push's pytest shares the tests of one file between processes, and a failing test is still named
    with its message."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_x.py").write_text(
        "import os\n\ndef test_a():\n    assert 'PYTEST_XDIST_WORKER' in os.environ\n\n"
        "def test_b():\n    assert False, 'P1: b is wrong'\n", encoding="utf-8")
    ran, run = [], subprocess.run
    monkeypatch.setattr(ppc.subprocess, "run", lambda args, **kw: ran.append(args) or run(args, **kw))
    failures = ppc.failing_tests(tmp_path, ["tests/"])
    assert list(failures) == ["tests.test_x.test_b"] and "P1: b is wrong" in failures["tests.test_x.test_b"]
    command = " ".join(map(str, ran[-1]))
    assert re.search(r" -n \d+ --dist loadgroup( |$)", command), command


def test_changed_files_are_those_the_remote_lacks(repo):
    """D118: the changed files are those that differ between the remote branch and the pushed commit; for a branch
    the push creates, those of its pushed commits, deleted files included."""
    commit_files(repo, ["src/a.py", "tests/test_a.py"])
    git(repo, "push", "-q", "origin", "main")
    commit_files(repo, ["src/b.py"])
    commit_files(repo, ["tests/test_b.py"], deleted=["src/a.py"])
    head = ppc.remote_head("origin", "refs/heads/main")
    sha = git(repo, "rev-parse", "HEAD")
    assert ppc.changed_paths(head, ppc.pushed_commits("origin", head, sha), sha) == [
        "src/a.py", "src/b.py", "tests/test_b.py"]
    git(repo, "checkout", "-q", "-b", "feature")
    commit_files(repo, ["src/c.py"])
    sha = git(repo, "rev-parse", "HEAD")
    commits = ppc.pushed_commits("origin", None, sha)
    assert ppc.changed_paths(None, commits, sha) == ["src/a.py", "src/b.py", "src/c.py", "tests/test_b.py"]


class Answer:
    """A recorded answer of Vercel's usage query."""
    def __init__(self, status, body):
        self.status_code, self.text, self._body = status, json.dumps(body), body

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}", response=self)


def storage(values):
    return Answer(200, {"metric": {"slug": "deployment_lambda_storage_size", "unit": {"kind": "digitalStorage",
                                                                                     "name": "byte"}},
                        "results": {"format": "timeseries", "times": ["2026-12-22T00:00:00Z", "2026-12-23T00:00:00Z"],
                                    "views": {"total": {"groupBy": [], "results": [{"dimensionValues": {},
                                                                                    "values": values}]}}}})


REFUSED = Answer(403, {"error": {"code": "forbidden", "message": "Not authorized"}})

# Each case: Vercel's answer for Functions Storage and for Deployment Storage, and the lines printed.
STORAGE_CASES = {
    "under the setting": ((storage([9667416138, 2784581593]), storage([0, 327351288])),
                          ["Functions Storage: 2.78 GB of 10 GB", "Deployment Storage: 0.33 GB of 10 GB"]),
    "at or above the setting": ((storage([2784581593, 8000000000]), storage([0, 0])),
                                ["Functions Storage: 8.00 GB of 10 GB, at or above vercel.storage_skip_gb (8 GB)",
                                 "Deployment Storage: 0.00 GB of 10 GB"]),
    "refused": ((REFUSED, storage([0, 0])),
                ['Functions Storage: not read, Vercel answered 403 {"error": {"code": "forbidden", '
                 '"message": "Not authorized"}}', "Deployment Storage: 0.00 GB of 10 GB"]),
}


@pytest.mark.parametrize("case", STORAGE_CASES)
def test_each_push_prints_the_vercel_storage(repo, monkeypatch, capsys, case):
    """V53.3: each push prints Vercel's Functions Storage and Deployment Storage on their last day, against
    vercel.storage_limit_gb, and says when one is at or above vercel.storage_skip_gb; a refused request prints
    Vercel's answer; the push goes on."""
    answers, lines = STORAGE_CASES[case]
    (repo / "config").mkdir()
    (repo / "config/settings.yaml").write_text(
        "vercel:\n  team: t\n  storage_limit_gb: 10\n  storage_skip_gb: 8\n  request_timeout_seconds: 5\n",
        encoding="utf-8")
    (repo / "config/secrets.yaml").write_text("vercel:\n  api_token: k\n", encoding="utf-8")
    asked = []
    monkeypatch.setattr(ppc.requests, "post", lambda url, **kw: asked.append(kw["json"]["metric"])
                        or answers[len(asked) - 1])
    clean(repo, monkeypatch)
    for name, value in {"PRE_COMMIT_REMOTE_NAME": "origin", "PRE_COMMIT_REMOTE_BRANCH": "refs/heads/main",
                        "PRE_COMMIT_TO_REF": git(repo, "rev-parse", "HEAD")}.items():
        monkeypatch.setenv(name, value)
    assert ppc.main() == 0
    out = capsys.readouterr().out.splitlines()
    assert asked == ["deployment_lambda_storage_size", "deployment_storage_size"]
    assert out[:2] == lines
    assert any(line.startswith("Pushing 1 commit(s)") for line in out)
