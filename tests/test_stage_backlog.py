"""stage_backlog.py stages only the given items' files; two tickets closed and added at the same time merge."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent

# Each test runs the script in a sample repository (_repo).
pytestmark = pytest.mark.reads_no("docs/backlog")

INDEX = "# Backlog\n\n## Release 1: a\n\n- `site_a`\n- `site_b`\n\n## Done\n"


def _git(repo, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=repo, capture_output=True,
                          text=True, check=True).stdout


def _write(repo, item, state):
    (repo / f"docs/backlog/{item}.md").write_text(f"# {item}\n\n|  | {Path(item).name} | {state} |\n", encoding="utf-8")


def _repo(tmp_path):
    """A git repo holding the script and a committed backlog of four items in two folders."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(ROOT / "scripts/stage_backlog.py", tmp_path / "scripts")
    for folder in ("site_a", "site_b"):
        (tmp_path / "docs/backlog" / folder).mkdir(parents=True)
    (tmp_path / "docs/backlog/index.md").write_text(INDEX, encoding="utf-8")
    for item in ("site_a/A1", "site_a/A2", "site_b/B1", "site_b/B2"):
        _write(tmp_path, item, "Open")
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "start")
    return tmp_path


def _stage(repo, *ids):
    return subprocess.run([sys.executable, "scripts/stage_backlog.py", *ids], cwd=repo, capture_output=True, text=True)


def test_stages_only_the_given_ids(tmp_path):
    """A1's status, its new item A3 and the removed B2 are staged; A2's change stays in the folder."""
    repo = _repo(tmp_path)
    _write(repo, "site_a/A1", "Done")
    _write(repo, "site_a/A2", "Done")
    _write(repo, "site_a/A3", "Open")
    (repo / "docs/backlog/site_b/B2.md").unlink()

    run = _stage(repo, "A1", "A3", "B2")

    assert run.returncode == 0, run.stderr
    assert _git(repo, "diff", "--cached", "--name-status").split() == [
        "M", "docs/backlog/site_a/A1.md", "A", "docs/backlog/site_a/A3.md", "D", "docs/backlog/site_b/B2.md"]
    assert _git(repo, "diff", "--name-only").split() == ["docs/backlog/site_a/A2.md"]


def test_an_item_moved_to_another_folder_is_staged_in_both(tmp_path):
    repo = _repo(tmp_path)
    (repo / "docs/backlog/site_a/A1.md").rename(repo / "docs/backlog/site_b/A1.md")

    run = _stage(repo, "A1")

    assert run.returncode == 0, run.stderr
    assert _git(repo, "diff", "--cached", "--no-renames", "--name-status").split() == [
        "D", "docs/backlog/site_a/A1.md", "A", "docs/backlog/site_b/A1.md"]


def test_unknown_id_stages_nothing(tmp_path):
    """An ID with no item file, before or after, stops with an error; nothing is staged."""
    repo = _repo(tmp_path)
    _write(repo, "site_a/A1", "Done")

    run = _stage(repo, "A1", "Z9")

    assert run.returncode != 0 and "Z9" in run.stderr
    assert _git(repo, "diff", "--cached", "--name-only") == ""


@pytest.mark.parametrize("other", ["site_a/A2", "site_b/B1"])
def test_two_tickets_closed_and_added_at_the_same_time_merge(tmp_path, other):
    """D147: two branches each close one ticket and add another, in the same folder and in two folders: both merge
    with no conflict, and index.md is unchanged."""
    repo = _repo(tmp_path)
    work = {"one": ("site_a/A1", "site_a/A8"), "two": (other, other[:-1] + "9")}
    for branch, (closed, added) in work.items():
        _git(repo, "checkout", "-q", "-b", branch, "main")
        _write(repo, closed, "Done")
        _write(repo, added, "Open")
        run = _stage(repo, Path(closed).name, Path(added).name)
        assert run.returncode == 0, run.stderr
        _git(repo, "commit", "-q", "-m", branch)
    _git(repo, "checkout", "-q", "main")
    for branch in work:
        _git(repo, "merge", "-q", "--no-edit", branch)
    assert (repo / "docs/backlog/index.md").read_text(encoding="utf-8") == INDEX
    for closed, added in work.values():
        assert "| Done |" in (repo / f"docs/backlog/{closed}.md").read_text(encoding="utf-8")
        assert (repo / f"docs/backlog/{added}.md").exists()
