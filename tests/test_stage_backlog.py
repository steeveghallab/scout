"""stage_backlog.py stages only the given items' backlog change: their item files, and their lines of index.md."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent

# Each test runs the script in a sample repository (_repo).
pytestmark = pytest.mark.reads_no("docs/backlog")

INDEX = """## Release 1
|  | A1 | a: one | Open |  |
|  | B1 | b: one | To define |  |
|  | C1 | c: one | Open |  |

## Done
|  | D1 | d: one | Done |  |
"""


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout


def _repo(tmp_path):
    """A git repo holding the script and a committed backlog of four items."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(ROOT / "scripts/stage_backlog.py", tmp_path / "scripts")
    backlog = tmp_path / "docs/backlog"
    backlog.mkdir(parents=True)
    (backlog / "index.md").write_text(INDEX, encoding="utf-8")
    for issue in ("A1", "B1", "C1", "D1"):
        (backlog / f"{issue}.md").write_text(f"|  | {issue} | Open |\n", encoding="utf-8")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "add", ".")
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "start")
    return tmp_path


def _stage(repo, *ids):
    return subprocess.run([sys.executable, "scripts/stage_backlog.py", *ids], cwd=repo, capture_output=True, text=True)


def test_stages_only_the_given_ids(tmp_path):
    """Two tickets' uncommitted changes: only A1's status, its item file and its new line A2 are staged;
    B1's status and item file stay changed in the folder, out of the commit."""
    repo = _repo(tmp_path)
    index = repo / "docs/backlog/index.md"
    text = INDEX.replace("| A1 | a: one | Open |", "| A1 | a: one | Done |")
    text = text.replace("| B1 | b: one | To define |", "| B1 | b: one | Open |")
    text = text.replace("|  | B1 |", "|  | A2 | a: two | Open |  |\n|  | B1 |")
    index.write_text(text, encoding="utf-8")
    (repo / "docs/backlog/A1.md").write_text("|  | A1 | Done |\n", encoding="utf-8")
    (repo / "docs/backlog/A2.md").write_text("|  | A2 | Open |\n", encoding="utf-8")
    (repo / "docs/backlog/B1.md").write_text("|  | B1 | Done |\n", encoding="utf-8")

    run = _stage(repo, "A1", "A2")

    assert run.returncode == 0, run.stderr
    staged = _git(repo, "show", ":docs/backlog/index.md")
    assert staged == INDEX.replace("| A1 | a: one | Open |  |", "| A1 | a: one | Done |  |\n|  | A2 | a: two | Open |  |")
    assert _git(repo, "diff", "--cached", "--name-only").split() == [
        "docs/backlog/A1.md", "docs/backlog/A2.md", "docs/backlog/index.md"]
    assert index.read_text(encoding="utf-8") == text
    assert "| B1 | b: one | Open |" in _git(repo, "diff", "docs/backlog/index.md")
    assert _git(repo, "diff", "--name-only").split() == ["docs/backlog/B1.md", "docs/backlog/index.md"]


def test_moves_and_removes_the_given_ids(tmp_path):
    """C1 moved into ## Done and D1 removed are staged; B1's change, above C1's old place, stays out."""
    repo = _repo(tmp_path)
    text = INDEX.replace("|  | C1 | c: one | Open |  |\n", "").replace("| B1 | b: one | To define |", "| B1 | b: one | Open |")
    text = text.replace("|  | D1 | d: one | Done |  |\n", "|  | C1 | c: one | Done |  |\n")
    (repo / "docs/backlog/index.md").write_text(text, encoding="utf-8")
    (repo / "docs/backlog/D1.md").unlink()

    run = _stage(repo, "C1", "D1")

    assert run.returncode == 0, run.stderr
    assert _git(repo, "show", ":docs/backlog/index.md") == INDEX.replace("|  | C1 | c: one | Open |  |\n", "").replace(
        "|  | D1 | d: one | Done |  |\n", "|  | C1 | c: one | Done |  |\n")
    assert _git(repo, "diff", "--cached", "--name-status").split() == ["D", "docs/backlog/D1.md", "M", "docs/backlog/index.md"]


def test_unknown_id_stages_nothing(tmp_path):
    """An ID with no line in index.md, before or after, and no item file stops with an error; nothing is staged."""
    repo = _repo(tmp_path)

    run = _stage(repo, "Z9")

    assert run.returncode != 0 and "Z9" in run.stderr
    assert _git(repo, "diff", "--cached", "--name-only") == ""


HEADER = "| # | ID | Title | Status | Depends on |\n|---|---|---|---|---|\n"
TABLES = f"""## Release 1

{HEADER}|  | A1 | a: one | Open |  |

## Release 2

### site_b

{HEADER}|  | B1 | b: one | Open |  |

### site_c

{HEADER}|  | C1 | c: one | Open |  |
"""


def _staged_first_in_table(tmp_path, title):
    """Stage A2 put first in the table under `title`, above another ticket's unsaved line;
    return the staged index.md and the expected one."""
    repo = _repo(tmp_path)
    index = repo / "docs/backlog/index.md"
    index.write_text(TABLES, encoding="utf-8")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-a", "-m", "tables")
    top, new = f"{title}\n\n{HEADER}", "|  | A2 | a: two | Open |  |\n"
    index.write_text(TABLES.replace(top, f"{top}{new}|  | Z1 | z: one | Open |  |\n"), encoding="utf-8")
    (repo / "docs/backlog/A2.md").write_text("|  | A2 | Open |\n", encoding="utf-8")

    run = _stage(repo, "A2")

    assert run.returncode == 0, run.stderr
    return _git(repo, "show", ":docs/backlog/index.md"), TABLES.replace(top, top + new)


def test_a_line_first_in_its_release_stays_under_the_table_header(tmp_path):
    """Several tables with the same header: a line first in a release is staged as the first of its table."""
    staged, expected = _staged_first_in_table(tmp_path, "## Release 1")
    assert staged == expected


def test_a_line_first_in_its_source_table_stays_under_the_table_header(tmp_path):
    """The same for a line first in a source's table (`### <source>`) of a release."""
    staged, expected = _staged_first_in_table(tmp_path, "### site_c")
    assert staged == expected
