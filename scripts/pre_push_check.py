"""
scripts/pre_push_check.py — body of the pre-push hook (.pre-commit-config.yaml), run before every push, on
every branch. It refuses the push, with the reason, when:
- the branch on the remote has commits this laptop doesn't have      -> git pull
  On release, those commits are a fix release's copies of commits of main: the push is refused only when the
  ID that starts one's subject starts no subject of the pushed commit's history
- a pushed commit adds or changes config/secrets.yaml or a file in data/raw_jobs/*_test/ or
  data/raw_companies/*_test/
- a pushed commit adds, changes or deletes a .py file in src/ or scripts/ and changes nothing in tests/
- a ticket of docs/backlog/ it adds or changes breaks a rule of scripts/check_tickets.py; only these tickets are
  read, and no test runs for them
- the tests its other changed files can affect, run side by side with `pytest -q` (SIDE_BY_SIDE) on a checkout of the
  pushed commit, have a failure whose message names no open item of docs/backlog/; a test file that
  already passed on the same files (the commit's tree) on this laptop does not run again, and none run after every
  test passed on them
Otherwise it lists the commits being pushed and the tests run.
Each push, refused or not, first prints Vercel's Functions Storage and Deployment Storage of vercel.team on their
last day (config/settings.yaml), against vercel.storage_limit_gb, and says when one is at or above
vercel.storage_skip_gb; a refused or failed request prints Vercel's answer.

The changed files are those that differ between the branch on the remote and the pushed commit; for a branch
the push creates, those of the pushed commits, deleted files included. They run:
- a .py file of src/ or scripts/: the test files of tests/ that use it, directly or through other code of
  src/ or scripts/. A file uses a module it imports (and each package above it), each module under the fixed
  start of a name it builds for importlib.import_module, and a code file whose name (a script: or its name
  without .py) a string of it holds when the file is a test or a script, and each .py file a glob or rglob of it
  finds. A test file that searches .py files in a folder its code does not tell, or a file that imports a module by
  a name it does not start, uses all code
- a module that code of src/ or scripts/ loads by such a built name (a plugin): the test files that use it without
  that load or a folder search of src/ or scripts/, so not those that reach it only through the daily run
- a test file, deleted ones included: itself and each test file that imports it, directly or through another test file
- a file of tests/data/, or a file that is not Python outside tests/, src/ and scripts/: the test files that read
  it. A test file reads a path when it or code it uses names the path or one of its folders, or finds it with a glob
  or rglob. A path written in parts (ROOT / "docs" / "backlog") is read whole; one under tmp_path or a temporary
  folder, a key and a compared text are no path of the repository; any other string that is the path or one of its
  folders counts. A test file marked pytest.mark.reads_no(path) does not read that path: tests/conftest.py fails a
  test of it that opens or lists it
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
from functools import cache
from pathlib import Path
from typing import NamedTuple

import requests
import yaml

sys.path[:0] = [str(Path(__file__).parent.parent / "src"), str(Path(__file__).parent)]

from certificates import use_own_certificates  # noqa: E402
from check_tickets import BACKLOG, INDEX, REQUIREMENTS, is_ticket, wrong_tickets  # noqa: E402

SECRETS = "config/secrets.yaml"
SETTINGS = "config/settings.yaml"
TEST_PROFILE_FILES = re.compile(r"data/raw_(jobs|companies)/[^/]+_test/")
CODE = re.compile(r"(src|scripts)/.+\.py")
TEST = re.compile(r"tests/(.+/)?(test_[^/]+|conftest)\.py")
CODE_FOLDERS = ("src/", "scripts/", "tests/")
SAMPLES = "tests/data/"
RELEASE = "refs/heads/release"
ID = re.compile(r"[A-Z]+\d+(\.[A-Z]*\d+)*")
VERCEL_USAGE = "https://api.vercel.com/v1/usage-metrics/query"  # the query `vercel usage` sends (not in the REST API docs)
STORAGE = {"Functions Storage": "deployment_lambda_storage_size", "Deployment Storage": "deployment_storage_size"}
SIDE_BY_SIDE = ("-n", "12", "--dist", "loadgroup")  # pytest-xdist: the number of processes measured the fastest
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
    parts = path.removesuffix(".py").split("/")[1:]
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


class Glob(NamedTuple):
    folder: str | None  # the folder searched, from the repository's; None when the code does not tell it
    pattern: str
    below: bool  # True for rglob: the folders below it too


class Uses(NamedTuple):
    names: set[str] = frozenset()  # the module names imported, a name ending with "." standing for each module under it
    strings: set[str] = frozenset()  # the strings of a test or a script (the code files it names)
    everything: bool = False  # True when it uses all code
    paths: set[str] = frozenset()  # the paths it names, and each string that can be one
    globs: set[Glob] = frozenset()  # its folder searches
    unread: set[str] = frozenset()  # the paths a test file marks reads_no

    def by_name(self) -> "Uses":
        """Without what it loads by a built name or finds by a search of .py files."""
        return self._replace(names={n for n in self.names if not n.endswith(".")},
                             globs={g for g in self.globs if not g.pattern.endswith(".py")})

    def plus(self, other: "Uses") -> "Uses":
        """Both, without the reads_no paths: a mark counts for its own file only."""
        return Uses(self.names | other.names, self.strings | other.strings, self.everything or other.everything,
                    self.paths | other.paths, self.globs | other.globs)


FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
OUTSIDE = frozenset()  # what an expression under a temporary folder names in the repository: nothing


def _called(node: ast.AST) -> str:
    """The name of the function or method a call calls, "" for anything else."""
    func = getattr(node, "func", None)
    return func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")


class _Code:
    """The path expressions of one file, read from its code. A path is written from the repository's folder ("" is
    that folder); a set holds each value an expression can have; None: the code does not tell."""

    def __init__(self, tree: ast.AST, rel: str):
        self.tree, self.rel = tree, rel
        self.children = {}
        self.nodes = [tree]
        for node in self.nodes:  # each node's children are added while the list is gone through
            self.children[node] = list(ast.iter_child_nodes(node))
            self.nodes += self.children[node]
        self.parents = {child: node for node, children in self.children.items() for child in children}
        self.bound: dict[tuple[ast.AST, str], list[tuple[str, ast.AST | None]]] = {}
        self.known: dict[tuple[str, ast.AST], frozenset | None] = {}
        self._bind_names()

    def _scopes(self, node: ast.AST):
        """The functions, comprehensions and file node is in, the nearest first."""
        while node in self.parents:
            node = self.parents[node]
            if isinstance(node, (*FUNCTIONS, *COMPREHENSIONS, ast.Module)):
                yield node

    def _bind_names(self) -> None:
        """self.bound: how each name of a scope gets its values: ("value", expression), ("each", what a loop goes
        through) or ("unknown", None)."""
        given = {}
        shared = set()  # names a function sets for the whole file
        for node in self.nodes:
            if isinstance(node, ast.Assign):
                given.update({t: ("value", node.value) for t in node.targets})
            elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value:
                given[node.target] = ("value", node.value)
            elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
                given[node.target] = ("each", node.iter)
            elif isinstance(node, ast.withitem) and node.optional_vars:
                given[node.optional_vars] = ("value", node.context_expr)
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                shared.update(node.names)
        for node in self.nodes:
            if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
                name, how = node.id, given.get(node, ("unknown", None))
            elif isinstance(node, ast.arg):
                name, how = node.arg, ("unknown", None)
            else:
                continue
            self.bound.setdefault((next(self._scopes(node)), name), []).append(
                ("unknown", None) if name in shared else how)
        self.shared = shared

    def _binding(self, name: ast.Name) -> tuple[ast.AST | None, list[tuple[str, ast.AST | None]]]:
        """(the scope that gives name its values, how)."""
        if name.id in self.shared:
            return None, []
        return next(((scope, self.bound[scope, name.id]) for scope in self._scopes(name)
                     if (scope, name.id) in self.bound), (None, []))

    def _all(self, values: list) -> frozenset | None:
        return None if not values or None in values else frozenset().union(*values)

    def values(self, node: ast.AST) -> frozenset | None:
        """The paths expression node names."""
        if ("value", node) not in self.known:
            self.known["value", node] = None  # what a name given from itself is read as
            self.known["value", node] = self._values(node)
        return self.known["value", node]

    def _values(self, node: ast.AST) -> frozenset | None:
        if isinstance(node, ast.Constant):
            text = node.value.rstrip("/") if isinstance(node.value, str) else None
            if text is None or text.startswith(("/", "\\")) or ":" in text or ".." in text.split("/"):
                return None
            return frozenset({"" if text == "." else text})
        if isinstance(node, ast.Name):
            if node.id == "__file__":
                return frozenset({self.rel})
            scope, ways = self._binding(node)
            if node.id == "tmp_path" and isinstance(scope, FUNCTIONS):
                return OUTSIDE
            return self._all([self.values(value) if way == "value" else
                              self.each(value) if way == "each" else None for way, value in ways])
        if isinstance(node, ast.Attribute) and node.attr == "parent":
            inside = self.values(node.value)
            return None if inside is None or "" in inside else frozenset(p.rpartition("/")[0] for p in inside)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return self._joined([node.left, node.right])
        if isinstance(node, ast.Call):
            called = _called(node)
            if called in ("TemporaryDirectory", "mkdtemp", "mktemp"):
                return OUTSIDE
            if called in ("Path", "str") and node.args and not node.keywords:
                return self._joined(node.args)
            if called in ("resolve", "absolute", "as_posix") and isinstance(node.func, ast.Attribute):
                return self.values(node.func.value)
        return None

    def _joined(self, parts: list[ast.AST]) -> frozenset | None:
        found = self.values(parts[0])
        for part in parts[1:]:
            if not found:  # unknown, or outside the repository whatever follows
                return found
            ends = self.values(part)
            if not ends:
                return None
            found = frozenset("/".join(filter(None, (start, end))) for start in found for end in ends)
        return found

    def each(self, node: ast.AST) -> frozenset | None:
        """The paths a loop through node goes through."""
        if ("each", node) not in self.known:
            self.known["each", node] = None
            if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
                self.known["each", node] = self._all([self.values(item) for item in node.elts])
            elif isinstance(node, ast.Name):
                self.known["each", node] = self._all([self.each(value) if way == "value" else None
                                                      for way, value in self._binding(node)[1]])
        return self.known["each", node]

    def _is_searched(self, node: ast.AST) -> bool:
        """True when node is only the folder of a search with a written pattern."""
        method = self.parents.get(node)
        call = self.parents.get(method)
        return (isinstance(method, ast.Attribute) and method.attr in ("glob", "rglob") and isinstance(call, ast.Call)
                and call.func is method and bool(call.args) and isinstance(call.args[0], ast.Constant))

    def _is_start(self, node: ast.AST) -> bool:
        """True when node is given to a function's own name, used only to start other paths and searches."""
        assign = self.parents.get(node)
        if not (isinstance(assign, ast.Assign) and len(assign.targets) == 1 and isinstance(assign.targets[0], ast.Name)):
            return False
        target = assign.targets[0]
        scope = next(self._scopes(target))
        uses = [n for n in ast.walk(scope) if isinstance(n, ast.Name) and n.id == target.id
                and isinstance(n.ctx, ast.Load) and self._binding(n)[0] is scope]
        return isinstance(scope, FUNCTIONS) and all(
            self._is_searched(n) or (isinstance(join := self.parents[n], ast.BinOp) and join.left is n
                                     and self.values(join) is not None) for n in uses)

    def paths(self) -> set[str]:
        """The paths the file names, each read whole, and each other string that can be one."""
        found, todo = set(), [self.tree]
        while todo:
            node = todo.pop()
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                parent = self.parents.get(node)
                key = (isinstance(parent, (ast.Subscript, ast.Compare))
                       or (_called(parent) == "get" and parent.args[:1] == [node]))
                if not key:
                    found.add(node.value)
                continue
            values = self.values(node) if isinstance(node, (ast.BinOp, ast.Call, ast.Attribute)) else None
            if values:
                if not self._is_searched(node) and not self._is_start(node):
                    found |= values - {""}
            elif values is None:
                todo += self.children[node]
            else:  # under a temporary folder: its written parts are no path of the repository
                todo += [n for n in self.children[node] if not isinstance(n, ast.Constant)]
        return found


def _uses(path: Path, rel: str) -> Uses:
    """What the file uses: the code it imports or names, the paths it reads."""
    names, strings, everything, globs, unread = set(), set(), False, set(), set()
    package = module_name(rel).rsplit(".", 1)[0] if not rel.endswith("__init__.py") else module_name(rel)
    tree = ast.parse(path.read_text(encoding="utf-8"))
    code = _Code(tree, rel)
    for node in code.nodes:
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
            called, arg = _called(node), node.args[0]
            if called in ("glob", "rglob") and isinstance(arg, ast.Constant):
                folders = code.values(node.func.value) if isinstance(node.func, ast.Attribute) else None
                globs |= {Glob(folder, str(arg.value), called == "rglob")
                          for folder in ([None] if folders is None else folders)}
                everything |= folders is None and str(arg.value).endswith(".py") and rel.startswith("tests/")
            elif called in ("import_module", "__import__"):
                ways = code._binding(arg)[1] if isinstance(arg, ast.Name) else [("value", arg)]
                for way, value in ways or [("unknown", None)]:
                    if way == "value" and isinstance(value, ast.Constant):
                        found.append(str(value.value))
                    elif (way == "value" and isinstance(value, ast.JoinedStr) and value.values
                          and isinstance(value.values[0], ast.Constant) and str(value.values[0].value).endswith(".")):
                        names.add(value.values[0].value)
                        found.append(value.values[0].value.rstrip("."))
                    else:
                        everything = True
            elif called == "reads_no" and rel.startswith("tests/"):
                unread |= {a.value.rstrip("/") for a in node.args if isinstance(a, ast.Constant)}
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and rel.startswith(("tests/", "scripts/")):
            strings.add(node.value)
        for name in filter(None, found):
            parts = name.split(".")
            names.update(".".join(parts[:i]) for i in range(1, len(parts) + 1))
    return Uses(names, strings, everything, code.paths(), globs, unread)


def _is_in(path: str, folder: str) -> bool:
    """True when folder is path or one of its folders."""
    return path == folder or path.startswith(folder.rstrip("/") + "/")


def _finds(search: Glob, path: str) -> bool:
    """True when the folder search finds path; for a folder the code does not tell, when its pattern matches it."""
    if search.folder is None:
        return fnmatch.fnmatch(path, search.pattern) or fnmatch.fnmatch(Path(path).name, search.pattern)
    if search.folder and not path.startswith(search.folder + "/"):
        return False
    below = path[len(search.folder) + 1:] if search.folder else path
    if search.below or "**" in search.pattern:
        pattern = search.pattern.replace("**/", "")
        return fnmatch.fnmatch(below, pattern) or fnmatch.fnmatch(below, "*/" + pattern)
    return below.count("/") == search.pattern.count("/") and fnmatch.fnmatch(below, search.pattern)


def _reads(uses: Uses, path: str) -> bool:
    """True when uses names path or one of its folders (for a file of tests/data/, from tests/ too), or searches a
    folder with a pattern that finds it."""
    return (any(s.strip("/") and _is_in(path, s) for s in uses.paths)
            or any(s.startswith("data/") and _is_in(path, "tests/" + s) for s in uses.paths if path.startswith(SAMPLES))
            or any(_finds(g, path) for g in uses.globs))


def _is_used(path: str, names: set[str], strings: set[str]) -> bool:
    """True when the code file path is a module of names or is named by one of strings."""
    module, file = module_name(path), path.rpartition("/")[2]
    return (module in names or any(n.endswith(".") and module.startswith(n) for n in names)
            or any(s == file or s.endswith("/" + file) or (path.startswith("scripts/") and s == file[:-3])
                   for s in strings))


def tests_to_run(folder: Path, changed: list[str]) -> list[str]:
    """The test files of folder's tests/ that the changed files can affect, sorted; ["tests/"] for every test."""
    def traced(path: str) -> bool:
        return bool(CODE.fullmatch(path) or TEST.fullmatch(path) or path.startswith(SAMPLES)
                    or not (path.startswith(CODE_FOLDERS) or path.endswith(".py")))

    if not changed or not all(traced(p) for p in changed):
        return ["tests/"]
    code = {p.relative_to(folder).as_posix(): p for top in ("src", "scripts") for p in (folder / top).rglob("*.py")
            if "__pycache__" not in p.parts}
    parsed = {rel: _uses(path, rel) for rel, path in code.items()}
    starts = {n for uses in parsed.values() for n in uses.names if n.endswith(".")}
    used: dict[tuple[str, bool], list[str]] = {}  # the code files each file uses

    @cache
    def closure(start: str, by_name: bool = False) -> Uses:
        """What start uses, directly or through other code; by_name: without the code's loads by a built name."""
        found = Uses()
        todo, seen = [start], set()
        while todo:
            rel = todo.pop()
            if rel in seen:
                continue
            seen.add(rel)
            if rel not in parsed:
                parsed[rel] = _uses(folder / rel, rel)
            uses = parsed[rel].by_name() if by_name and rel in code else parsed[rel]
            if (rel, by_name) not in used:
                used[rel, by_name] = [p for p in code if _is_used(p, uses.names, uses.strings)]
            found = found.plus(uses)
            todo += used[rel, by_name]
        return found._replace(unread=parsed[start].unread)

    def affected(start: str, path: str) -> bool:
        plugin = bool(CODE.fullmatch(path)) and any(module_name(path).startswith(s) for s in starts)
        uses = closure(start, plugin)
        if CODE.fullmatch(path):
            return (uses.everything or _is_used(path, uses.names, uses.strings)
                    or any(g.folder is not None and _finds(g, path) for g in uses.globs))
        if TEST.fullmatch(path):
            return Path(path).stem in uses.names
        return not any(_is_in(path, p) for p in uses.unread) and _reads(uses, path)

    conftest = "tests/conftest.py"
    if conftest in changed or (folder / conftest).exists() and any(affected(conftest, p) for p in changed):
        return ["tests/"]
    tests = sorted(p.relative_to(folder).as_posix() for p in (folder / "tests").rglob("test_*.py")
                   if "__pycache__" not in p.parts)
    others = [p for p in changed if not CODE.fullmatch(p) and not TEST.fullmatch(p)]
    if any(not any(affected(test, p) for test in tests) for p in others):
        return ["tests/"]
    run = {test for test in tests if test in changed or any(affected(test, p) for p in changed)}
    todo = [p for p in changed if TEST.fullmatch(p)]
    seen = set(todo)
    while todo:  # the test files that import a changed one, then those that import these
        path = todo.pop()
        importers = {test for test in tests if affected(test, path)} - seen
        seen |= importers
        run |= importers
        todo += importers
    run = sorted(run)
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


def texts_at(sha: str, paths: list[str]) -> dict[str, str]:
    """The text of each file of paths that commit sha holds, read by one git command."""
    out = subprocess.run(["git", "cat-file", "--batch"], input="".join(f"{sha}:{path}\n" for path in paths).encode(),
                         capture_output=True, check=True).stdout
    found = {}
    for path in paths:
        head, _, out = out.partition(b"\n")
        if not head.endswith(b" missing"):
            size = int(head.split()[-1])
            found[path], out = out[:size].decode("utf-8"), out[size + 1:]
    return found


def faults_of_tickets(local_sha: str, changed: list[str]) -> list[str]:
    """What is wrong in the changed tickets, as the pushed commit holds them."""
    files = [p for p in git("ls-tree", "-r", "-z", "--name-only", local_sha, "--", BACKLOG).split("\0") if is_ticket(p)]
    return wrong_tickets(changed, files, texts_at(local_sha, [INDEX, REQUIREMENTS, *sorted({*changed} & {*files})]))


def failing_tests(folder: Path, targets: list[str]) -> dict[str, str]:
    """Each failing test of `pytest <targets> -q` run in folder, on folder's own src/, with its failure message.
    pytest's report is written to folder/pytest_report.xml."""
    report = folder / "pytest_report.xml"
    # Without git's own variables (GIT_DIR is set when the push is made from a worktree): the tests' sample
    # repos would else be written into the pushed one.
    git_vars = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True, check=True).stdout.split()
    env = {k: v for k, v in os.environ.items() if k not in git_vars}
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(folder / "src"), os.environ.get("PYTHONPATH")]))
    result = subprocess.run([sys.executable, "-m", "pytest", *targets, "-q", *SIDE_BY_SIDE, f"--junitxml={report}"],
                            cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode not in (0, 1):
        return {"pytest did not finish:\n" + "\n".join((result.stdout + result.stderr).splitlines()[-20:]): ""}
    return {f"{case.get('classname')}.{case.get('name')}": problem.get("message", "")
            for case in ET.parse(report).iter("testcase") for problem in case if problem.tag in ("failure", "error")}


def open_items(backlog: Path) -> set[str]:
    """IDs of the items of docs/backlog/ whose status is not Done."""
    found = set()
    for path in backlog.glob("*/*.md"):
        cells = [c.strip() for c in path.read_text(encoding="utf-8").splitlines()[-1].strip().strip("|").split("|")]
        if re.fullmatch(r"[A-Z]+\d+", path.stem) and cells[-1] != "Done":
            found.add(path.stem)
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
            open_ids = open_items(folder / BACKLOG)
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
    """(the reason to refuse the push, None when it can go; the commits being pushed, oldest first; the lines that
    name the tickets checked and the tests run, None when the push is refused before the tests run)."""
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
    paths = changed_paths(head, commits, local_sha)
    tickets = [path for path in paths if is_ticket(path)]
    wrong = faults_of_tickets(local_sha, tickets) if tickets else []
    if wrong:
        return "Wrong tickets in docs/backlog/:\n  " + "\n  ".join(wrong), commits, None
    others = [path for path in paths if path not in tickets]
    checked = f"Tickets checked: {', '.join(Path(path).stem for path in tickets)}.\n" if tickets else ""
    if tickets and not others:
        return None, commits, checked + "Tests run: none, only tickets changed."
    failing, run = tests_not_excused(local_sha, others)
    if failing:
        return ("Failing tests whose message names no open item of docs/backlog/:\n"
                + "\n".join(f"  {name}: {message.splitlines()[0] if message else ''}"
                            for name, message in failing.items())), commits, checked + tests_run_line(run)
    return None, commits, checked + tests_run_line(run)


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
