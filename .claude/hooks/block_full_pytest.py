"""PreToolUse hook (Bash): refuses a manual run of the whole pytest suite.

testing.md rule 3: "pytest tests/ runs once, in the hook of the branch's push." The only
intended run of the full suite is scripts/pre_push_check.py, triggered by git's own pre-push
hook outside Claude Code's tool system -- never a Bash tool call Claude issues itself. Any
Bash command that is pytest run against the whole tests/ tree (no file, no -k, no ::) is
refused here instead of trusting the agent to remember not to run it, unless it sets
SCOUT_RELEASE_TESTS=1 (finish-release step 5, its one run of the whole suite).
"""

import json
import re
import sys

_FULL_SUITE_RE = re.compile(
    r"(?:^|[;&|]\s*|&&\s*|\|\|\s*)"
    r"(?:python3?\s+-m\s+)?pytest(?:\.exe)?\s+tests/?(?:\s|$)"
)


def main() -> int:
    payload = json.load(sys.stdin)
    command = (payload.get("tool_input") or {}).get("command") or ""
    narrowed = re.search(r"(?:^|\s)(-k\b|--lf\b|--last-failed\b|SCOUT_RELEASE_TESTS=1\s)", command)
    if _FULL_SUITE_RE.search(command) and not narrowed:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                    "testing.md rule 3: pytest tests/ (the whole suite) runs once, "
                    "automatically, in the push hook. Run a specific test file instead, "
                    "e.g. pytest tests/test_<name>.py -q, or pytest tests/test_<name>.py -k <case>."
                ),
            }
        }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
