"""
scripts/stop_check.py — body of the Stop hook (.claude/settings.json), run each time Claude is about to stop.
When a file differs from main (changed, added or deleted; committed on the branch or not), it runs
`pytest tests/ -q` and keeps Claude from stopping, with the failing tests, while a test fails, unless its failure
message names an open item of docs/backlog/index.md whose line (docs/backlog/<ID>.md) names the test.
It keeps Claude from stopping once in a row: when Claude Code says Claude is already continuing because of this hook
(stop_hook_active), Claude may stop, so it can ask the user about a failure it may not fix.
"""

import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from pre_push_check import INDEX, failing_tests, git, open_items  # noqa: E402


def changed_from_main() -> list[str]:
    """Each file that differs from main: changed or deleted, committed or not, or new and not ignored."""
    return [path for path in git("diff", "-z", "--name-only", "main").split("\0")
            + git("ls-files", "-z", "--others", "--exclude-standard").split("\0") if path]


def item_line(item: str) -> str:
    path = Path(INDEX).parent / f"{item}.md"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def not_linked(failures: dict[str, str]) -> dict[str, str]:
    """The failing tests whose message names no open backlog item whose line names the test."""
    open_ids = open_items(Path(INDEX).read_text(encoding="utf-8"))

    def linked(name: str, message: str) -> bool:
        test = name.split("[")[0].rsplit(".", 1)[-1]
        return any(re.search(rf"\b{item}\b", message) and re.search(rf"\b{test}\b", item_line(item))
                   for item in open_ids)
    return {name: message for name, message in failures.items() if not linked(name, message)}


def check(stop_hook_active: bool = False) -> str | None:
    """The reason Claude may not stop; None when it may."""
    if stop_hook_active or not changed_from_main():
        return None
    with tempfile.TemporaryDirectory() as tmp:
        failing = not_linked(failing_tests(Path.cwd(), Path(tmp) / "pytest_report.xml"))
    if not failing:
        return None
    return ("These tests fail. Fix each one when the fix stays within the agreed plan and changes no expected result; "
            "otherwise show the failure to the user and ask. Or name it in the line (docs/backlog/<ID>.md) of an open "
            "backlog item its failure message names. Then show the failure and any fix to the user:\n"
            + "\n".join(f"  {name}: {message.splitlines()[0] if message else ''}" for name, message in failing.items()))


def main() -> int:
    sys.stderr.reconfigure(encoding="utf-8")
    os.chdir(ROOT)
    reason = check(json.loads(sys.stdin.read() or "{}").get("stop_hook_active", False))
    if reason:
        print(reason, file=sys.stderr)
        return 2  # Claude Code: exit 2 keeps Claude from stopping and gives it stderr
    return 0


if __name__ == "__main__":
    sys.exit(main())
